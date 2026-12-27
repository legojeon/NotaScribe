"""Preserve UTF-8 Korean prompts independently of the Windows ANSI code page."""
import ctypes
from pathlib import Path

def model_path(s):
    def convert(path):
        value=path.encode('mbcs',errors='strict')
        if value.decode('mbcs')!=path:raise ValueError('path encoding')
        return value
    try:return convert(s)
    except ValueError:
        buf=ctypes.create_unicode_buffer(32768)
        n=ctypes.windll.kernel32.GetShortPathNameW(str(s),buf,len(buf))
        if 0<n<len(buf):
            try:return convert(buf.value)
            except ValueError:pass
        raise ValueError('Windows could not open the models. Move the app to a folder with an ASCII path.')

def prepare(argv,folder):
    # The official whisper-cli reads an @file as raw bytes, one argument per line.
    # Use the job's Unicode working directory, keeping every WAV name ASCII.
    lines=[]
    for i,arg in enumerate(argv[1:],1):
        previous=argv[i-1]
        if previous=='-f':line=Path(arg).name.encode('ascii')
        elif previous in ('-m','-vm'):line=model_path(str(arg))
        else:line=' '.join(str(arg).splitlines()).encode('utf-8')
        lines.append(line)
    (folder/'options.rsp').write_bytes(b'\n'.join(lines)+b'\n')
    return [argv[0],'@options.rsp']
