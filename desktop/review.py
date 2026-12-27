import local
import speech
from copy import copy
"""Conservative second pass over Whisper segments. All times are original milliseconds."""
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher
from pathlib import Path
import json
import re
import statistics
import subprocess
import wave

ROOT=local.MODELS
DEEP=False
CLI=local.BIN/('whisper-cli.exe' if local.WIN else 'whisper-cli')
FAST=ROOT/'ggml-large-v3-turbo-q5_0.bin'
FULL=ROOT/'ggml-large-v3-q5_0.bin'
VAD=ROOT/'ggml-silero-v6.2.0.bin'
SPAM=re.compile(r'시청해\s*주셔서|구독\s*과?\s*좋아요|자막\s*(?:제작|제공|번역)|amara\.org|thanks for watching|^\s*[\[(](?:음악|박수|music|silence)[\])]',re.I)
TIME=re.compile(r'(?i)(?:\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|noon|midnight)\b|\b\d{1,2}\s*(?:a\.?m|p\.?m)\b|오전|오후|새벽|정오|자정|\d+\s*(?:시|분|초|월|일|년)|\d+:\d+|[한두세네다섯여섯일곱여덟아홉열]+\s*시\b)')
REPEAT=re.compile(r'(?P<phrase>[^\n]{4,80}?[.!?。])(?:\s*(?P=phrase)){2,}')
def key(s):
    return ''.join(c for c in s.casefold() if c.isalnum())
def nums(s):
    return re.findall(r'(?i)\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|noon|midnight|a\.?m|p\.?m)\b|\d+(?:[.,]\d+)?|오전|오후|새벽|정오|자정|낮|밤|[월화수목금토일]요일',s)
def stamp(ms):
    sec,ms=divmod(max(0,ms),1000)
    minute,sec=divmod(sec,60)
    return f'{minute//60:02}:{minute%60:02}:{sec:02},{ms:03}'

@dataclass
class Cue:
    a:int
    b:int
    text:str
    score:float=1
    low:float=1
    why:list=field(default_factory=list)
    hits:list=field(default_factory=list)
    language:str="auto"

def read_result(path,detected=None):
    data=json.loads(path.read_text(encoding='utf-8',errors='replace'),strict=False)
    lang=data.get('result',{}).get('language','auto')
    if detected is not None:detected.append(lang)
    result=[]
    for seg in data['transcription']:
        s=seg['text'].strip()
        if not s:
            continue
        probs=[float(t['p']) for t in seg.get('tokens',[]) if t['id']<50257 and
               re.search(r'[\w\ufffd]',t['text'])]
        result.append(Cue(int(seg['offsets']['from']),int(seg['offsets']['to']),s,
                          statistics.fmean(probs or [0]),min(probs or [0]),language=lang))
    return result

def decode(files,model,cpu,log,prompt='',*,language='auto',vad=False,scan=False,short_pauses=False,detected=None,beam=False):
    cmd=[str(CLI),'-l',language,'-m',str(model)]+(['-dl'] if scan else ['-ojf','-pp'])
    if beam or model==FAST or len(files)>4:cmd+=['-bs','3']
    if vad:
        cmd+=['--vad','-vm',str(VAD),'-vsd',('320' if short_pauses else '480' if scan else '600'),
              '-vp','140' if scan else '250']
    if prompt:
        cmd+=['--prompt',prompt]
    for f in files:
        cmd+=['-f',str(f)]
    for use_cpu in ([True] if cpu else [False,True]):
        zones,tail=[],[]
        primary=None
        args=cmd+(['-ng'] if use_cpu else [])
        cwd=None
        if local.WIN:
            import win_args
            cwd=files[0].parent
            args=win_args.prepare(args,cwd)
        with local.Process(args,cwd=cwd,stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE,text=True,encoding='utf-8',errors='replace') as proc:
            for line in proc.stderr:
                tail=(tail+[line.strip()])[-6:]
                m=re.search(r'VAD segment \d+: start = ([\d.]+), end = ([\d.]+)',line)
                if m:
                    zones.append(tuple(round(float(x)*1000) for x in m.groups()))
                if scan and (found:=re.search(r'auto-detected language: ([a-z]+)',line)):
                    primary=found[1]
                if 'progress =' in line and model==FAST and vad and not scan:
                    log('First pass '+line.split('progress =')[-1].strip())
            local.check()
            if proc.wait()==0:
                if scan:
                    if detected is not None and primary:detected.append(primary)
                    return [],zones
                return [read_result(Path(str(f)+'.json'),detected) for f in files],zones
        if not use_cpu:
            log('GPU failed. Retrying on CPU.')
    raise RuntimeError('Transcription failed — '+' '.join(tail)[-460:])

def overlap(c,z):
    return max(0,min(c.b,z[1])-max(c.a,z[0]))

def inspect(c,prev,duration,zones,g):
    text=key(c.text)
    why=c.why
    if c.a<0 or c.a>=c.b or c.b>duration+100 or (prev and c.a<prev.b-100):
        why.append('Timing overlap or range')
    if c.b-c.a>30000 or len(text)*1000>max(1000,c.b-c.a)*(21 if c.language=='en' else 14):
        why.append('Caption length or speech rate')
    if c.score<.76 or c.low<.18:
        why.append('Low confidence')
    if zones and sum(overlap(c,z) for z in zones)<.48*(c.b-c.a):
        why.append('Includes silence')
    if SPAM.search(c.text) or not text:
        why.append('Possible hallucination')
    if REPEAT.search(c.text) or re.search(r'(.{3,50}?)\1{2,}',text):
        why.append('Repetition within a sentence')
    if prev and c.a-prev.b<1800 and len(text)>=4 and text==key(prev.text):
        why.append('Adjacent repetition')
    if TIME.search(c.text):
        why.append('Time or date')
    c.hits=g.matches(c.text)
    if c.hits:
        why.append('Possible PDF term')

def phrases(raw):
    """Keep clipped fragments together for the second pass on long recordings."""
    grouped=[]
    for c in raw:
        prev=grouped[-1] if grouped else None
        if (prev and c.language==prev.language and -100<=c.a-prev.b<=440 and c.b-prev.a<11500 and
            (c.b-c.a<2400 or prev.b-prev.a<2800) and prev.b>prev.a and c.b>c.a and
            not re.search(r'[.!?]$',prev.text) and key(prev.text)!=key(c.text) and
            not SPAM.search(prev.text+' '+c.text)):
            a,b=len(prev.text),len(c.text)
            prev.score=(a*prev.score+b*c.score)/(a+b)
            prev.low=min(prev.low,c.low)
            prev.text+=' '+c.text
            prev.b=c.b
        else:
            grouped.append(replace(c,why=[],hits=[]))
    return grouped

def loop_windows(cues):
    """Give the second pass context when a phrase loops across tiny subtitles."""
    keys=[key(c.text) for c in cues]
    out=[]
    i=0
    while i<len(cues):
        first=cues[i]
        j=i
        phrase=''
        while j<len(cues) and len(phrase)<12 and cues[j].b-first.a<=6000:
            phrase+=keys[j]
            j+=1
        if len(phrase)<12 or j-i<2:
            out.append(first)
            i+=1
            continue
        end=j
        text=phrase
        while (end<len(cues) and cues[end].b-first.a<27000 and
               0<=cues[end].a-cues[end-1].b<=500 and text.count(phrase)<3):
            text+=keys[end]
            end+=1
        if text.count(phrase)<3:
            out.append(first)
            i+=1
            continue
        # Include the lead-in so shifted timestamps do not clip the real speech.
        left=i
        while (out and first.a-out[-1].a<=12000 and cues[end-1].b-out[-1].a<=28500
               and 0<=cues[left].a-out[-1].b<400 and not out[-1].why and out[-1].b-out[-1].a<3000):
            left-=1
            out.pop()
        part=cues[left:end]
        out.append(Cue(part[0].a,part[-1].b,' '.join(c.text for c in part),
                       statistics.fmean(c.score for c in part),min(c.low for c in part),
                       ['Repetition across captions'],language=first.language))
        i=end
    return out

def plan(cues,duration,zones,g):
    cues=loop_windows(cues)
    prev=None
    for c in cues:
        inspect(c,prev,duration,zones,g)
        prev=c
    # Catch speech islands skipped outright, without replacing any neighbouring cue.
    missing=[]
    for a,b in zones:
        if b-a>=1300 and not any(overlap(c,(a,b)) for c in cues):
            missing.append(Cue(a,b,'',0,0,['Possible missing speech']))
    return sorted(cues+missing,key=lambda c:c.a)

def windows(c,prev,nxt,zones,duration):
    left=max(0,min(c.a,prev.b if prev else 0))
    right=min(duration,max(c.b,nxt.a if nxt else duration))
    start=max(left,c.a-240)
    end=min(right,max(c.b,c.a+400)+260)
    if end-start<180:
        return []
    active=[(max(start,a),min(end,b)) for a,b in zones if overlap(c,(a,b))>100]
    if not active:
        return [] if zones else [(start,end)]
    groups=[]
    for a,b in active:
        if groups and a-groups[-1][1]<1500:
            groups[-1]=(groups[-1][0],b)
        else:
            groups.append((a,b))
    return [(a,b) for a,b in groups if b-a>=180]

def recheck(wav,cues,zones,duration,cpu,g,log,mode,regions):
    jobs=[]
    for i,c in enumerate(cues):
        if not c.why:
            continue
        spans=windows(c,cues[i-1] if i else None,cues[i+1] if i+1<len(cues) else None,zones,duration)
        if regions and c.hits and speech.acronym_hint(g,c.text):
            # Reuse the original onset including the shared pause. Recutting
            # only at the VAD thresholds can lose the first phoneme.
            region=next(((a,b) for a,b,_ in regions if a<=c.a and b>=c.b),None)
            if region:
                spans=[(max(region[0],c.a-200),min(region[1],c.b+260))]
        for a,b in spans:
            jobs.append((i,a,b))
    output={}
    log(f'Large v3 · Segments to check · {len(jobs)}')
    with wave.open(str(wav)) as audio:
        for start in range(0,len(jobs),12):
            batch=jobs[start:start+12]
            paths=[]
            focus=[]
            for j,(i,a,b) in enumerate(batch):
                p=wav.parent/f'part-{j}.wav'
                with wave.open(str(p),'wb') as clip:
                    clip.setparams(audio.getparams())
                    audio.setpos(a*16)
                    clip.writeframes(audio.readframes((b-a)*16))
                paths.append(p)
                focus.extend(h[3] for h in cues[i].hits)
            allow=True
            if all(any(x in cues[i].why for x in ('Possible hallucination','Repetition within a sentence','Repetition across captions','Possible missing speech')) for i,_,_ in batch):
                allow=False
            log(f'Rechecking {start+1}–{start+len(batch)} / {len(jobs)}')
            results=speech.second_batch(paths,[cues[i].language for i,_,_ in batch],mode,cpu,g,log,focus,allow,[cues[i].text for i,_,_ in batch])
            for (i,a,b),parts,p in zip(batch,results,paths):
                for part in parts:
                    part.a=max(a,part.a+a)
                    part.b=min(b,part.b+a)
                    if part.a<part.b and key(part.text):
                        output.setdefault(i,[]).append(part)
                p.unlink()
                Path(str(p)+'.json').unlink()
    return output

def decide(c,parts,g):
    second=' '.join(p.text for p in parts)
    score=statistics.fmean(p.score for p in parts) if parts else 0
    sim=SequenceMatcher(None,key(c.text),key(second),autojunk=False).ratio()
    issues=c.why
    notes=[]
    choice=[Cue(c.a,c.b,c.text,c.score)]
    conflict=bool(second and c.text and nums(c.text)!=nums(second))
    safe=bool(second and score>=.68 and not SPAM.search(second) and
              not re.search(r'(.{3,50}?)\1{2,}',key(second)))
    review=bool(issues)
    if not c.text:
        choice=parts if safe and score>=.82 else []
        notes.append('Recovered possible omission' if choice else 'Check for missing speech')
    elif conflict:
        notes.append('Kept first pass due to conflicting numbers or dates')
    elif 'Possible hallucination' in issues and safe and sim<.5:
        notes.append('Kept first pass due to a large discrepancy')
    elif speech.bilingual(c.text) and not speech.bilingual(second) and not (safe and any(h[0]==-2 and h[3].lower() in second.lower() for h in c.hits)):
        notes.append('Preserved the original language switch')
    elif safe:
        better_pdf=any(h[0]>=0 and h[3] in second for h in c.hits)
        better_pdf=better_pdf or any(h[0]==-2 and h[3].casefold() in second.casefold() for h in c.hits)
        phrase=g.confirmed_phrase(c.text,second) if score>=.80 and sim>=.82 else None
        if phrase:
            better_pdf=True
            notes.append('Second pass matches a PDF phrase · '+phrase)
        better_time=any(x in issues for x in ('Timing overlap or range','Caption length or speech rate','Includes silence'))
        repeated='Repetition within a sentence' in issues and key(second) in key(c.text)
        if 'Repetition across captions' in issues and score>=.80 and sim>=.52:
            repeated=len(key(second))<.85*len(key(c.text)) and not REPEAT.search(second)
        if (sim>=.68 and (better_pdf or better_time or score>c.score+.055)) or repeated:
            choice=parts
            notes.append('Accepted second pass')
        if sim>=.97 and score>=.8 and not any(x in issues for x in ('Adjacent repetition','Repetition within a sentence','Possible hallucination','Timing overlap or range')):
            review=False
    if 'Repetition within a sentence' in issues and choice and choice[0] not in parts:
        fixed=REPEAT.sub(r'\g<phrase>',c.text)
        if fixed!=c.text and key(second).count(key(fixed))==1 and key(fixed)==key(second):
            choice[0].text=fixed
            notes.append('Removed confirmed repetition')
    verified=[h[3] for h in c.hits if safe and sim>=.65 and (
        (h[0]>=0 and h[3] in second) or (h[0]==-2 and
        re.search(r'(?<![A-Za-z0-9])'+re.escape(h[3])+r'(?![A-Za-z0-9])',second,re.I)))]
    choice=[replace(row) for row in choice]
    for row in choice:
        if not conflict:
            row.text,edits=g.normalize(row.text,verified)
            notes.extend(edits)
            if edits:
                review=True
    for h in c.hits:
        if h[0]==-2 and h[2].isupper() and h[3] in g.sounds:
            notes.append(f'Check abbreviation against PDF · {h[2]} / {h[3]} ({h[4]})')
            review=True
        if h[3] in second and h[3] in ' '.join(r.text for r in choice):
            ref=f'PDF match {h[3]} ({h[4]})'
            if ref not in notes:
                notes.append(ref)
    return choice,notes,review

def srt(cues):
    return ''.join(f'{i}\n{stamp(c.a)} --> {stamp(c.b)}\n{c.text}\n\n' for i,c in enumerate(cues,1))

def render(cues,retries,zones,duration,g):
    final,records=[],[]
    marked=0
    for i,c in enumerate(cues):
        parts=retries.get(i,[])
        # Compare like with like if the retry starts with earlier speech.
        candidate=parts
        if 'Repetition across captions' in c.why:
            prior={key(' '.join(x.text for x in final[-k:]))
                   for k in range(2,min(12,len(final))+1) if c.a-final[-k].a<=12000}
            for k in range(len(parts)-1,0,-1):
                prefix=key(' '.join(x.text for x in parts[:k]))
                if len(prefix)>=14 and prefix in prior and not key(c.text).startswith(prefix):
                    candidate=parts[k:]
                    break
        selected,notes,review=decide(c,candidate,g)
        if candidate is not parts and 'Accepted second pass' in notes:
            notes.append('Removed overlap with preceding caption')
        accepted=[]
        for row in selected:
            active=sum(overlap(row,z) for z in zones)
            if zones and not active and not parts and ('Possible hallucination' in c.why or 'Adjacent repetition' in c.why):
                notes.append('Removed unsupported text over silence')
                review=True
                continue
            prev=final[-1] if final else None
            if prev and key(prev.text)==key(row.text) and len(key(row.text))>=4 and (
                    overlap(row,(prev.a,prev.b))>=max(1,.5*(row.b-row.a)) or
                    ('Adjacent repetition' in c.why and not parts and active<200 and zones)):
                notes.append('Removed duplicate speech')
                review=True
                continue
            a=max(0,row.a,prev.b if prev else 0)
            b=min(duration,row.b)
            if b<=a:
                if prev:
                    prev.text+=' '+row.text
                    accepted.append(prev)
                    notes.append('Merged invalid interval into preceding caption')
                    review=True
                    continue
                a=max(0,min(a,duration-100))
                b=min(duration,a+100)
            if (a,b)!=(row.a,row.b):
                notes.append('Adjusted caption timing')
                review=True
            row.a,row.b=a,b
            accepted.append(row)
            final.append(row)
        if c.why or notes:
            if review:
                marked+=1
            status='Check audio' if review else 'Checked'
            records.append('\n'.join([f"## {stamp(c.a)} · {status}",'',
                ' / '.join(c.why+notes) or 'Formatting','',
                f'- First pass ({c.score:.2f})  {c.text or "No speech detected"}',
                '- Second pass  '+(' '.join(p.text for p in parts) or 'No alternative'),
                '- Final  '+(' '.join(p.text for p in accepted) or 'Omitted')]))
    header=['# Transcript review','',f'Flagged for review · {marked} of {len(records)}',
            '','Scores reflect average token confidence. Times refer to the original recording.',
            '','## PDF references','',*g.notes,'',f'PDF term candidates · {len(g.terms)}',
            '',g.prompt() or 'Audio only']
    return final,'\n'.join(header)+'\n\n'+'\n\n'.join(records)+'\n'

def run(wav,cpu,g,log,mode='auto'):
    g=copy(g)
    g.notes=[f'Language mode · {speech.MODES[mode]}',*g.notes]
    with wave.open(str(wav)) as audio:
        duration=audio.getnframes()//16
    raw,zones,regions=speech.first_pass(wav,duration,mode,cpu,g,log)
    if regions:
        gaps=[(a,b) for a,b in zip([0]+[r[1] for r in regions],[r[0] for r in regions]+[duration]) if b-a>=10000]
        if gaps:
            log(f'Long gaps in detected speech · {len(gaps)} · See Review')
            g.notes.append('Long gaps in speech detection. Check quiet voices or background audio at these positions.')
            g.notes.extend(f'- {stamp(a)} – {stamp(b)}' for a,b in gaps)
    if DEEP:
        from precision import second_pass
        return second_pass(wav,cpu,g,log,raw,duration,mode,regions)
    original=srt(raw) or 'No speech detected\n'
    cues=plan(phrases(raw),duration,zones,g)
    for c in cues:
        if mode=='auto' and speech.bilingual(c.text):
            c.why.append('Korean and English in one passage')
    retries=recheck(wav,cues,zones,duration,cpu,g,log,mode,regions)
    final,report=render(cues,retries,zones,duration,g)
    if not final:
        raise ValueError('No speech detected. Check the recording and its volume.')
    return ['\n'.join(c.text for c in final)+'\n',srt(final),original,report]
