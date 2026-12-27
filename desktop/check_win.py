from pathlib import Path
import sys,zipfile
base=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(next((base/'work'/'desktop'/'winwheels').glob('pefile*whl'))))
import pefile
p=base/'outputs'/'desktop'/'NotaScribe-Windows-x64'
rt=p/'runtime'
dlls={f.name.lower():f for f in rt.rglob('*.dll')}
required=[p/'NotaScribe.exe',rt/'pythonw.exe',rt/'bin'/'whisper-cli.exe',rt/'PySide6'/'plugins'/'platforms'/'qwindows.dll',*rt.glob('PySide6/Qt[CGW]*.pyd'),*rt.glob('PIL/_imaging.*.pyd'),*rt.glob('shiboken6/*.pyd'),*rt.glob('winrt/*.pyd'),*rt.glob('bin/ggml-*.dll'),*rt.glob('pypdfium2_raw/*dll'),*rt.glob('imageio_ffmpeg/binaries/*.exe')]
seen=set()
external=set()
while required:
    path=required.pop()
    if path in seen:continue
    seen.add(path)
    pe=pefile.PE(str(path),fast_load=True)
    assert pe.FILE_HEADER.Machine==0x8664,path
    pe.parse_data_directories(directories=[1])
    if not hasattr(pe,'DIRECTORY_ENTRY_IMPORT'): print('no import',path.name,pe.get_warnings()[:2])
    imports=[k.dll.decode('ascii').lower() for k in getattr(pe,'DIRECTORY_ENTRY_IMPORT',[])]
    if path.name in ['NotaScribe.exe','whisper-cli.exe']:print(path.name,imports)
    for k in imports:
        if k in dlls:required.append(dlls[k])
        elif not k.startswith('api-ms-'):external.add(k)
    pe.close()
print(len(seen),'x64 binaries', sorted(external))
with zipfile.ZipFile(rt/'python313.zip') as z:
 for module in ['asyncio/__init__','zipfile/__init__','tempfile','json/__init__','wave','ctypes/__init__','encodings/utf_8','urllib/request']:
    assert module+'.pyc' in z.namelist(),module
for f in rt.glob('*.py'):compile(f.read_bytes(),str(f),'exec')
for f in (p/'models').glob('*.bin'):assert f.samefile(base/'outputs'/'Notability'/'engine'/f.name)
print('Portable files OK')
