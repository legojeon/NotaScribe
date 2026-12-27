"""Package the supplied PNG in platform icon containers using macOS ImageIO."""
import struct,subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    icons=Path(tmp)/'mark.iconset'
    icons.mkdir()
    def png(n,dest):
        subprocess.run(['sips','-z',str(n),str(n),str(root/'mark.png'),'--out',str(dest)],check=True,stdout=subprocess.DEVNULL)
        return dest.read_bytes()
    for n in (16,32,128,256,512):
        for scale in (1,2):
            suffix='@2x' if scale==2 else ''
            png(n*scale,icons/f'icon_{n}x{n}{suffix}.png')
    subprocess.run(['iconutil','-c','icns',str(icons),'-o',str(root/'mark.icns')],check=True)
    sizes=[16,24,32,48,64,128,256]
    table=struct.pack('<HHH',0,1,len(sizes))
    body=b''
    for n in sizes:
        data=png(n,Path(tmp)/f'{n}.png')
        table+=struct.pack('<BBBBHHII',n%256,n%256,0,0,1,32,len(data),6+16*len(sizes)+len(body))
        body+=data
    (root/'mark.ico').write_bytes(table+body)
