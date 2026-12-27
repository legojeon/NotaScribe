"""Language routing for Korean, English and code-switching lectures."""
import array
from collections import Counter,defaultdict
from pathlib import Path
import re
import wave
import local

MODES={'auto':'Auto','ko':'Korean','en':'English'}

def bilingual(text):
    return bool(re.search('[가-힣]',text) and re.search('[A-Za-z]{2,}',text))

def hints(g,mode,focus=()):
    if mode=='en':
        # Keep Korean captions from biasing an English-only decode.
        return g.prompt(focus,english=True)
    if mode=='auto':
        latin=[t for t in g.terms if t.isascii() and (t.isupper() or ' ' in t)]
        korean=[t for t in g.terms if not t.isascii()]
        return g.prompt([*focus,*latin[:4],*korean[:3]])
    return g.prompt(focus)

def subdivide(audio,start,end,limit):
    """Split a continuous run near low energy, never at a fixed word boundary."""
    while end-start>limit:
        local.check()
        lo=start+limit//2
        hi=min(start+limit,end-2600)
        audio.setpos(lo*16)
        samples=array.array('h',audio.readframes((hi-lo)*16))
        levels=[sum(x*x for x in samples[i:i+320]) for i in range(0,len(samples),320)]
        pivot=min(range(3,len(levels)-3),key=lambda i:sum(levels[i-3:i+3])*(2-i/len(levels)))
        cut=lo+pivot*20
        yield start,cut
        start=cut
    yield start,end

def windows(audio,zones,duration,primary='auto'):
    # The VAD boundaries already include speech padding. Share short pauses,
    # leave long silences out of the initial pass and join tiny fragments.
    grouped=[]
    for left,right in sorted(zones):
        a,b=max(0,left),min(duration,right)
        if b<=a:continue
        if grouped and (a<grouped[-1][1] or (a-grouped[-1][1]<750 and
                min(b-a,grouped[-1][1]-grouped[-1][0])<1700)):
            grouped[-1][1]=max(grouped[-1][1],b)
        else:grouped.append([a,b])
    for prev,nxt in zip(grouped,grouped[1:]):
        if nxt[0]-prev[1]<=900:
            prev[1]=nxt[0]=(prev[1]+nxt[0])//2
    # The Korean/English profile affects segmentation and terminology only.
    # Auto still uses independent language detection for each speech section.
    short=primary in ('ko','en')
    for a,b in grouped:
        yield from subdivide(audio,a,b,14000 if short else 27000)

def first_pass(wav,duration,mode,cpu,g,log):
    import review as r
    if mode!='auto':
        (rows,),zones=r.decode([wav],r.FAST,cpu,log,language=mode,vad=True)
        return rows,zones,[]
    log('Finding speech and language boundaries…')
    detected=[]
    _,zones=r.decode([wav],r.FAST,cpu,log,language='auto',scan=True,
                     vad=True,short_pauses=True,detected=detected)
    primary=detected[0] if detected else 'auto'
    prompt=hints(g,mode) if primary in ('ko','en') else ''
    final,regions=[],[]
    with wave.open(str(wav)) as audio:
        if not zones:
            # Older builds can omit the VAD log. Never feed the PDF prompt to silence.
            audible=False
            while chunk:=audio.readframes(16000):
                local.check()
                if any(abs(x)>32 for x in array.array('h',chunk)):
                    audible=True
                    break
            if not audible:raise ValueError('No speech detected. Check the recording.')
            zones=[(0,duration)]
        spans=list(windows(audio,zones,duration,primary))
        for pos in range(0,len(spans),16):
            batch=spans[pos:pos+16]
            paths=[]
            log(f'First pass · Speech sections {pos+1}–{pos+len(batch)} of {len(spans)}')
            for a,b in batch:
                local.check()
                path=wav.parent/f'speech-{a}.wav'
                with wave.open(str(path),'wb') as part:
                    part.setparams(audio.getparams())
                    audio.setpos(a*16)
                    part.writeframes(audio.readframes((b-a)*16))
                paths.append(path)
            languages=[]
            # A new Whisper language decision for each file, with a single model load per batch.
            groups,_=r.decode(paths,r.FAST,cpu,log,prompt,
                              language='auto',detected=languages)
            fallback=defaultdict(list)
            for i,lang in enumerate(languages):
                if lang not in ('ko','en') and primary in ('ko','en') and batch[i][1]-batch[i][0]<3000:
                    fallback[primary].append(i)
            for lang,indices in fallback.items():
                rerun,_=r.decode([paths[i] for i in indices],r.FAST,cpu,log,hints(g,lang),language=lang)
                for i,rows in zip(indices,rerun):
                    groups[i]=rows
                    languages[i]=lang
            for (a,b),path,lang,rows in zip(batch,paths,languages,groups,strict=True):
                regions.append((a,b,lang))
                for c in rows:
                    c.a,c.b=max(a,c.a+a),min(b,c.b+a)
                    if c.a<c.b:
                        c.language=lang
                        final.append(c)
                    elif final and final[-1].a>=a:
                        final[-1].text+=' '+c.text
                path.unlink()
                Path(str(path)+'.json').unlink(missing_ok=True)
    counts=Counter(lang for _,_,lang in regions)
    if counts:
        summary='Speech sections · '+', '.join(f'{MODES.get(k,k)} {n}' for k,n in counts.items())
        log(summary)
        g.notes.append(summary)
    return final,zones,regions

def full_spans(audio,regions,duration):
    # Keep the first pass's language boundaries and restore every gap for
    # full review. Small gaps are padded onto the closest utterance.
    last=0
    for i,(a,b,lang) in enumerate(regions):
        if a-last>1000:
            for start,end in subdivide(audio,last,a,27000):
                yield start,end,'auto'
            last=a
        right=regions[i+1][0] if i+1<len(regions) else duration
        if right-b<=1000:b=right if i+1==len(regions) else (b+right)//2
        yield last,b,lang
        last=b
    if last<duration:
        for start,end in subdivide(audio,last,duration,27000):
            yield start,end,'auto'

def acronym_hint(g,text):
    # Only give a pronunciation hint for a unique near-match on the slides.
    from glossary import LETTERS
    if not bilingual(text):return ''
    targets={h[3] for h in g.matches(text) if h[0]==-2 and
             re.fullmatch('[A-Z]{3,6}',h[2]) and h[3] in g.sounds}
    if len(targets)!=1:return ''
    word=targets.pop()
    return word+' ('+' '.join(LETTERS[ch] for ch in word)+').'

def second_batch(paths,langs,mode,cpu,g,log,focus=(),allow_prompt=True,texts=None):
    """Reuse the first decision on short clips and keep result order intact."""
    import review as r
    groups=defaultdict(list)
    for i,lang in enumerate(langs):
        language=mode if mode!='auto' else lang
        special=acronym_hint(g,texts[i]) if texts and allow_prompt and language=='ko' else ''
        groups[language,special].append(i)
    output=[None]*len(paths)
    for (language,special),idx in groups.items():
        prompt=(special or hints(g,'en' if language=='en' else mode,focus)) if allow_prompt and language!='auto' else ''
        rows,_=r.decode([paths[i] for i in idx],r.FULL,cpu,log,prompt,language=language,beam=bool(special))
        for i,result in zip(idx,rows,strict=True):output[i]=result
    return output
