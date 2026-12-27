"""Decode the complete recording in independent phrases, including VAD gaps."""
import array, math, re, statistics, wave
from pathlib import Path
from difflib import SequenceMatcher
import local
import speech
import review as r

def boundaries(wav,duration):
    audio=local.run([local.FF,'-nostdin','-v','error','-i',wav,'-af','highpass=f=100',
                     '-ar','2000','-ac','1','-f','s16le','-'])
    samples=array.array('h',audio.stdout)
    energy=[math.log(1+sum(x*x for x in samples[i:i+40])) for i in range(0,len(samples),40)]
    def score(i):
        tier=energy[i-5:i+5]
        return .55*max(tier)+.45*sum(tier)/len(tier)+.16*max(energy[i-12:i+12])
    cuts=[0]
    while duration-cuts[-1]>29200:
        local.check()
        lo=(cuts[-1]+(15000 if duration-cuts[-1]<40000 else 21100))//20
        hi=min((cuts[-1]+28300)//20,(duration-6800)//20)
        cuts.append(min(range(lo,hi),key=lambda i:score(i)+.004*(hi-i))*20)
    return cuts+[duration]

def second_pass(wav,cpu,g,log,raw,duration,mode,regions):
    log('Full second pass · Splitting audio at quiet points')
    if regions:
        with wave.open(str(wav)) as f:
            full=list(speech.full_spans(f,regions,duration))
    else:
        cuts=boundaries(wav,duration)
        full=[(a,b,mode) for a,b in zip(cuts,cuts[1:])]
    final,notes=[],[]
    with wave.open(str(wav)) as audio:
        for start in range(0,len(full),10):
            paths=[]
            batch=full[start:start+10]
            spans=[(a,b) for a,b,_ in batch]
            log(f'Second pass {start+1}–{start+len(spans)} of {len(full)}')
            for a,b in spans:
                path=wav.parent/f'piece-{a}.wav'
                audio.setpos(a*16)
                buf=audio.readframes((b-a)*16)
                local.run([local.FF,'-v','error','-f','s16le','-ar','16000','-ac','1','-i','-',
                    '-af','highpass=f=80,volume=10dB,alimiter=level=false:limit=0.97:latency=true','-ar','16000',path],input=buf)
                paths.append(path)
            firsts=[' '.join(c.text for c in raw if a<=c.a<b and not r.SPAM.search(c.text)) for a,b in spans]
            decoded=speech.second_batch(paths,[lang for _,_,lang in batch],mode,cpu,g,log,texts=firsts)
            for path,(a,b,lang),rows,first in zip(paths,batch,decoded,firsts,strict=True):
                path.unlink()
                Path(str(path)+'.json').unlink()
                parts=[]
                for c in rows:
                    if not r.key(c.text) or r.SPAM.search(c.text): continue
                    c.a=max(a+c.a,parts[-1].b if parts else a)
                    c.b=min(b,c.b+a)
                    if c.a<c.b: parts.append(c)
                    elif parts: parts[-1].text+=' '+c.text
                second=' '.join(c.text for c in parts)
                key=r.key(second)
                loop=re.search(r'(.{3,70}?)\1{2,}',key)
                poor=not parts or statistics.fmean(c.score for c in parts)<.70
                sim=SequenceMatcher(None,r.key(first),key,autojunk=False).ratio()
                lost_switch=speech.bilingual(first) and not speech.bilingual(second)
                gap=lang=='auto' and not first and bool(regions)
                if gap and (poor or not re.search(r'[가-힣A-Za-z]{2,}',second) or len(key)*1000<1.3*(b-a)):
                    parts=[]
                if lost_switch or not parts or (loop and len(loop[0])>.42*len(key)) or (not first and poor and g.prompt() and key in r.key(g.prompt())):
                    if first and not re.search(r'(.{3,70}?)\1{2,}',r.key(first)):
                        parts=[r.Cue(a,b,first)]
                    else: parts=[]
                for part in parts:
                    part.text,_=g.normalize(part.text)
                if (first or second) and (gap or speech.acronym_hint(g,first) or lost_switch or poor or sim<.70 or loop or r.nums(first)!=r.nums(second)):
                    notes.append(f'## {r.stamp(a)} · Check audio\n\n- First pass  {first or "No speech detected"}\n- Second pass  {second or "No speech detected"}\n- Final  {" ".join(c.text for c in parts) or "Omitted"}')
                final+=parts
    if not final: raise ValueError('No speech detected. Check the recording.')
    report=['# Full transcript review',f'Segments to review · {len(notes)}','\n'.join(g.notes),g.prompt(),*notes]
    return ['\n'.join(c.text for c in final)+'\n',r.srt(final),r.srt(raw) or 'No speech detected\n','\n\n'.join(report)+'\n']
