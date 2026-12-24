"""Build the public static files from the editable CSV and JSON files."""
import csv, json, os, re, shutil
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from html import escape as esc
from decimal import Decimal

os.chdir(Path(__file__).parent)
out=Path('_site')
base=os.environ.get('SITE_URL','http://localhost:8000').rstrip('/')
now=datetime.fromisoformat(os.environ['TEST_TIME']) if 'TEST_TIME' in os.environ else datetime.now(timezone.utc)
shop=json.loads(Path('content/shop.json').read_text())['url']
if not shop.startswith(('https://a.aliexpress.com/', 'https://www.aliexpress.com/')):
    raise ValueError('Invalid AliExpress URL')
pages=json.loads(Path('content/pages.json').read_text())
paths={k:'/' if k=='en' else '/'+k+'/' for k in pages}
if set(p.stem for p in Path('templates').glob('*.html'))!=set(paths):
    raise ValueError('Missing locale in pages.json')

def rows(file,columns):
    with open(file,encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=columns.split(): raise ValueError(file+' headers')
        for row in reader:
            if None in row or not all(row.values()) or row['enabled'] not in ('1','0'):
                raise ValueError(f'{file} line {reader.line_num}')
            yield row

campaigns={}
for c in rows('campaigns.csv','campaign scope start end timezone enabled'):
    key=c['campaign']
    if key in campaigns or not re.fullmatch('[a-zA-Z0-9_-]+',key) or c['scope'] not in {'global',*pages}:
        raise ValueError(c)
    first,last=date.fromisoformat(c['start']),date.fromisoformat(c['end'])
    if first>last or first.isoformat()!=c['start'] or last.isoformat()!=c['end']: raise ValueError(c)
    today=now.astimezone(ZoneInfo(c['timezone'])).date()
    c['active']=first<=today<=last and c['enabled']=='1'
    campaigns[key]=c

offers=[]
seen=set()
for o in rows('coupons.csv','campaign code discount_usd minimum_usd rule customer enabled'):
    c=campaigns[o['campaign']]
    key=(o['campaign'],o['code'],o['customer'])
    if key in seen or not re.fullmatch('[a-zA-Z0-9_-]{2,48}',o['code']): raise ValueError(o)
    seen.add(key)
    if o['rule'] not in ('gte','gt') or o['customer'] not in ('new','returning','any'):raise ValueError(o)
    if not all(re.fullmatch(r'[0-9]{1,7}(?:\.[0-9]{1,2})?',o[k]) for k in ['discount_usd','minimum_usd']):raise ValueError(o)
    if not 0<Decimal(o['discount_usd'])<=Decimal(o['minimum_usd']):raise ValueError(o)
    if c['active'] and o['enabled']=='1':offers.append(o)

import discovery
records=[discovery.record(o,campaigns[o['campaign']],base) for o in offers]
def scopes(loc):
    return (loc,'global','en-US') if loc=='en' else (loc,'global')

def local_items(loc):
    return [r for scope in scopes(loc) for r in records if r['scope']==scope]

def period(c):
    zone='PT' if c['timezone']=='America/Los_Angeles' else c['timezone']
    return f'<bdi dir="ltr">{c["start"]} – {c["end"]} ({esc(zone)})</bdi>'

def question_html(item):
    return f'<details><summary>{esc(item["question"])}</summary><p>{esc(item["answer"])}</p></details>'

def global_coupon_faq(items):
    groups=json.loads(Path('content/coupon-faq.json').read_text())
    links=[]
    sections=[]
    for group in groups:
        anchor='faq-'+group['id']
        title=esc(group['title'])
        guide=group['guide']
        if not re.fullmatch('[a-z-]+',anchor) or guide not in discovery.titles:
            raise ValueError('Invalid coupon FAQ topic or guide')
        links.append(f'<a href="#{anchor}">{title}</a>')
        sections.append(f'<h3 id="{anchor}">{title}</h3>')
        for item in group['items']:
            if 'example_scope' in item:
                scope=item['example_scope']
                market={'global':'Global','en-US':'US-only'}[scope]
                best=discovery.best_offer(items,scope,'returning',100)
                if best:
                    discount=Decimal(str(best['discount']))
                    item['answer']+=(
                        f' For a returning customer with a $100 eligible subtotal, the {market} code '
                        f'{best["code"]} would save {discovery.amount(discount)} if accepted, leaving '
                        f'{discovery.amount(100-discount)} before shipping and tax.')
            sections.append(question_html(item))
        sections.append(f'<a class="faq-guide" href="{guide}/">{esc(group["label"])} →</a>')
    return '<nav class="jump" aria-label="Coupon topics">'+''.join(links)+'</nav>'+''.join(sections)

def render(loc,page):
    lang=loc[:2]
    text=json.loads(Path('content',lang+'.json').read_text())
    labels=text['labels']
    template=Path('templates',loc+'.html').read_text()
    button=Path('templates',lang+'.button').read_text()
    cards=[]; table=[]; dates=[]; active=[]
    for scope in scopes(loc):
        group=[]
        for o in offers:
            c=campaigns[o['campaign']]
            if c['scope']!=scope:continue
            separate = loc=='en' and scope=='en-US'
            if not separate:active.append(o)
            us=scope=='en-US'
            prefix='USA · ' if us else ''
            when=period(c)
            if not separate and prefix+when not in dates:dates.append(prefix+when)
            buyer=o['customer']
            who=esc(labels['customers'][buyer])
            label='USA exclusive' if us and buyer=='any' else prefix+who
            badge=f'<small>{label}</small>' if us or buyer!='any' else ''
            saving,minimum,rule=o['discount_usd'],o['minimum_usd'],o['rule']
            discount=f'<bdi dir="ltr">${saving}</bdi>'
            condition=f'{esc(labels[rule])} <bdi dir="ltr">${minimum}</bdi>'
            tap=button.replace('@@code@@',o['code'])
            extra='data-exclusive ' if separate else ''
            attr=extra+f'data-start="{c["start"]}" data-end="{c["end"]}" data-min="{minimum}" data-off="{saving}" data-rule="{rule}" data-group="{buyer if buyer!="any" else ""}"'
            group.append(f'<article {attr}><small>{label}</small><strong>{esc(labels["discount"])} {discount}</strong>{condition}<p class="validity">{when}</p><div>{tap}</div><div data-report="{o["campaign"]}:{o["code"]}:{buyer}"></div></article>')
            if not separate:table.append(f'<tr><td>{tap}</td><td>{discount}</td><td>{condition}{badge}</td></tr>')
        if group:
            if loc=='en' and scope=='en-US':
                usa = ('<h2 id="usa-exclusive" class="usTitle">USA exclusive codes</h2>'
                       '<p>For US shipping addresses only. These offers are separate from the Global calculator. '
                       '<a href="en-US/">Compare US offers</a></p>'
                       '<section id="usCards" aria-labelledby="usa-exclusive">'+''.join(group)+'</section>')
                template=template.replace('<nav class="jump">','<nav class="jump"><a href="#usa-exclusive">USA exclusive codes</a>')
                template=template.replace('</table></section>', '</table></section>'+usa,1)
                continue
            if loc=='en-US':cards.append('<h2 class="usTitle">USA exclusive codes</h2>' if scope==loc else '<h2>Global promo codes</h2>')
            attrs=' id="usCards"' if scope=='en-US' else ''
            cards.append(f'<section{attrs}>'+''.join(group)+'</section>')
    announcement=esc(page['announcement'])
    values=dict(shop=esc(shop),title=esc(page['title']),note=esc(page['note']),dates='<br>'.join(dates) or esc(text['empty']),
        cards=''.join(cards),rows=''.join(table) or '<tr><td colspan="3">'+esc(text['empty'])+'</td></tr>',
        steps=''.join('<li>'+esc(item)+'</li>' for item in text['instructions']),
        announcement=f'<p class="example">{announcement}</p>' if announcement else '')
    values['order-help']=''.join(map(question_html,text['order-help']))
    values['faq']=global_coupon_faq(records) if loc=='en' else ''.join(map(question_html,text['faq']))
    campaign_questions=[]
    for special in page.get('conditional',[]):
        if all(any(all(o[k]==v for k,v in req.items()) for o in active) for req in special['requires']):
            if 'question' in special:
                campaign_questions.append(question_html(special))
            else:template=template.replace('</ol>','</ol><p class="example">'+esc(special['example'])+'</p>')
    if loc=='en' and campaign_questions:
        values['faq']+='<h3>Current offer examples</h3>'
    values['faq']+=''.join(campaign_questions)
    if lang=='en' and loc!='en':
        values['faq']+='<a class="faq-guide" href="../#faq">Explore all AliExpress coupon questions →</a>'
    template=template.replace('id="status"',f'id="status" data-label="{esc(page["offers"])}"')
    template=discovery.enhance(template,loc,local_items(loc),base,labels)
    return re.sub('@@([a-z-]+)@@',lambda m:values[m[1]],template)

def head(loc,p,body):
    url=base+paths[loc]
    title,desc=esc(p['title']),esc(p['description'])
    links=''.join(f'<link rel="alternate" hreflang="{l}" href="{esc(base+path)}">' for l,path in {**paths,'x-default':'/'}.items())
    data={'@context':'https://schema.org','@type':'WebPage','name':p['title'],'description':p['description'],'url':url,'inLanguage':loc,'image':base+'/promo.webp','isPartOf':{'@type':'WebSite','name':pages['en']['title'],'url':base+'/'}}
    discovery.structured(data,body,local_items(loc),loc,base)
    schema=json.dumps(data,ensure_ascii=False).replace('<',r'\u003c')
    return f"""<!doctype html><html lang="{loc}" dir="{'rtl' if loc.startswith('ar') else 'ltr'}">{discovery.HEAD_START}
{discovery.verification()}<link rel="alternate" type="application/json" href="{esc(base)}/coupons.json"><title>{title}</title><meta name="description" content="{desc}"><link rel="canonical" href="{esc(url)}">{links}
<meta name="robots" content="max-image-preview:large"><meta property="og:type" content="website">
<meta property="og:title" content="{title}"><meta property="og:description" content="{desc}">
<meta property="og:url" content="{esc(url)}"><meta property="og:image" content="{esc(base)}/promo.webp">
<meta name="twitter:card" content="summary_large_image"><script type="application/ld+json">{schema}</script>"""

out.mkdir(exist_ok=True)
for f in ('app.js','calculator.js','style.css','promo.webp'):shutil.copy(f,out)
shutil.copytree('flags',out/'flags',dirs_exist_ok=True)
for loc,p in pages.items():
    folder=out/paths[loc].strip('/')
    folder.mkdir(exist_ok=True)
    prefix='' if loc=='en' else '../'
    body=render(loc,p)
    body=body.replace('</main>', '<div class="coupon-tools" dir="ltr"><a href="https://aliexpresscodes.github.io/aliexpress-promo-code/api/v1/coupons.json">API · JSON</a><a href="https://github.com/AliExpressCodes/aliexpress-promo-code/tree/main/service">MCP · Documentation</a></div></main>',1)
    content=head(loc,p,body)+f'<link rel="stylesheet" href="{prefix}style.css"><link rel="stylesheet" href="https://aliexpresscodes.github.io/aliexpress-promo-code/coupon-reports.css"></head><body>'+body+f'<script src="{prefix}app.js"></script><script defer src="https://aliexpresscodes.github.io/aliexpress-promo-code/coupon-reports.js" data-site="guide" data-repository="AliExpressCodes/aliexpress-promo-code" data-service=""></script></body></html>'
    (folder/'index.html').write_text(content)
(out/'en').mkdir(exist_ok=True)
(out/'en/index.html').write_text('<!doctype html><meta http-equiv="refresh" content="0;url=../"><a href="../">Global</a>')
discovery.publish(out,base,records,campaigns,now,paths,pages)
print('Built',len(pages),'pages with',len(offers),'active offers at',now.isoformat())
