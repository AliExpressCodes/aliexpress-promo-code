"""Compare the last deployment with this build. Notify only after Pages publishes."""
import json, os, re, sys, time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen,Request
from urllib.error import HTTPError, URLError
base=os.environ['SITE_URL'].rstrip('/')
host=urlsplit(base).hostname
key=Path('indexnow-key.txt').read_text().strip()
queue=Path('changed.json')
def read(path):
    with urlopen(base+'/'+path,timeout=15) as response:return response.read()
if sys.argv[1]=='compare':
    try:old=json.loads(read('versions.json'))
    except HTTPError as err:
        if err.code!=404:raise
        old={}
    current=json.loads(Path('_site/versions.json').read_text())
    changes=[base+k for k,v in current.items() if old.get(k)!=v]
    queue.write_text(json.dumps(changes))
    print(len(changes),'changed pages')
elif sys.argv[1]=='send':
    urls=json.loads(queue.read_text())
    if not urls:sys.exit(0)
    if not all(u.startswith(base+'/') for u in urls):raise ValueError('Out-of-scope URL')
    for i in range(5):
        try:
            if read(key+'.txt').decode().strip()==key:break
        except URLError:pass
        time.sleep(5)
    else:raise RuntimeError('IndexNow key not available on Pages')
    payload=dict(host=host,key=key,keyLocation=base+'/'+key+'.txt',urlList=urls)
    request=Request('https://api.indexnow.org/indexnow',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json; charset=utf-8'})
    with urlopen(request,timeout=25) as r:print('IndexNow HTTP',r.status,'URLs submitted',len(urls))
