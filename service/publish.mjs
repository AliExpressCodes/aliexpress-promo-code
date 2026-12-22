import {readFileSync,writeFileSync,mkdirSync,copyFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {normalize,roots,tools} from './worker/index.js'
import {site,repository,publicService} from './config.mjs'
import {aggregate} from './reports.mjs'
const root=site==='guide'?'_site':'public'
const base=roots[site]
const feed=JSON.parse(readFileSync(root+'/coupons.json'))
const now=new Date()
const offers=normalize(feed,site,now)
const dir=root+'/api/v1'
mkdirSync(dir+'/codes',{recursive:true})
const write=(path,data)=>writeFileSync(dir+'/'+path,JSON.stringify(data,null,2)+'\n')
const evidence=JSON.parse(readFileSync('service/checkout-checks.json','utf8'))
for(const o of offers){
 o.report_id=createHash('sha256').update(o.id).digest('hex').slice(0,24)
 const check=evidence[o.report_id]
 if(!check)continue
 const t=new Date(check.checked_at)
 const d=new Intl.DateTimeFormat('sv-SE',{timeZone:o.time_zone,day:'2-digit',month:'2-digit',year:'numeric'}).format(t)
 if(!Number.isFinite(+t)||t>now||d<o.start||d>o.end||!['accepted','rejected'].includes(check.result)||!/^https:\/\//.test(check.evidence_url))throw Error('Invalid checkout evidence: '+o.code)
 o.publisher_check={result:check.result,checked_at:t.toISOString(),evidence_url:check.evidence_url}
 if(check.result==='accepted')o.checkout_verified_at=t.toISOString()
}
// Fetch only reviewed IDs for current offers. Incoming issue volume cannot expand the build's API workload.
const approved=JSON.parse(readFileSync('service/approved-reports.json','utf8'))
const active=new Set(offers.map(o=>o.report_id))
const numbers=[]
for(const [id,title] of Object.entries(approved)){
 const match=typeof title==='string'&&/^\[coupon\] (worked|failed) ([a-f0-9]{24})$/.exec(title)
 if(!/^[1-9]\d*$/.test(id)||!match)throw Error('Invalid review record')
 if(active.has(match[2]))numbers.push(id)
}
async function issueReports(){
 const issues=[]
 for(const id of numbers){
   const res=await fetch('https://api.github.com/repos/'+repository+'/issues/'+id,{
     headers:{Accept:'application/vnd.github+json',Authorization:'Bearer '+process.env.GH_TOKEN},redirect:'error',signal:AbortSignal.timeout(10000)})
   if(res.status===404||res.status===410)continue
   if(!res.ok)throw Error('GitHub HTTP '+res.status)
   const issue=await res.json()
   if(String(issue.number)===id)issues.push(issue)
 }
 return issues
}
let reports=null
if(!numbers.length)reports=aggregate(offers,[],approved)
else if(process.env.GITHUB_ACTIONS==='true' && process.env.GH_TOKEN){
 try{reports=aggregate(offers,await issueReports(),approved)}
 catch(e){console.warn('::warning::Reports unavailable. '+e.message)}
}
for(const o of offers)o.community=reports?.get(o.report_id)??null
const data={version:1,site,source:base,currency:'USD',count:offers.length,offers,
 notice:'Publisher terms. Dates include the end day. Visitor reports do not verify checkout. Null means no data.'}
write('coupons.json',data)
for(const code of new Set(offers.map(o=>o.code)))write('codes/'+code+'.json',{code,offers:offers.filter(o=>o.code===code)})
write('mcp.json',{transport:'stdio',repository:'https://github.com/'+repository,command:'node',args:['service/server.mjs'],tools,...(publicService?{http:publicService+'/api/mcp'}:{})})
copyFileSync('service/widget.js',root+'/coupon-reports.js')
copyFileSync('service/widget.css',root+'/coupon-reports.css')
const extra='\n## Developer resources\n\n- [Versioned coupon data]('+base+'api/v1/coupons.json)\n- [MCP tool definitions]('+base+'api/v1/mcp.json)\n- [Documentation](https://github.com/'+repository+'/tree/main/service)\n'
const directory=root+'/llms.txt'
const old=readFileSync(directory,'utf8').split('\n## Developer resources\n')[0].trimEnd()
writeFileSync(directory,old+'\n'+extra)
console.log('Published',offers.length,'offer rules and',tools.length,'MCP tools')
