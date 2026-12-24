"""Shared facts used by the HTML, JSON feeds and search markup."""
from pathlib import Path
from datetime import datetime, date, time, timezone
from zoneinfo import ZoneInfo
from decimal import Decimal
from html import escape as e, unescape
import json, os, re, subprocess, hashlib

trust={line.split('|')[0]:line.split('|')[1:] for line in Path('content/trust.txt').read_text().splitlines()}
titles={'new-user':'New customer codes','existing-user':'Returning customer codes','usa-coupons':'US savings guide','coupon-not-working':'Code troubleshooting','sale-calendar':'Sale calendar','coupon-calculator':'Coupon calculator','about':'About us','contact':'Contact','review-policy':'Review policy'}
def updated():
    stamp=subprocess.run(['git','log','-1','--format=%ct','--','content','templates','coupons.csv','campaigns.csv','build.py','discovery.py'],capture_output=True,text=True).stdout.strip()
    if stamp:return datetime.fromtimestamp(int(stamp),timezone.utc).date().isoformat()
    return datetime.fromtimestamp(max(p.stat().st_mtime for p in [Path('coupons.csv'),Path('campaigns.csv'),*Path('content').glob('*')]),timezone.utc).date().isoformat()
modified=updated()

HEAD_START = """<head>
<meta charset="utf-8">
<script async src="https://www.googletagmanager.com/gtm.js?id=GTM-TS2Z9L26"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
</script>
<meta name="viewport" content="width=device-width,initial-scale=1">
"""

def verification():
    tags=''
    settings=json.loads(Path('content/verification.json').read_text())
    for name,var in [('google-site-verification','GOOGLE_VERIFICATION'),('msvalidate.01','BING_VERIFICATION')]:
        token=os.getenv(var) or settings[name]
        if token:
            if not re.fullmatch('[a-zA-Z0-9_=-]{6,200}',token):raise ValueError(name)
            tags+=f'<meta name="{name}" content="{token}">'
    return tags

def record(o,c,base):
    scope=c['scope']
    return dict(code=o['code'],campaign=o['campaign'],scope=scope,customer=o['customer'],
        discount=float(o['discount_usd']),minimum_order=float(o['minimum_usd']),minimum_inclusive=o['rule']=='gte',
        currency='USD',valid_from=c['start'],valid_until=c['end'],timezone=c['timezone'],
        status='within_date_window',checkout_verified_at=None,source='Publisher submission',
        url=base+('/' if scope in ('global','en') else '/'+scope+'/')+'#coupons')

def amount(x):
    return '$'+format(Decimal(str(x)).normalize(),'f')

def qualify(r,v):
    return v>=r['minimum_order'] if r['minimum_inclusive'] else v>r['minimum_order']

def guides(base):
    return '<nav class="resources" lang="en" dir="ltr">'+''.join(f'<a href="{base}/{k}/">{v}</a>' for k,v in titles.items())+f'<a href="{base}/coupons.json">JSON</a><a href="{base}/llms.txt">llms.txt</a></nav>'

def enhance(body,loc,items,base,labels):
    lang=loc[:2]
    note,stamp,order,save,after,question,links=trust[lang]
    info=f'<p class="trust">{note} · {stamp} <time datetime="{modified}">{modified}</time></p>'
    body=body.replace('@@announcement@@',info+'@@announcement@@')
    blocks=[]
    for scope in (loc,'global'):
        pool=[r for r in items if r['scope']==scope]
        for value in [30,100,150,300,420,700]:
            valid=[r for r in pool if qualify(r,value)]
            if not valid:continue
            best=max(valid,key=lambda r:r['discount'])
            if any(best['code']==code for code,_ in blocks):continue
            tag=labels['customers'][best['customer']] if best['customer']!='any' else ''
            scope_label='USA' if scope=='en-US' else 'Global' if scope=='global' else scope
            line=f'<li><b>{scope_label} · {order} {amount(value)}</b> {e(tag)}<br><code dir="ltr">{best["code"]}</code> · {save} {amount(best["discount"])} · {after} {amount(Decimal(value)-Decimal(str(best["discount"])))}</li>'
            blocks.append((best['code'],line))
            if len(blocks)>=3:break
        if len(blocks)>=3:break
    if blocks:
        demo=f'<section class="guide"><h2>{question}</h2><ul class="examples">'+''.join(x[1] for x in blocks)+'</ul></section>'
        body=body.replace('<section class="guide" id="how-to">',demo+'<section class="guide" id="how-to">')
    return body+f'<footer><b>{links}</b>{guides(base)}</footer>'

def crumbs(base,url,title):
    return {'@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':i,'name':n,'item':u} for i,(n,u) in enumerate([('Global',base+'/'),(title,url)],1)]}

def structured(page,body,items,loc,base):
    page['dateModified']=modified
    if loc!='en':page['breadcrumb']=crumbs(base,page['url'],page['name'])
    def offer(r):
        def boundary(k,end):
            dt=datetime.combine(date.fromisoformat(r[k]),time(23,59,59) if end else time.min,ZoneInfo(r['timezone']))
            return dt.isoformat()
        op='≥' if r['minimum_inclusive'] else '>'
        return {'@type':'Offer','name':r['code'],'url':page['url']+'#coupons',
            'description':f'{amount(r["discount"])} off eligible orders {op} {amount(r["minimum_order"])} USD. Scope: {r["scope"]}. Customer: {r["customer"]}. Subject to checkout eligibility.',
            'validFrom':boundary('valid_from',False),'validThrough':boundary('valid_until',True),
            'eligibleTransactionVolume':{'@type':'PriceSpecification','minPrice':float(Decimal(str(r['minimum_order']))+(0 if r['minimum_inclusive'] else Decimal('0.01'))),'priceCurrency':'USD'},
            **({'eligibleRegion':'US'} if r['scope']=='en-US' else {})}
    if items:
        page['mainEntity']={'@type':'ItemList','numberOfItems':len(items),'itemListElement':[{'@type':'ListItem','position':i,'item':offer(r)} for i,r in enumerate(items,1)]}
    qs=re.findall(r'<details><summary>(.*?)</summary><p>(.*?)</p></details>',body)
    if qs:
        page['hasPart']={'@type':'FAQPage','@id':page['url']+'#faq','inLanguage':loc,'mainEntity':[{'@type':'Question','name':unescape(q),'acceptedAnswer':{'@type':'Answer','text':unescape(a)}} for q,a in qs]}
    return page

def table(items):
    if not items:return '<p>No matching offers in the current date window.</p>'
    rows=''
    for r in items:
        op='≥' if r['minimum_inclusive'] else '&gt;'
        tag='Global' if r['scope']=='global' else r['scope']
        rows+=f'<li><code dir="ltr">{r["code"]}</code> · {amount(r["discount"])} off · {op} {amount(r["minimum_order"])} USD · {tag} · {r["valid_from"]} – {r["valid_until"]} ({r["timezone"]})</li>'
    return '<ul>'+rows+'</ul>'

def best_offer(items,scope,buyer,subtotal):
    matches=(r for r in items if r['scope']==scope and r['customer'] in ('any',buyer)
             and qualify(r,subtotal))
    return max(matches,key=lambda r:r['discount'],default=None)

def calculator_examples(items):
    """Render the same single-code comparison as calculator.js for sample carts."""
    rows=[]
    for scope,buyer,subtotal in [('global','new',30),('global','returning',30),
                                 ('global','returning',100),('en-US','returning',100)]:
        best=best_offer(items,scope,buyer,subtotal)
        if best is None:
            continue
        market='Global' if scope=='global' else 'USA exclusive'
        after=Decimal(subtotal)-Decimal(str(best['discount']))
        rows.append(f'<li><span><b>{market} · {buyer} customer · {amount(subtotal)}</b><br>'
                    f'<code>{e(best["code"])}</code> saves {amount(best["discount"])} '
                    f'and brings the subtotal to <b>{amount(after)}</b>.</span></li>')
    if not rows:
        return '<p>No listed codes match these example baskets. Check the current minimums for your own order.</p>'
    return '<ul>'+''.join(rows)+'</ul>'

def write_guides(out,base,items,campaigns,now):
    docs={}
    for slug,kind,lead in [('new-user','new','Check that your account qualifies for a first-order promotion. Compare any automatic welcome discount with the code before paying.'),('existing-user','returning','Sign in with the account you have used before. Check the eligible subtotal after any seller discounts. A first-order offer may disappear after sign-in.')]:
        docs[slug]=lead+'<h2>Offers for this account type</h2>'+table([r for r in items if r['customer']==kind])+'<h2>Other offers to check</h2><p>These offers have no stated account type. Eligibility is decided at checkout.</p>'+table([r for r in items if r['customer']=='any'])
    us=[r for r in items if r['scope']=='en-US']
    examples=[]
    for value in [15,40,70,100,200,300,420]:
        valid=[r for r in us if qualify(r,value)]
        if valid:
            r=max(valid,key=lambda r:r['discount'])
            examples.append(f'<li>At {amount(value)}, try <code>{r["code"]}</code> for {amount(r["discount"])} off. Estimated subtotal {amount(Decimal(value)-Decimal(str(r["discount"])))}.</li>')
    docs['usa-coupons']='For a US shipping address, compare the US-only tiers first. Selecting USD does not make a global code valid in the US. <a href="../en-US/">Open the US codes and dates</a><h2>US order examples</h2>'+('<ul>'+''.join(examples)+'</ul>' if examples else '<p>No current US-only offers.</p>')+'<p>These estimates exclude shipping and taxes. Compare the final order total, especially if adding an item to reach a discount tier.</p>'
    docs['coupon-not-working']='''
<p>Start with the exact message shown at checkout. If your AliExpress promo code fails, note the delivery country, the items selected for checkout and the total before the code. Change one thing at a time so you can tell which condition affected the discount.</p>

<h2>Code invalid or unrecognized</h2>
<p>Copy the code again and paste it into the promo code field. Remove any spaces or brackets around it. If you typed it by hand, check for lookalike characters such as the letter O and the number 0.</p>
<p>Check what kind of discount you have. If you collected a seller coupon, open its terms and check whether the order summary already shows a discount for that store. A seller coupon may apply automatically without a code.</p>

<h2>Minimum order amount not met</h2>
<p>Check the subtotal of eligible items after store discounts. Leave out shipping, tax and any products excluded from the promotion. The minimums in this guide are in US dollars. If you shop in another currency, compare the USD equivalent before rounding.</p>
<p class="example">Suppose you select $65 in items. One $4 item is excluded and a store coupon saves $2 on the rest. Your eligible subtotal is <b>$59</b>. That meets a minimum of <b>$59 or more</b>. An offer for <b>over $59</b> requires at least $59.01, even if shipping brings the total above $60.</p>
<a href="../coupon-calculator/">Check your subtotal and compare codes</a>

<h2>Offer unavailable for this account or country</h2>
<p>Sign in and confirm the shipping address before choosing a code. If you have ordered before, check the returning customer terms. The same code can give a different discount on a first order.</p>
<p>US-exclusive offers require a US delivery address. Changing the display currency to USD leaves your destination unchanged. For a Global offer, check the destination restrictions in the campaign terms. A translated listing alone cannot confirm eligibility.</p>
<a href="../new-user/">First-order offers</a>
<a href="../existing-user/">Returning customer offers</a>

<h2>Campaign expired, not started or fully redeemed</h2>
<p>Compare the start and end dates with the time zone shown beside the code. For example, a promotion that starts at midnight Pacific Time may still be hours away when the date changes in Europe.</p>
<p>If checkout says all redemptions have been claimed, the available supply may have run out before the end date. Try another offer that fits your current basket before adding items to reach a higher minimum.</p>

<h2>Code accepted but the total barely changed</h2>
<p>Expand the order summary and compare the discount lines before and after applying the code. If a $7 promo replaces a $5 automatic discount, you save only $2 more. Remove the code and compare both final totals with the same shipping option before paying.</p>

<h2>Still stuck?</h2>
<p>If the listing appears incorrect, report the code, delivery country and exact error message. Reports are public, so leave out account details, addresses and order numbers. If you have already paid, open the order in your AliExpress account and contact support there before placing another order.</p>
<a href="../contact/">Report a coupon listing error</a>'''
    cal=[]
    for k,c in campaigns.items():
        if c['enabled']!='1':continue
        day=now.astimezone(ZoneInfo(c['timezone'])).date().isoformat()
        status='Upcoming' if day<c['start'] else 'Ended' if day>c['end'] else 'In date window'
        cal.append(f'<li><b>{e(k)} · {status}</b> · {c["scope"]}<br>{c["start"]} through {c["end"]} · {c["timezone"]}</li>')
    calendar_image='december-2026.webp'
    (out/calendar_image).write_bytes(Path(calendar_image).read_bytes())
    docs['sale-calendar']='''AliExpress December 2026 promotion dates in Pacific Time. Offers vary by destination.
<h2>December 2026</h2>
<figure class="sale-poster">
<a href="../december-2026.webp" target="_blank" rel="noopener" aria-label="Open the full-size December 2026 calendar in a new tab"><img src="../december-2026.webp" width="1200" height="2413" fetchpriority="high" alt="AliExpress December 2026 calendar, promotion timeline and regional offers"></a>
<figcaption>Tap the calendar to enlarge it. Payday dates vary by region.</figcaption>
</figure>
<h2>December promotions (PT)</h2>
<ul><li>Nov 30 – Dec 3 · Cyber Monday</li><li>Dec 7–13 · Gift Season / Christmas Sale</li><li>Dec 15–18 · Snowfall Offers / Sunshine Savings / Los Reyes Magos</li><li>Dec 20–23 · Brand Day</li><li>Payday · Dec 25–28 in the UK and Dec 26–29 in Saudi Arabia, the UAE, Kuwait, Oman, Qatar and Bahrain.</li></ul>
<h2>Coupon validity dates</h2>'''+'Campaigns supplied to this guide, not a complete store calendar. Both dates are inclusive in the time zone shown. Scheduled refreshes may be delayed.<ul>'+''.join(cal)+'</ul>'
    calculator_intro='Find the largest single AliExpress coupon discount for your eligible subtotal in USD. Compare Global and US offers for new and returning customers.'
    docs['coupon-calculator']=f'''
<p>{calculator_intro}</p>
<noscript><p>Enable JavaScript to calculate a custom amount, or use the examples below to compare discounts by hand.</p></noscript>
<label>Offer pool<select id="market"><option value="global">Global</option><option value="en-US">USA exclusive</option></select></label>
<label>Account<select id="buyer"><option value="returning">Returning</option><option value="new">New</option></select></label>
<label>Eligible subtotal (USD)<input type="number" min="0" step="0.01" value="100" id="sum"></label>
<output id="result" aria-live="polite"></output>
<p>The estimate covers merchandise only. Shipping and tax can change the final amount you pay.</p>

<h2>Which amount should I enter?</h2>
<p>Start with the items that qualify for the promotion. Subtract any store discounts already applied to those items. Leave out delivery fees, taxes and products excluded from the offer. If the checkout shows a different currency, check the eligible amount in US dollars before entering it here.</p>
<p class="example">Suppose your cart contains $68 in products. One $8 item is excluded and the seller takes $2 off the remaining items. Enter <b>$58</b>, even if a $5 delivery fee brings your order total above $60.</p>

<h2>Compare sample baskets</h2>
<p>We check a $30 Global basket for both new and returning customers, then compare a returning customer’s $100 basket across the Global and US lists. Only examples with a matching code appear below.</p>
{calculator_examples(items)}
<p>Choose <b>New</b> if your account qualifies for a first order. Otherwise choose <b>Returning</b>. The calculator considers offers for that account type and offers with no stated account restriction. It selects one code at a time, so the discounts in different rows do not add together.</p>
<p>USA exclusive offers require a US shipping address. Global offers can also have country restrictions. Check the campaign dates and delivery address before applying a code.</p>
<a href="../en-US/">Check US offers and dates</a>

<h2>Why can one cent change the result?</h2>
<p>Look closely at the minimum. For an offer marked <em>over $50</em>, the first qualifying subtotal is $50.01. An offer marked <em>$50 or more</em> includes $50 exactly. Rounding an amount up can make the calculator suggest a code that checkout will decline.</p>

<h2>Is it worth adding an item?</h2>
<p>Compare the estimated subtotals before and after adding the item. Suppose your $48 basket already gets $3 off, leaving $45. Adding a $4 item unlocks a $6 discount, bringing the new subtotal to $46. You spend $1 more for the extra item. Check whether shipping changes before deciding.</p>

<h2>What if the code doesn’t work?</h2>
<p>“No matching offer” means none of the listed codes fit the selected pool, account and amount. If a suggested code fails at checkout, check for excluded items, a change in seller discounts or a campaign that has run out of redemptions. Confirm the discount in the order summary before paying.</p>
<a href="../coupon-not-working/">Check common coupon errors</a>
<script src="../calculator.js" defer></script>'''
    about_intro='AliExpressCodes is an independent guide to AliExpress promo codes. We help shoppers compare discounts by delivery country, order value and account type.'
    docs['about']=f'''
<p>{about_intro}</p>
<p>We publish coupon information. AliExpress runs the checkout and decides whether a discount applies to your order. We have no access to your account, purchases or payment details.</p>

<h2>Where our listings come from</h2>
<p>Our publisher supplies the codes and campaign terms. For each offer, we record the discount in US dollars, the minimum order amount, the dates and any customer restrictions supplied. One code can have two entries if first-time and returning customers get different discounts.</p>
<p>Each time we rebuild the guide, we check for duplicate entries, invalid amounts and conflicting start and end dates. We use the campaign’s time zone to decide which offers to display. Once the promotion ends, the next build removes it from the active list and the calculator.</p>
<a href="../review-policy/">Read our coupon review policy</a>

<h2>What the country pages tell you</h2>
<p>Most country pages explain the Global offers in the local language. For example, an offer on the Italian page may also appear on the French page. Its presence on both pages doesn’t confirm that it works for every address in either country. The US guide also lists US-only offers separately when available.</p>
<p>Choose your delivery country on AliExpress before comparing codes. If you shop in another currency, check the eligible subtotal in US dollars. Changing the display currency alone won’t change which country offers you can use.</p>

<h2>How we interpret order minimums</h2>
<p>Suppose an offer requires an order <em>over $50</em>. A qualifying subtotal of exactly $50 falls short, while $50.01 meets the minimum. An offer for <em>$50 or more</em> includes exactly $50. This distinction matters when a store discount brings your basket down to the threshold.</p>
<a href="../coupon-calculator/">Compare discounts for your subtotal</a>

<h2>What a checkout report means</h2>
<p>The update date shows when we edited the guide. A code can still be within its advertised dates even if shoppers have used up the available redemptions. A successful report describes one shopper’s experience. Check that the discount appears in your own order summary before paying.</p>
<p>If you spot an incorrect minimum or a missing restriction, send the code, delivery country and the exact error message. Reports on GitHub are public. Leave out order numbers, names, addresses and payment details. For help with a delivery, return or refund, open the order in your AliExpress account.</p>
<a href="../contact/">Report a listing error</a>
<a href="../coupon-not-working/">Troubleshoot a declined code</a>
'''
    docs['contact']='To report a code that no longer works, include the code, destination country and exact error message. Reports are public. Never post order numbers, addresses, account details or payment information.<p><a href="https://github.com/AliExpressCodes/aliexpress-promo-code/issues/new">Report a problem on GitHub</a></p><p>For delivery, returns or refunds, open the order in your AliExpress account. We cannot handle individual orders.</p>'
    docs['review-policy']='The publisher supplies campaign terms. The build checks dates, duplicate entries, discount amounts and minimums. A date check is not a checkout test.<h2>What the data means</h2><p>Global is a list label, not worldwide eligibility. “Any” means no specific buyer type was supplied. A null verification date means no checkout check is recorded. The update date refers to an editorial change, not a successful purchase.</p><h2>Corrections</h2><p>Use the contact page to report restrictions. An editor can correct the threshold or disable an offer. Scheduled builds remove expired codes from listings, the calculator and the feed.</p>'
    descriptions={
        'about':about_intro,
        'coupon-calculator':calculator_intro,
        'coupon-not-working':'AliExpress promo code not working? Match your checkout error to a fix for order minimums, country restrictions, expired codes or missing discounts.',
    }
    for key,body in docs.items():
        path=out/key
        path.mkdir(exist_ok=True)
        title='About AliExpressCodes and our coupon guides' if key=='about' else 'AliExpress · '+titles[key]
        url=base+'/'+key+'/'
        desc=e(descriptions.get(key,body.split('<',1)[0][:160]))
        schema=json.dumps({'@context':'https://schema.org','@type':{'about':'AboutPage','contact':'ContactPage'}.get(key,'WebPage'),'url':url,'name':title,'breadcrumb':crumbs(base,url,title)})
        (path/'index.html').write_text(f'''<!doctype html><html lang="en">{HEAD_START}<title>{title}</title><meta name="description" content="{desc}"><link rel="canonical" href="{url}"><link rel="stylesheet" href="../style.css">{verification()}<script type="application/ld+json">{schema}</script></head><body><a href="../">← Global promo codes</a><main class="reference"><section class="guide"><h1>{title}</h1><small>Updated {modified} · Publisher supplied · Not checkout tested</small>{body}</section></main>{guides(base)}</body></html>'''.replace('</ul></p>','</ul>').replace('</script></p>','</script>'))

def publish(out,base,items,campaigns,now,paths,pages):
    write_guides(out,base,items,campaigns,now)
    feed={'store':'AliExpress','updated':modified,'terms':'Dates inclusive. Availability depends on the shipping destination, eligible products, account and remaining quota. Global is not a guarantee of worldwide eligibility. Any means no customer restriction supplied.','offers':items}
    (out/'coupons.json').write_text(json.dumps(feed,ensure_ascii=False,indent=2))
    links={**{paths[k]:v['title'] for k,v in pages.items()},**{'/'+k+'/':v for k,v in titles.items()}}
    (out/'llms.txt').write_text('# AliExpress promo codes\n\n> Independent guide. USD thresholds. Check eligibility at checkout.\n\n## Data\n\n- [Coupon data]('+base+'/coupons.json)\n\n## Pages\n\n'+''.join(f'- [{v}]({base}{k})\n' for k,v in links.items()))
    (out/'sitemap.xml').write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+e(base+k)+'</loc></url>' for k in links)+'</urlset>')
    key=Path('indexnow-key.txt').read_text().strip()
    if not re.fullmatch('[a-f0-9]{32}',key):raise ValueError('IndexNow key format')
    (out/(key+'.txt')).write_text(key)
    hashes={k:hashlib.sha256((out/k.strip('/')/'index.html').read_bytes()).hexdigest() for k in links}
    (out/'versions.json').write_text(json.dumps(hashes))
