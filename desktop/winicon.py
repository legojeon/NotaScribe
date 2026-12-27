"""Build standard Win32 resource records from the application icon."""
import struct
from pathlib import Path
def record(kind,index,data,flags=0x1030):
    head=struct.pack('<IIHHHHIHHII',len(data),32,65535,kind,65535,index,0,flags,0,0,0)
    return head+data+b'\0'*(-len(data)%4)
icon=Path(__file__).with_name('mark.ico').read_bytes()
out=record(0,0,b'',0)
group=icon[:6]
for i in range(int.from_bytes(icon[4:6],'little')):
    pos=6+16*i
    size,offset=struct.unpack_from('<II',icon,pos+8)
    out+=record(3,i+1,icon[offset:offset+size])
    group+=icon[pos:pos+12]+struct.pack('<H',i+1)
out+=record(14,1,group)
Path('icon.res').write_bytes(out)
