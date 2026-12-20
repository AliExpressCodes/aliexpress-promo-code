"""Generate a portable preview of the current build."""
import base64
from build import *
def data(path,mime):
    return 'data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode()
s='<!doctype html><html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>'+Path('style.css').read_text()+'</style><body>'
for loc,p in pages.items():
    body=render(loc,p)
    for target,path in paths.items():
        href=('' if loc=='en' else '../')+(path[1:] or './')
        body=body.replace('href="'+href+'"','href="#'+target+'"')
    body=body.replace('href="../"','href="#en"')
    body=re.sub(r'src="(?:\.\./)?(flags/[^"]+|promo.webp)"',r'data-file="\1"',body)
    s+=f'<template id="{loc}">{body}</template>'
files={'promo.webp':data(Path('promo.webp'),'image/webp')}
for f in Path('flags').glob('*.svg'):files[str(f)]=data(f,'image/svg+xml')
s+='<script>const images='+json.dumps(files)+''';
const t=document.getElementById(location.hash.slice(1))||document.getElementById("en");
document.documentElement.lang=t.id;
document.documentElement.dir=t.id==='ar-SA'?'rtl':'ltr';
document.body.append(t.content.cloneNode(true));
document.title=document.querySelector('h1').textContent;
document.querySelectorAll('[data-file]').forEach(el=>el.src=images[el.dataset.file]);
window.onhashchange=()=>location.reload();
document.querySelectorAll('.jump a').forEach(a=>a.onclick=e=>{e.preventDefault();document.getElementById(a.hash.slice(1)).scrollIntoView()});
'''+Path('app.js').read_text()+'</script></body></html>'
Path('preview.html').write_text(s)
