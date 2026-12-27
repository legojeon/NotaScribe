import local
"""Local Notability import and folder watcher. Python 3.11+, stdlib only."""
import argparse

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
HOME = ENGINE.parent
AUDIO = {'.mp3', '.m4a', '.wav', '.aac', '.aif', '.aiff', '.mp4', '.mov',
         '.ogg', '.opus', '.webm', '.flac', '.caf'}
PACK = {'.zip', '.note'}
sys.path.insert(0,str(ENGINE))
import glossary
import review
import speech
import pages
import book
FF = str(local.FF)
LIMIT = 2 * 1024**3

def log(msg):
    print(time.strftime('[%H:%M:%S]'), msg, flush=True)

def short(name):
    s = re.sub(r'[\x00-\x1f/:\\]', '_', name).strip(' .')
    s=re.sub(r'[<>?*|"]', '_',s)
    if os.name=='nt' and os.path.isreserved(s): s='_'+s
    return s.encode()[:160].decode(errors='ignore') or 'Recording'

def stamp(p):
    s = p.stat()
    return s.st_size, s.st_mtime_ns, s.st_ino

def transcribe(src, dest, scratch, cpu, g, mode):
    wav = scratch / 'audio.wav'
    ff = [FF, '-nostdin', '-v', 'error', '-xerror', '-protocol_whitelist', 'file',
          '-format_whitelist', 'mov,mp3,wav,aac,aiff,ogg,matroska,flac,caf',
          '-i', str(src), '-map', '0:a:0', '-ac', '1', '-ar', '16000',
          '-c:a', 'pcm_s16le', str(wav)]
    run = local.run(ff,check=False)
    if run.returncode:
        raise ValueError('Audio conversion failed — ' + run.stderr.decode(errors='replace')[-320:])
    results=review.run(wav,cpu,g,log,mode)
    results[0]=pages.render(results[0].splitlines(),g.pages)
    for i in (3,2,1,0):
        if not dest[i].exists():
            temp=scratch/f'output-{i}'
            temp.write_text(results[i],encoding='utf-8')
            local.publish(temp,dest[i])
    log(f'Saved  {dest[0].name}')

def one(stream, name, parent, cpu, packed=False, g=None, mode='auto'):
    if g is None:
        g=glossary.Glossary(notes=['Audio only'])
    parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=parent, prefix='.job-') as temp:
        scratch = Path(temp)
        digest = hashlib.sha256()
        if packed:
            src = scratch / ('recording' + Path(name).suffix.lower())
            with src.open('wb') as out:
                while data := stream.read(1024*1024):
                    out.write(data)
                    digest.update(data)
        else:
            src = Path(stream.name)
            digest = hashlib.file_digest(stream, 'sha256')
        pagehash=hashlib.sha256(repr(g.pages).encode()).hexdigest()[:10]
        revision='4' if mode=='auto' else '3'
        tag=('d' if review.DEEP else 's')+revision+'-'+mode
        stem = short(Path(name).stem) + ' [' + digest.hexdigest()[:10] + '-' + tag + ('-'+pagehash if g.pages else '') + ']'
        checks=parent/'Review'
        checks.mkdir(exist_ok=True)
        dest = [parent/(stem+'.txt')]+[checks / (stem + ext) for ext in ['.srt', '.original.srt', '.review.md']]
        if all(p.is_file() and p.stat().st_size for p in dest):
            return dest[0]
        if any(p.exists() and (not p.is_file() or not p.stat().st_size) for p in dest):
            raise ValueError('An existing output is empty or invalid. Check the output folder.')
        log(f'Transcribing · {speech.MODES[mode]} · {name}')
        transcribe(src, dest, scratch, cpu, g, mode)
        return dest[0]

def process(p, parent, cpu, mode='auto'):
    if mode not in speech.MODES:raise ValueError('Unknown speech language')
    if p.suffix.lower() in AUDIO:
        with p.open('rb') as src:
            return one(src, p.name, parent, cpu, mode=mode)
        return
    with zipfile.ZipFile(p) as z:
        tracks = [m for m in z.infolist() if not m.is_dir()
                  and Path(m.filename).suffix.lower() in AUDIO
                  and not any(s.startswith('.') or s == '__MACOSX' for s in Path(m.filename).parts)
                  and not Path(m.filename).is_absolute()]
        if not tracks:
            raise ValueError(f'No audio in {p.name}. Export the PDF with recordings.')
            return
        if sum(m.file_size for m in tracks) > LIMIT or len(tracks) > 500:
            raise ValueError('Split this ZIP into smaller files. Limit each to 2 GiB of audio and 500 recordings.')
        pdfs=[m for m in z.infolist() if m.filename.lower().endswith('.pdf')
              and not Path(m.filename).is_absolute()
              and not any(s.startswith('.') or s=='__MACOSX' for s in Path(m.filename).parts)]
        parent.mkdir(exist_ok=True,parents=True)
        g=glossary.from_zip(z,pdfs,parent,log)
        errors = []
        transcripts=[]
        # Separate different lectures with the same export name. Fingerprint
        # the ZIP directory, so repeats can still reuse their own transcripts.
        identity=hashlib.sha256(repr(sorted((m.filename,m.CRC,m.file_size) for m in tracks+pdfs)).encode()).hexdigest()
        folder=parent / short(p.stem)
        if folder.exists():
            key=folder/'.source-id'
            if not key.is_file() or key.read_text(encoding='ascii')!=identity:
                folder=parent/(short(p.stem)+' ['+identity[:10]+']')
        folder.mkdir(exist_ok=True)
        marker=folder/'.source-id'
        if not marker.exists():
            with marker.open('x',encoding='ascii') as f: f.write(identity)
        log(f'Audio tracks · {len(tracks)}    PDFs · {len(pdfs)}')
        for n,m in enumerate(sorted(tracks,key=lambda m: re.sub(r'\d+',lambda match:match[0].zfill(10),m.filename)),1):
            log(f'Recording {n} / {len(tracks)} · {m.filename}')
            try:
                with z.open(m) as src:
                    transcripts.append(one(src, Path(m.filename).name, folder, cpu, True, g, mode))
            except Exception as e:
                errors.append(f'{m.filename} — {e}')
        if errors:
            raise RuntimeError('\n'.join(errors))
        if len(pdfs)==1 and g.pages:
            try:
                version=hashlib.sha256(f'{pdfs[0].CRC}-{mode}-{review.DEEP}'.encode())
                for txt in transcripts:
                    version.update(txt.read_bytes())
                target=folder/f'Transcript {mode} [{version.hexdigest()[:10]}].html'
                log('Creating the side-by-side reader…')
                book.save(z,pdfs[0],transcripts,target,p.stem)
                if target.is_file(): return target
            except Exception as exc:
                log(f'Saved TXT. Could not create HTML. {exc}')
        return transcripts[0] if len(transcripts)==1 else folder
