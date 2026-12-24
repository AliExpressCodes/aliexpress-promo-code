import tempfile,subprocess,sys,os,shutil,re,json
from pathlib import Path
from html import unescape
with tempfile.TemporaryDirectory() as d:
    root=Path(d)/'test'
    shutil.copytree(Path(__file__).parent,root,ignore=shutil.ignore_patterns('_site','preview.html','.git'))
    def build(time,fail=False):
        result=subprocess.run([sys.executable,'build.py'],cwd=root,env=dict(os.environ,TEST_TIME=time,SITE_URL='https://example.org/shop'),capture_output=True,text=True)
        if fail:
            assert result.returncode
            return
        assert not result.returncode,result.stderr
        for path in (root/'_site').rglob('index.html'):
            html=path.read_text()
            if path==root/'_site/en/index.html':
                assert 'googletagmanager.com' not in html
                continue
            head=html.split('<head>',1)[1].split('</head>',1)[0]
            assert html.count('googletagmanager.com/gtm.js')==1, path
            assert 'https://www.googletagmanager.com/gtm.js?id=GTM-TS2Z9L26' in head, path
            assert head.count("gtag('js', new Date())")==1, path
        return {p.parent.name:p.read_text() for p in (root/'_site').rglob('index.html') if 'hreflang=' in p.read_text()}
    current='2026-12-20T12:00:00+00:00'
    for instant,total,us in [('2026-12-03T07:59:59+00:00',0,0),('2026-12-03T08:00:00+00:00',0,7),(current,11,18),('2027-01-01T07:59:59+00:00',11,18),('2027-01-01T08:00:00+00:00',11,11),('2027-01-02T00:00:00+00:00',0,0)]:
        pages=build(instant)
        assert len(pages)==14
        home=pages['_site']
        faq=home.split('id="faq">',1)[1].split('</section>',1)[0]
        groups=json.loads((root/'content/coupon-faq.json').read_text())
        for group in groups:
            assert faq.count('id="faq-'+group['id']+'"')==1
            assert (root/'_site'/group['guide']/'index.html').is_file()
            for item in group['items']:
                assert unescape(faq).count('<summary>'+item['question']+'</summary>')==1
        pairs=[(unescape(q),unescape(a)) for q,a in re.findall(r'<details><summary>(.*?)</summary><p>(.*?)</p></details>',home)]
        schema=json.loads(re.search('ld[+]json">(.*?)</script>',home)[1])['hasPart']
        assert pairs==[(q['name'],q['acceptedAnswer']['text']) for q in schema['mainEntity']]
        assert len({q for q,a in pairs})==len(pairs)
        assert ('IFP0ZHTK would save $9' in faq)==bool(total)
        assert ('IFPEWTV9 would save $14' in faq)==(us>total)
        assert all('href="../#faq"' in pages[loc] for loc in ('en-US','en-GB','en-CA'))
        calc=(root/'_site/coupon-calculator/index.html').read_text()
        assert '<link rel="canonical" href="https://example.org/shop/coupon-calculator/">' in calc
        assert 'Which amount should I enter?' in calc and '../calculator.js' in calc
        assert ('IFP0ZHTK</code> saves $9 and brings the subtotal to <b>$91</b>' in calc)==bool(total)
        assert ('IFPEWTV9</code> saves $14 and brings the subtotal to <b>$86</b>' in calc)==(us>total)
        if total:
            assert 'IFPYJ3GC</code> saves $6 and brings the subtotal to <b>$24</b>' in calc
            assert 'IFPYJ3GC</code> saves $2 and brings the subtotal to <b>$28</b>' in calc
        if not us:
            assert 'No listed codes match' in calc and 'IFP' not in calc
        for loc,s in pages.items():
            n=us if loc=='en-US' else total
            if loc=='_site':
                assert s.count('<article data-exclusive ')==us-total
                assert ('id="usa-exclusive"' in s)==(us>total)
                assert s.split('<tbody>')[1].split('</tbody>')[0].count('class="tapcode"')==total
                assert s.count('class="tapcode"')==total+us
                continue
            assert s.count('<article ')==n and s.count('class="tapcode"')==2*n and '@@' not in s
            if not n: assert 'IFP' not in s
            assert s.count('hreflang=')==15
            json.loads(re.search('ld[+]json">(.*?)</script>',s)[1])
    p=root/'coupons.csv'
    p.write_text(p.read_text().replace('IFPZRTE7','DEMOX'))
    f=root/'content/pages.json'
    data=json.loads(f.read_text())
    data['en']['announcement']='Test <tag>'
    f.write_text(json.dumps(data))
    pages=build(current)
    assert all('DEMOX' in s and 'IFPZRTE7' not in s for s in pages.values())
    assert 'Test &lt;tag&gt;' in pages['_site']
    p.write_text(p.read_text().replace('DEMOX','bad code'))
    build(current,True)
    print('OK')
