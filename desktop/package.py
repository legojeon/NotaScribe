from pathlib import Path
import sys,os,shutil,zipfile,hashlib,subprocess,plistlib
src=Path(__file__).resolve().parent
root=src.parent
target=root/'outputs'/'desktop'
engine=root/'outputs'/'Notability'/'engine'
build=root/'work'/'desktop'
target.mkdir(parents=True,exist_ok=True)
def models(folder):
    folder.mkdir(exist_ok=True)
    for f in engine.glob('ggml-*.bin'):
        dst=folder/f.name
        if dst.exists() and dst.samefile(f):continue
        if dst.exists():raise FileExistsError(dst)
        os.link(f,dst)
    assert len(list(folder.glob('ggml-*.bin')))==3
def notices(path):
    path.mkdir(parents=True,exist_ok=True)
    for name in ('THIRD_PARTY.md','LICENSE'):
        if (root/name).is_file():shutil.copy2(root/name,path)
    for p in (build/'venv'/'lib'/'python3.13'/'site-packages').glob('*.dist-info'):
        if p.name.startswith(('pillow','pypdfium2','imageio_ffmpeg','pyinstaller')) and (p/'licenses').exists():
            shutil.copytree(p/'licenses',path/p.name,dirs_exist_ok=True)
    for f in (src/'notices').glob('*'):shutil.copy2(f,path)
def mac():
    app=build/'dist'/'NotaScribe.app'
    appres=app/'Contents'/'Resources'
    info=app/'Contents'/'Info.plist'
    metadata=plistlib.loads(info.read_bytes())
    metadata.update(CFBundleShortVersionString='0.1.0',CFBundleVersion='1',LSMinimumSystemVersion='15.0')
    info.write_bytes(plistlib.dumps(metadata))
    models(appres/'models')
    notices(appres/'licenses')
    shutil.copy2(Path(sys.base_prefix)/'lib'/'python3.13'/'LICENSE.txt',appres/'licenses'/'Python.txt')
    subprocess.run(['codesign','--force','--deep','--sign','-',str(app)],check=True)
    subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True)
    dest=target/app.name
    if dest.exists():dest.rename(build/('previous-'+str(os.getpid())+'.app'))
    app.rename(dest)
def windows(refresh=False):
    folder=target/'NotaScribe-Windows-x64'
    rt=folder/'runtime'
    rt.mkdir(parents=True,exist_ok=True)
    if not refresh:
        with zipfile.ZipFile(build/'python.zip') as z:z.extractall(rt)
        for wheel in (build/'winwheels').glob('*.whl'):
            if wheel.name.startswith('pefile'):continue
            with zipfile.ZipFile(wheel) as z:
                for name in z.namelist():
                    if name.startswith(('PySide6/qml/','PySide6/translations/','PySide6/include/','PySide6/typesystems/','PySide6/glue/')):continue
                    z.extract(name,rt)
        whisper=build/'win.zip'
        assert hashlib.sha256(whisper.read_bytes()).hexdigest()=='ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b'
        exe=rt/'bin'
        exe.mkdir(exist_ok=True)
        with zipfile.ZipFile(whisper) as z:
            for name in z.namelist():
                if name.lower().endswith(('.dll','/whisper-cli.exe')):
                    (exe/Path(name).name).write_bytes(z.read(name))
        for f in (rt/'PySide6').glob('*140*.dll'):
            shutil.copy2(f,exe)
            if not (rt/f.name).exists():shutil.copy2(f,rt)
    for name in ['app','local','accelerator','win_args','speech','watch','review','precision','glossary','pages','book']:
        shutil.copy2(src/(name+'.py'),rt)
    shutil.copy2(src/'mark.png',rt)
    shutil.copy2(build/'NotaScribe.exe',folder)
    models(folder/'models')
    notices(folder/'licenses')
    shutil.copy2(root/'docs'/'guide.md',folder/'Guide.md')
    (folder/'README.txt').write_text('Double-click NotaScribe.exe. Keep the runtime and models folders next to the app.\nBuilt for Windows x64. Execution on Windows is unverified.\n',encoding='utf-8-sig')
if __name__=='__main__':{'mac':mac,'windows':windows,'refresh':lambda:windows(True)}[sys.argv[1]]()
