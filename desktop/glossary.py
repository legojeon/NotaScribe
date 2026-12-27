import local
"""Build a local glossary. PDF text is data, never instructions or a transcript."""
import collections
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path

OCR = Path(__file__).with_name('pdf-ocr')
WORDS = re.compile(r"[가-힣]{2,20}|[A-Za-z][A-Za-z-]{1,29}")
STOP = set("the of from by an to as for and is in or are on a with it this that we be can not at if which these our was will but all have into how such example lecture page university copyright https www com 강의 페이지 있습니다 합니다 대한 위한 이런 또는 경우 있는 없는 다음 이렇게 그래서 그리고".split())
PARTICLES = ('에서는','에서','으로','에는','까지','부터','이란','을','를','은','는','이','가','과','와','의','에','도')
def base(word):
    for end in PARTICLES:
        if word.endswith(end) and len(word)-len(end)>=2:
            return word[:-len(end)]
    return word

def extract(file):
    pages, notes = [], []
    pages=local.text_pages(file)
    def needs_ocr(s):
        letters=sum(c.isalpha() for c in s)
        recognized=len(re.findall('[가-힣A-Za-z]',s))
        return recognized<12 or recognized<.60*letters or s.count('\ufffd')>5
    sparse = [i for i,s in enumerate(pages) if needs_ocr(s)]
    if sparse:
        count = 0
        for start in range(0,len(sparse),20):
            try:
                for i,text in local.ocr(file,sparse[start:start+20]):
                    if text.strip() and (len(''.join(WORDS.findall(text))) > len(''.join(WORDS.findall(pages[i]))) or not needs_ocr(text)):
                        pages[i] = text
                        count += 1
            except Exception:
                notes.append('OCR unavailable')
                break
        notes.append(f'OCR matches · {count}/{len(sparse)}')
    if len(pages)==500:
        notes.append('Limited to the first 500 pages')
    return pages, notes

# Pronunciations are used only when the acronym is printed in the same lecture.
LETTERS=dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ',
    '에이 비 씨 디 이 에프 지 에이치 아이 제이 케이 엘 엠 엔 오 피 큐 알 에스 티 유 브이 더블유 엑스 와이 지'.split()))
def acronym_pattern(word):
    if not re.fullmatch('[A-Z]{2,7}',word) or 'Z' in word:
        return None
    sounds=[LETTERS[c] for c in word]
    if len(''.join(sounds))<3:
        return None
    return re.compile(r'(?<![가-힣A-Za-z])'+r'\s*'.join(sounds)+
                      r'(?=$|[^가-힣]|(?:에서|으로|이란|라고|입니다|라는|은|는|과|와|를|을|이|가|의|도|에)(?:$|[^가-힣]))')

class Glossary:
    def __init__(self, pages=(), notes=()):
        self.notes = list(notes)
        self.pages = list(pages)
        counts, examples, sources = collections.Counter(), {}, {}
        for tag, page in self.pages:
            for line in unicodedata.normalize('NFKC',page[:30000]).splitlines():
                words = WORDS.findall(line)
                if not words or len(words)>60:
                    continue
                for i,word in enumerate(words):
                    if word.lower() in STOP or word.endswith(('습니다','합니다','입니다')):
                        continue
                    for size in range(1,min(3,len(words)-i)+1):
                        group = words[i:i+size]
                        if any(w.lower() in STOP for w in group) or any(w.isascii()!=word.isascii() for w in group):
                            break
                        term = ' '.join(group)
                        if len(term)>45 or (size==1 and len(term)<3 and not word.isupper()):
                            continue
                        key = term.lower()
                        counts[key] += 1
                        examples.setdefault(key,term)
                        sources.setdefault(key,tag)
        def score(k):
            t = examples[k]
            return min(counts[k],12)*3 + (3 if t.isupper() else 0) + (2 if ' ' in t else 0)
        ranked = sorted(counts,key=score,reverse=True)[:3500]
        self.terms = {examples[k]:sources[k] for k in ranked}
        self.bycase = {x.lower():x for x in self.terms if x.isascii() and ' ' not in x and
                       (len(x)>=4 and any(c.isupper() for c in x[1:]) or x.isupper() and len(x)>=3)}
        self.sounds={t:pat for t in self.terms if (pat:=acronym_pattern(t))}
        self.english=collections.defaultdict(set)
        for t in self.terms:
            if t.isascii() and ' ' not in t and (len(t)>=5 or (len(t)>=3 and t.isupper())):
                for j in range(len(t)):
                    self.english[t[:j].lower()+'?'+t[j+1:].lower()].add(t)
        self.lowered={t.lower() for t in self.terms}
        self.patterns = collections.defaultdict(set)
        # Only one differing Hangul syllable, anchored by an intact neighbouring word.
        for t in self.terms:
            if t.isascii() or ' ' not in t:
                continue
            for j,c in enumerate(t):
                if c!=' ':
                    self.patterns[t[:j]+'?'+t[j+1:]].add(t)
        self.key = hashlib.sha256('\n'.join(sorted(self.terms)).encode()).hexdigest()[:10]

    def prompt(self, focus=(), english=False):
        terms = []
        for term in list(focus)+list(self.terms)[:160]:
            if english and not term.isascii(): continue
            if any(term in t for t in terms) or len(term.split())>3:
                continue
            if len((', '.join(terms+[term])).encode())>220:
                continue
            terms.append(term)
            if len(terms)==14:
                break
        return ', '.join(terms) + '.' if terms else ''

    def matches(self,text):
        words = list(re.finditer('[가-힣]+',text))
        hits = [(-1,'',m.group(),t,self.terms[t],0) for t,pat in self.sounds.items() if (m:=pat.search(text))]
        for token in re.finditer(r'(?<![A-Za-z0-9])[A-Za-z]{3,29}(?![A-Za-z0-9])',text):
            w=token.group().lower()
            if w in self.lowered or w in STOP:
                continue
            options=set()
            for j in range(len(w)):
                options.update(self.english.get(w[:j]+'?'+w[j+1:],()))
            if len(options)==1:
                t=options.pop()
                hits.append((-2,'',token.group(),t,self.terms[t],0))
        for i in range(len(words)):
            for size in (3,2):
                group = words[i:i+size]
                if len(group)!=size:
                    continue
                parts = [w.group() for w in group]
                if any(len(w)<2 for w in parts) or not re.fullmatch('[가-힣 ]+', text[group[0].start():group[-1].end()]):
                    continue
                for tail in dict.fromkeys((parts[-1],base(parts[-1]))):
                    phrase = ' '.join(parts[:-1]+[tail])
                    if len(phrase)>45 or phrase in self.terms:
                        break
                    found = set()
                    for j,c in enumerate(phrase):
                        if c!=' ':
                            found.update(self.patterns.get(phrase[:j]+'?'+phrase[j+1:],()))
                    if len(found)!=1:
                        continue
                    target = found.pop()
                    idx = next(k for k,(a,b) in enumerate(zip(phrase,target)) if a!=b)
                    a,b = phrase[idx],target[idx]
                    # Require the same vowel and final consonant, or the same initial and vowel.
                    x,y = ord(a)-44032,ord(b)-44032
                    if (x%588!=y%588 and x//28!=y//28) or a in '안못없있전후상하좌우증감양음' or b in '안못없있전후상하좌우증감양음':
                        continue
                    if any(re.search(r'시각|시간|오전|오후|분간|시작|종료|요일|마이너스|플러스',w) for w in (phrase,target)):
                        continue
                    n = phrase[:idx].count(' ')
                    word = group[n]
                    # Never change a grammatical suffix, quantity, or an isolated short word.
                    if not re.fullmatch('[가-힣 ]+',target) or idx==len(phrase)-1 or len(phrase.replace(' ',''))<4:
                        continue
                    pos = word.start()+idx-phrase.rfind(' ',0,idx)-1
                    if text[pos]!=a:
                        continue
                    hits.append((pos,b,phrase,target,self.terms[target],size))
                    break
        return hits

    def confirmed_phrase(self,first,second):
        """One changed word, anchored to unchanged words in a slide phrase."""
        if not self.terms:return None
        def tokens(text):
            return [base(w).casefold() for w in re.findall(r'[가-힣]+|[a-zA-Z]+|[0-9]+',text)]
        old,new=tokens(first),tokens(second)
        if len(old)!=len(new) or len(new)<3:return None
        changes=[i for i,(x,y) in enumerate(zip(old,new)) if x!=y]
        if len(changes)!=1:return None
        i=changes[0]
        if min(len(old[i]),len(new[i]))<2 or not old[i].isalpha() or not new[i].isalpha():return None
        if old[i].isascii()!=new[i].isascii() or old[i] in self.lowered:return None
        if old[i] in ('오전','오후','새벽','정오','자정','not','never','none','without','before','after'):return None
        for start in range(max(0,i-2),min(i,len(new)-3)+1):
            term=' '.join(new[start:start+3])
            if term in self.lowered and ' '.join(old[start:start+3]) not in self.lowered:
                return term
        return None

    def normalize(self,text,verified=()):
        changes = []
        for term,pat in self.sounds.items():
            def fold(m):
                changes.append(f'{m.group()} → {term} ({self.terms[term]})')
                return term
            text=pat.sub(fold,text)
        for pos,_,old,new,tag,_ in self.matches(text):
            if pos==-2 and new in verified:
                text=re.sub(r'(?<![A-Za-z0-9])'+re.escape(old)+r'(?![A-Za-z0-9])',new,text)
                changes.append(f'{old} → {new} ({tag}, confirmed on second pass)')
        used = set()
        for pos,char,old,new,tag,size in self.matches(text):
            if pos<0 or pos in used or (size<3 and new not in verified):
                continue
            used.add(pos)
            text = text[:pos]+char+text[pos+1:]
            changes.append(f'{old} → {new} ({tag})')
        def case(m):
            w=m.group()
            canonical=self.bycase.get(w.lower(),w)
            if w!=canonical:
                changes.append(f'{w} → {canonical} ({self.terms[canonical]})')
            return canonical
        text=re.sub(r'(?<![A-Za-z0-9])[A-Za-z-]+(?![A-Za-z0-9])',case,text)
        if self.sounds:
            text=re.sub(r'(?<![A-Za-z])([A-Z]{2,7}) +(을|를|이|가|은|는|의|에서|와|과)(?=\s|$|[.,!?])',
                        lambda m:m[1]+m[2] if m[1] in self.sounds else m[0],text)
        return text,changes

def from_zip(z, pdfs, parent, log):
    pages,notes=[],[]
    if not pdfs:
        return Glossary(notes=['No PDF'])
    total = 0
    with tempfile.TemporaryDirectory(dir=parent,prefix='.pdf-') as folder:
        file=Path(folder)/'source.pdf'
        if len(pdfs)>12:
            notes.append('Using the first 12 PDFs')
        for info in pdfs[:12]:
            name=Path(info.filename).name
            total+=info.file_size
            if total>512*1024**2:
                notes.append('Skipping remaining PDFs above the 512 MiB limit')
                break
            try:
                with z.open(info) as src, file.open('wb') as out:
                    shutil.copyfileobj(src,out)
                strings,extra=extract(file)
                pages.extend((f'{name} {i+1}',s) for i,s in enumerate(strings))
                notes.append(' · '.join([f'{name} · Pages read: {len(strings)}', *extra]))
            except Exception as e:
                notes.append(f'{name} could not be processed {e}')
    for line in notes: log(line)
    g=Glossary(pages,notes)
    log(f'PDF term candidates · {len(g.terms)}' if g.terms else 'No readable terms found. Using audio only.')
    return g
