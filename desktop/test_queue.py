"""Exercise watch debounce, cancellation, recovery and deduplication with the local engine."""
from pathlib import Path
import shutil,tempfile,time
from app import QApplication,Window,local
from PySide6.QtCore import QSettings
app=QApplication([])
def wait(test,seconds=70):
    end=time.monotonic()+seconds
    while not test():
        assert time.monotonic()<end,'timeout'
        app.processEvents()
        time.sleep(.03)
with tempfile.TemporaryDirectory(dir='work/desktop') as t:
    root=Path(t).resolve()
    win=Window(root)
    win.smoke=None
    folder=root/'in'
    folder.mkdir()
    win.folder=str(folder)
    source=folder/'녹음.mp3'
    import subprocess
    sample=root/'sample.aiff'
    subprocess.run(['say','-v','Samantha','-o',str(sample),'An agent can learn from the environment.'],check=True)
    subprocess.run([str(local.FF),'-v','error','-i',str(sample),str(source)],check=True)
    win.scan()
    assert not win.jobs
    wait(lambda:len(win.jobs)==1)
    wait(lambda:local.Process.current and local.Process.current.poll() is None)
    win.stop()
    wait(lambda:not win.worker)
    assert win.jobs[-1]['state']=='Canceled',win.jobs
    assert not list(win.out.glob('.job-*'))
    print('Watch, cancel and cleanup OK',flush=True)
    win.retry_job()
    wait(lambda:not win.worker)
    assert win.jobs[-1]['result'].exists(),win.jobs
    win.scan()
    assert len(win.jobs)==2,win.jobs
    print('Retry and dedupe OK',flush=True)
    bad=root/'문제.zip'
    bad.write_bytes(b'bad')
    win.enqueue(bad)
    win.enqueue(source)
    wait(lambda:not win.worker)
    assert [i['state'] for i in win.jobs][-2:]==['Failed','Done'],win.jobs
    print('Bad ZIP isolated. Reuse OK',flush=True)
    win.close()
