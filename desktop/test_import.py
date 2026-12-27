"""Check ZIP isolation, track ordering, editing and transcript reuse with deterministic data."""
from pathlib import Path
import tempfile,zipfile
import watch
from unittest.mock import patch

def fake(src,dest,scratch,cpu,g,mode):
    for f in dest:
        f.write_text('A test recording. '+src.read_bytes().decode(),encoding='utf-8')

def check_layout():
    with tempfile.TemporaryDirectory() as d,patch.object(watch,'transcribe',fake):
        paths=[]
        for letter in 'ab':
            z=Path(d)/letter/'Lecture.zip'
            z.parent.mkdir()
            with zipfile.ZipFile(z,'w') as source:
                for i in (10,2):
                    source.writestr('nested/Recording '+str(i)+'.mp3',letter+str(i))
            paths.append(z)
        output=Path(d)/'out'
        log=[]
        with patch.object(watch,'log',log.append):
            first,second=[watch.process(z,output,True) for z in paths]
            assert first!=second
            assert watch.process(paths[1],output,True)==second
        logs=[s for s in log if 'nested/' in s]
        assert logs[0].endswith('2.mp3') and logs[1].endswith('10.mp3')
        for letter,folder in zip('ab',(first,second)):
            files=list(folder.glob('*.txt'))
            assert len(files)==2 and all('recording. '+letter in f.read_text() for f in files)
        print('Separate folders, numeric ordering and archive reuse OK')

def check_edit(folder):
    from shutil import copytree
    import json
    root=Path(folder).resolve()
    jobs=json.loads((root/'jobs.json').read_text())
    assert [j['state'] for j in jobs]==['Done']*3,jobs
    assert 'OCR matches · 1/1' in str(jobs[1])
    with tempfile.TemporaryDirectory() as d:
        temp=Path(d)/'output'
        copytree(root/'Output',temp)
        src=Path(jobs[0]['src'])
        original=temp/src.stem/Path(jobs[0]['result']).name
        assert original.suffix=='.html'
        txt=next(original.parent.glob('*.txt'))
        s=txt.read_text()
        assert '[Page 1]' in s
        txt.write_text(s+'\n\nManual correction.\n',encoding='utf-8')
        with patch.object(watch,'transcribe',side_effect=AssertionError('Unexpected model call')):
            updated=watch.process(src,temp,True)
        assert updated!=original and 'Manual correction.' in updated.read_text() and 'Manual correction.' not in original.read_text()
        assert 'data:image/jpeg' in updated.read_text()
        print('Manual TXT correction appears in new HTML without another audio pass')
if __name__=='__main__':
    import sys
    check_layout()
    if len(sys.argv)>1:check_edit(sys.argv[1])
