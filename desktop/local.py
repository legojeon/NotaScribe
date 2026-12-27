"""Native local engines. One worker at a time."""
import asyncio, io, json, os, shutil, subprocess, sys, threading
from pathlib import Path
import pypdfium2 as pdfium
from PIL import Image

WIN = sys.platform == 'win32'
ROOT = Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
FROZEN = getattr(sys,'frozen',False)
SOURCE = ROOT.parent/'outputs'/'Notability'/'engine'
BIN = ROOT/'bin' if WIN else ROOT if FROZEN else SOURCE
MODELS = ROOT.parent/'models' if WIN else ROOT.parent/'Resources'/'models' if FROZEN else SOURCE
OCR = BIN/'pdf-ocr'
CUDA = Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'NotaScribe'/'cuda-b5907'
if WIN:
    FF = next((ROOT/'imageio_ffmpeg'/'binaries').glob('ffmpeg*.exe'))
elif FROZEN:
    FF = ROOT/'ffmpeg'
else:
    import imageio_ffmpeg
    FF = Path(imageio_ffmpeg.get_ffmpeg_exe())
stopped = threading.Event()
class Stop(BaseException):
    pass
def check():
    if stopped.is_set(): raise Stop()
class Process(subprocess.Popen):
    current=None
    def __init__(self,*args,**kwargs):
        check()
        if WIN: kwargs['creationflags']=subprocess.CREATE_NO_WINDOW
        super().__init__(*args,**kwargs)
        Process.current=self
        if stopped.is_set(): self.kill()
def abort():
    stopped.set()
    p=Process.current
    if p and p.poll() is None:
        try: p.kill()
        except OSError: pass
def run(*args,input=None,timeout=None,check=True,**kwargs):
    if input is not None: kwargs['stdin']=subprocess.PIPE
    with Process(*args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**kwargs) as proc:
        try: out,err=proc.communicate(input,timeout)
        except BaseException:
            proc.kill()
            proc.communicate()
            raise
        if stopped.is_set(): raise Stop()
        if check and proc.returncode:
            raise ValueError(err.decode('utf-8','replace')[-350:] or 'Could not run the bundled tool')
        return subprocess.CompletedProcess(args,proc.returncode,out,err)
def publish(src,dest):
    check()
    try: os.link(src,dest)
    except FileExistsError: raise
    except OSError:
        with dest.open('xb') as dst:
            try:
                with src.open('rb') as f: shutil.copyfileobj(f,dst)
            except BaseException:
                dst.close()
                dest.unlink(missing_ok=True)
                raise
def jpeg(path,index):
    check()
    with pdfium.PdfDocument(str(path)) as doc:
        page=doc[index]
        scale=1750/max(page.get_size())
        bmp=page.render(scale=scale)
        stream=io.BytesIO()
        bmp.to_pil().convert('RGB').save(stream,'JPEG',quality=85)
        bmp.close()
        page.close()
        return stream.getvalue()
def text_pages(path):
    with pdfium.PdfDocument(str(path)) as doc:
        strings=[]
        for i in range(min(500,len(doc))):
            check()
            try:
                page=doc[i]
                layer=page.get_textpage()
                strings.append(layer.get_text_bounded().replace('\r',''))
                layer.close()
                page.close()
            except Exception: strings.append('')
        return strings
async def win_ocr(path,indices):
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.storage.streams import DataWriter,InMemoryRandomAccessStream
    engine=OcrEngine.try_create_from_language(Language("ko-KR")) or OcrEngine.try_create_from_user_profile_languages()
    if not engine: raise ValueError('Install the Windows OCR language pack.')
    results=[]
    for i in indices:
        stream=InMemoryRandomAccessStream()
        writer=DataWriter(stream)
        writer.write_bytes(jpeg(path,i))
        await writer.store_async()
        writer.detach_stream()
        stream.seek(0)
        decoder=await BitmapDecoder.create_async(stream)
        bitmap=await decoder.get_software_bitmap_async()
        result=await engine.recognize_async(bitmap)
        results.append((i,'\n'.join(line.text for line in result.lines)))
        bitmap.close()
        stream.close()
    return results
def ocr(path,indices):
    if WIN:
        from winrt.runtime import init_apartment, uninit_apartment, ApartmentType
        init_apartment(ApartmentType.MULTI_THREADED)
        try: return asyncio.run(win_ocr(path,indices))
        finally: uninit_apartment()
    raw=run([str(OCR),str(path),','.join(map(str,indices))],timeout=180)
    return [(obj['page'],obj['text']) for obj in map(json.loads,raw.stdout.splitlines())]
