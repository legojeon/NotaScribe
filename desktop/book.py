import local
"""Offline two-column reader for a PDF with one or more audio tracks."""
from base64 import b64encode
from html import escape as esc
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

def sections(files):
    groups=[]
    for number,txt in enumerate(files,1):
        current=None
        first=True
        for block in txt.read_text(encoding='utf-8').split('\n\n'):
            block=block.strip()
            if not block or block.startswith('Page matches are estimated'):
                continue
            heading=re.fullmatch(r'\[(?:Page (\d+)|Page uncertain)\]',block)
            if heading:
                current=int(heading[1]) if heading[1] else None
                continue
            if not groups or groups[-1][0]!=current:
                groups.append((current,[]))
            if first and number>1:
                groups[-1][1].append(f'Recording {number}')
            groups[-1][1].append(block)
            first=False
    return groups

def save(z,info,files,target,title):
    if target.exists() or info.file_size>512*1024**2:
        return
    groups=sections(files)
    if not any(num for num,_ in groups):
        return
    chunks=[]
    options=[]
    size=0
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.reader-') as folder:
        pdf=Path(folder)/'source.pdf'
        with z.open(info) as src,pdf.open('wb') as out:
            shutil.copyfileobj(src,out)
        for i,(num,paras) in enumerate(groups):
            tag=f'Page {num}' if num else 'Page uncertain'
            options.append(f'<option value="s{i}">{tag} · {esc(paras[0][:26])}</option>')
            card=''
            if num and 1<=num<=500:
                jpg=local.jpeg(pdf,num-1)
                if not jpg.startswith(b'\xff\xd8'):
                    raise ValueError('Could not render the PDF page')
                size+=len(jpg)
                if size>80*1024**2:
                    raise ValueError('Page images exceed 80 MiB.')
                data=b64encode(jpg).decode('ascii')
                card=f'<button class="photo" aria-label="Zoom in on {tag}"><img loading="lazy" alt="Slide for {tag}" src="data:image/jpeg;base64,{data}"><span>{tag}　↗</span></button>'
            body=''.join(f'<p>{esc(text)}</p>' for text in paras)
            chunks.append(f'<section id="s{i}"><aside><h2>{tag}</h2><div class="slides">{card}</div></aside><article>{body}</article></section>')
        tmp=Path(folder)/'reader.html'
        tmp.write_text(render(title,options,chunks),encoding='utf-8')
        local.publish(tmp,target)

def render(title,options,chunks):
    page='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>'''+esc(title)+''' · Transcript</title><style>
*{box-sizing:border-box}html{scroll-padding-top:76px}body{margin:0;background:#f8faff;color:#222925;font-family:-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;word-break:keep-all;overflow-wrap:anywhere}header{background:#162c59;color:white;position:sticky;top:0;z-index:2}nav,main{width:min(1400px,92%);margin:auto}nav{display:flex;align-items:center;gap:10px;height:66px}nav a{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0;font-size:19px;font-weight:700;color:white;text-decoration:none;margin-right:auto;letter-spacing:-.04em}select,button{cursor:pointer;font:inherit;color:inherit}select{font-size:15px;max-width:45vw;border:1px solid #ffffff60;background:#162c59;padding:9px 12px;border-radius:6px}button{background:transparent;border:0}nav button{font-size:20px;padding:6px;width:34px;border-radius:4px}nav button:hover{background:#ffffff24}button:disabled{opacity:.3}#bar{position:absolute;height:3px;background:#ffbf32;bottom:0;left:0;width:0}
.intro{font-size:15px;line-height:1.65;color:#59655e;padding:23px 0 19px}section{border-top:1px solid #d2d6cc;padding:36px 0 68px;display:grid;grid-template-columns:46% minmax(0,1fr);gap:5%;align-items:start}aside{position:sticky;top:98px}.rubric{color:#96522d;letter-spacing:.05em;font-weight:700;font-size:14px}h2{color:#162c59;letter-spacing:-.045em;font-size:clamp(22px,2.3vw,32px);line-height:1.3;margin:10px 0 24px}.slides{display:grid;gap:12px;max-height:calc(100vh - 245px);overflow:auto}.photo{display:block;position:relative;padding:0;border:1px solid #d6d6ce;border-radius:5px;overflow:hidden;background:white;cursor:zoom-in}.photo img{width:100%;height:auto;display:block;max-height:64vh;object-fit:contain}.photo span{position:absolute;right:7px;bottom:6px;background:#193a36df;color:white;font-size:13px;border-radius:4px;padding:5px 10px}p{margin:0 0 1.1em;font-size:18px;line-height:1.92;letter-spacing:-.012em}article{max-width:710px}dialog{border:none;padding:0;width:96vw;max-width:1800px;max-height:96vh;background:white}dialog::backdrop{background:#111a19df}dialog img{width:100%;display:block;height:auto;cursor:zoom-in}dialog img.big{width:1750px;cursor:zoom-out}dialog button{position:fixed;right:3vw;top:3vh;padding:10px 18px;color:white;background:#162c59;border-radius:4px;z-index:2}
@media(max-width:780px){nav a{font-size:15px}nav{gap:3px;height:58px}nav button{width:27px;font-size:17px}select{max-width:41vw;font-size:14px;padding:7px 4px}.intro{font-size:14px}section{display:block;padding:24px 0}aside{position:static;margin-bottom:25px}.slides{max-height:none}p{font-size:17px;line-height:1.82}h2{margin-bottom:16px}}
@media print{header,dialog{display:none}section{display:block;break-before:page}aside{position:static}.slides{max-height:none}.photo{max-width:72%}p{font-size:11pt;line-height:1.55}}
</style>
<header><nav><a href="#top">'''+esc(title)+'''</a><button id="prev" aria-label="Previous section">←</button><select id="pick" aria-label="Go to page">''' + ''.join(options)+'''</select><button id="next" aria-label="Next section">→</button></nav><div id="bar"></div></header>
<main id="top"><div class="intro">Page matches are estimated from the audio and PDF. Click a page to zoom in.</div>'''+''.join(chunks)+'''</main>
<dialog id="popup"><button id="close">Close ×</button><img alt="Enlarged notes"></dialog>
<script>
const q=s=>document.querySelector(s),all=[...document.querySelectorAll('section')],pick=q('#pick'),pop=q('#popup'),img=q('dialog img');
function jump(i){if(all[i])all[i].scrollIntoView()}
pick.onchange=()=>jump(pick.selectedIndex);q('#prev').onclick=()=>jump(pick.selectedIndex-1);q('#next').onclick=()=>jump(pick.selectedIndex+1);
function position(){let i=0; for(let j=0;j<all.length;j++)if(all[j].getBoundingClientRect().top<=100)i=j;
if(innerHeight+scrollY>=document.documentElement.scrollHeight-3)i=all.length-1;
pick.selectedIndex=i;q('#prev').disabled=i===0;q('#next').disabled=i===all.length-1;
q('#bar').style.width=100*scrollY/Math.max(1,document.documentElement.scrollHeight-innerHeight)+'%'}
window.addEventListener('scroll',position,{passive:true});position();
document.querySelectorAll('.photo').forEach(b=>b.onclick=()=>{img.src=b.querySelector('img').src;img.className='';pop.showModal();pop.scrollTo(0,0)});
img.onclick=()=>img.classList.toggle('big');q('#close').onclick=()=>pop.close();pop.onclick=e=>{if(e.target===pop)pop.close()};
</script></html>'''
    return page
