"""Estimate slide boundaries from PDF and speech. No handwriting timestamps assumed."""
from collections import Counter, defaultdict
import math
import re
import unicodedata

STOP=set('그래서 우리가 여기 저는 이거 경우 이렇게 그런 어떤 지금 대한 그러면 그리고 합니다 입니다 이런 다음 그다음 사실 있는 하는 하고 이게 하나 여러 얘기 이야기 때문 역시 오늘날 그렇죠 이러한 사람 그게 만든 지역 이것 부분 일반적 정말 보면 된다 있습니다 거예요 어떻게 나중에 물론 계속 있죠 이것은 하게 그러니까 굉장히 대해서 생각 했던 것을 다른 것들 많이 얘기를 the this for and from have with there these then which'.split())
END=re.compile(r'[.?!。…][”’"\)]?$|(?:입니다|습니다|거예요|이에요|잖아요|인데요|하죠|그렇죠|거죠|겠죠|있어요|합니다|됩니다|해요)$')
TURN=re.compile(r'^(?:자[ ,]|그렇다면|이번에|다음은|그다음에|그러면 이제|그럼 이제|여기 보시면|다음으로|자 이제|이제 여기|넘어가)')
RECAP=re.compile(r'^.{0,35}(?:정리|요약)(?:를|을)?\s*(?:해\s*보|해\s*볼|하겠|하면|해\s*드리)')
def paragraphs(lines,limit=195):
    result=[]
    text=''
    for line in lines:
        s=line.strip()
        if not s: continue
        if text and (RECAP.search(s) or (len(text)>=limit and END.search(text)) or len(text)>limit*1.65 or
                     (len(text)>limit*.51 and TURN.search(s))):
            result.append(text)
            text=''
        text=(text+' '+s).strip()
    if text: result.append(text)
    return result

def terms(s):
    words=re.findall('[가-힣]{2,}|[a-z]{3,}|[0-9]{3,}',unicodedata.normalize('NFKC',s).lower())
    out=set()
    for word in words:
        if word in STOP or len(word)>32: continue
        w=re.sub('(?:으로부터|에서는|에서|이라는|이라고|(?:으로|들은|들이|들의|들을|부터|에게|하고|이란|라는|라고|까지)|[이가을를은는의와과에도])$','',word)
        if len(w)<2: w=word
        if w in STOP: continue
        out.add('='+w)
        for n in (2,3,4):
            out.update(w[j:j+n] for j in range(len(w)-n+1) if w[j:j+n] not in STOP)
    return out

def align(blocks,pages):
    """Weighted lexical evidence plus a transition cost. Skips and returns are allowed."""
    if not pages or not blocks: return [None]*len(blocks)
    count=len(pages)
    lookup=defaultdict(list)
    titles=[]
    for i,(_,page) in enumerate(pages):
        headline=terms(' '.join(page.splitlines()[:3])[:100])
        titles.append({w for w in headline if w.startswith('=') and len(w)>=4})
        words=terms(page[:18000])
        norm=(1+len(words)/170)**.33
        for word in words:
            lookup[word].append((i,(1.8 if word in headline else 1)/norm))
    freq=Counter(x for b in blocks for x in terms(b))
    costs=[]
    for b in blocks:
        evidence=[0.]*count
        for w in terms(b):
            refs=lookup.get(w,())
            if not refs: continue
            weight=(1.45 if w.startswith('=') else {2:.27,3:.74,4:.95}[len(w)])
            weight*=math.log(1+count/len(refs))/math.log(1+count)
            weight/=max(1,(freq[w]/max(2,len(blocks)*.09))**.45)
            for i,scale in refs: evidence[i]+=weight*scale
        costs.append(evidence)
    if max(map(max,costs))<1.0: return [None]*len(blocks)
    # Cumulative best paths, with a fixed-cost fallback for long jumps.
    scores=[0.]*count
    back=[]
    for t,row in enumerate(costs):
        best=max(range(count),key=scores.__getitem__)
        trace=[]
        next_scores=[]
        for j,value in enumerate(row):
            options=[(scores[j],j),(scores[best]-7.5,best)]
            for k in range(max(0,j-5),min(count,j+3)):
                if k==j: continue
                penalty=2.7+.8*(j-k-1) if k<j else 6.5
                if TURN.search(blocks[t]): penalty*=.75
                options.append((scores[k]-penalty,k))
            score,prev=max(options)
            trace.append(prev)
            next_scores.append(score+min(9,value))
        scores=next_scores
        back.append(trace)
    cur=max(range(count),key=scores.__getitem__)
    path=[]
    for trace in reversed(back):
        path.append(cur)
        cur=trace[cur]
    path.reverse()
    # A unique title introduced later in a section is stronger than shared body text.
    # Search only the first few paragraphs after a predicted transition.
    starts=[i for i in range(len(path)) if not i or path[i]!=path[i-1]]+[len(path)]
    for k in range(1,len(starts)-1):
        first,stop=starts[k:k+2]
        j=path[first]
        search=titles[j]-titles[path[first-1]]
        if not search or stop-first<3: continue
        for pos in range(first,min(stop,first+10)):
            if search & terms(blocks[pos]) and costs[pos][j]>=2:
                if pos>first and (any(len(w)>=5 for w in search & terms(blocks[pos])) or max(row[j] for row in costs[first:pos])<max(3,costs[pos][j]*.65)):
                    path[first:pos]=[path[first-1]]*(pos-first)
                break
    # Verbal transitions can precede the title, especially on picture-only slides.
    cue=re.compile(r'^(?:자[ ,]+)?(?:그러면 |그렇다면 |이번에는 )?(?:이제 |다음으로 )?.{0,30}(?:보겠습니다|볼까요|살펴보|넘어가|시작된 게)')
    for k in range(1,len(starts)-1):
        first,stop=starts[k:k+2]
        before=starts[k-1]
        choices=[t for t in range(max(before+1,first-2),min(first+6,stop)) if cue.search(blocks[t])]
        if choices:
            at=min(choices,key=lambda t:abs(t-first))
            path[max(before+1,first-2):at]=[path[before]]*(at-max(before+1,first-2))
            path[at:stop]=[path[stop-1]]*(stop-at)
    # A closing recap often mentions topics from earlier slides in rapid succession.
    # Extend a well-supported final slide only up to an explicit recap cue.
    if count>1 and len(set(name.rsplit(' ',1)[0] for name,_ in pages))==1:
        for at in range(len(path)-2,len(path)*7//10-1,-1):
            if not RECAP.search(blocks[at]):
                continue
            tail=costs[at:]
            totals=[sum(row[j] for row in tail) for j in range(count)]
            if totals[-1]<1.05*max(totals[:-1]) or sum(row[-1]>=1.5 for row in tail)<max(2,len(tail)*.5):
                continue
            path[at:]=[count-1]*len(tail)
            # Brief references to previously covered slides, with no
            # transition, can be the conclusion of the current topic.
            pos=at
            while pos>0:
                start=pos-1
                while start and path[start-1]==path[pos-1]:
                    start-=1
                if (start==0 or pos-start>3 or at-start>6 or path[start]>max(path[:start])
                    or any(cue.search(b) or TURN.search(b) for b in blocks[start:pos])):
                    break
                pos=start
            if pos<at and pos>=4 and len(set(path[pos-4:pos]))==1:
                path[pos:at]=[path[pos-1]]*(at-pos)
            break
    # Avoid attaching unsupported long stretches to a distant match.
    anchors={i for i,j in enumerate(path) if costs[i][j]>=.95}
    for i,j in enumerate(path):
        if not any(k in anchors and path[k]==j for k in range(max(0,i-10),min(len(path),i+11))):
            path[i]=None
    return path

def sections(lines,pages):
    blocks=paragraphs(lines,115)
    path=align(blocks,pages)
    groups=[]
    for i,b in zip(path,blocks):
        if not groups or groups[-1][0]!=i: groups.append((i,[]))
        groups[-1][1].append(b)
    # A picture with a very short caption can be covered in a single sentence.
    # Recover an omitted picture only between adjacent anchored pages and when
    # a distinct caption word is spoken right at that transition.
    result=[]
    for i,items in groups:
        prev=result[-1][0] if result else None
        if i is not None and prev is not None and i==prev+2 and len(pages[i-1][1])<120:
            middle=pages[i-1][1]
            neighbors=terms(pages[prev][1]) | terms(pages[i][1])
            labels=[w[1:] for w in terms(middle)-neighbors if w.startswith('=') and len(w)>=4]
            next_labels=[w[1:] for w in terms(pages[i][1])-terms(middle) if w.startswith('=') and len(w)>=4]
            transition=result[-1][1][-1]+' '+items[0]
            a=min((transition.find(w) for w in labels if w in transition),default=-1)
            b=min((transition.find(w,a+1) for w in next_labels if transition.find(w,a+1)>a),default=-1)
            if 0<a<b and transition[a-1].isspace() and transition[b-1].isspace():
                result[-1][1][-1]=transition[:a].strip()
                result.append((i-1,[transition[a:b].strip()]))
                items[0]=transition[b:].strip()
        result.append((i,items))
    return result

def render(lines,pages):
    if not pages or not any(s.strip() for _,s in pages):
        return '\n\n'.join(paragraphs(lines))+'\n'
    groups=sections(lines,pages)
    if not any(i is not None for i,_ in groups):
        return '[Page uncertain]\n\n'+'\n\n'.join(paragraphs(lines))+'\n'
    multi=len(set(p[0].rsplit(' ',1)[0] for p in pages))>1
    out=['Page matches are estimated from the transcript and PDF.']
    for i,items in groups:
        label='Page uncertain'
        if i is not None:
            filename,number=pages[i][0].rsplit(' ',1)
            label=(filename+' · ' if multi else '')+'Page '+number
        out.extend(['['+label+']',*items])
    return '\n\n'.join(out)+'\n'
