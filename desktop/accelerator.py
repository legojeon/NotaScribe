"""Optional Windows acceleration. No requests during transcription."""
import hashlib,shutil,tempfile,urllib.request,zipfile
from pathlib import Path
import local

URL='https://github.com/ggml-org/whisper.cpp/releases/download/b5907/whisper-bin-win-cuda-12.4.0-x64.zip'
SHA='34f872ce724ca1ff0a4afca481853e5ee74250f8cb22153e499f953562846039'
def install(log):
    parent=local.CUDA.parent
    parent.mkdir(parents=True,exist_ok=True)
    if (local.CUDA/'whisper-cli.exe').exists():return local.CUDA
    with tempfile.TemporaryDirectory(dir=parent) as folder:
        z=Path(folder)/'cuda.zip'
        digest=hashlib.sha256()
        with urllib.request.urlopen(URL,timeout=35) as src,z.open('wb') as out:
            while data:=src.read(1024**2):
                local.check()
                digest.update(data)
                out.write(data)
                if out.tell()%(1024**2*10)==0:log(f'{out.tell()//1024**2} MiB downloaded')
        if digest.hexdigest()!=SHA:raise ValueError('Download verification failed')
        dest=Path(folder)/'bin'
        dest.mkdir()
        with zipfile.ZipFile(z) as source:
            for f in source.infolist():
                local.check()
                name=Path(f.filename).name
                if name=='whisper-cli.exe' or name.lower().endswith('.dll'):
                    with source.open(f) as a,(dest/name).open('wb') as b:shutil.copyfileobj(a,b)
        for dll in local.BIN.glob('*140*.dll'):shutil.copy2(dll,dest)
        local.run([str(dest/'whisper-cli.exe'),'--help'],timeout=30)
        dest.rename(local.CUDA)
    return local.CUDA
