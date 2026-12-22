import test from 'node:test'
import assert from 'node:assert/strict'
import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import worker,{quota,rpc,lookup,normalize,roots} from './worker/index.js'

const csvOffer={code:'TESTCODE',customer:'new',campaign:'test',scope:'global',discount:6,minimum_order:29,minimum_inclusive:true,
 valid_from:'2020-01-01',valid_until:'2099-01-01',timezone:'UTC',currency:'USD',url:roots.guide+'#coupons'}
const rows=[csvOffer,{...csvOffer,customer:'returning',discount:2,minimum_inclusive:false},
 {...csvOffer,code:'USCODE',scope:'en-US',discount:14,customer:'any',minimum_order:100,timezone:'America/Los_Angeles'}]
const env={loadFeed:async()=>Response.json({offers:rows})}
const db=new DatabaseSync(':memory:')
db.exec(readFileSync(new URL('./drizzle/0000_reports.sql',import.meta.url),'utf8'))
db.exec(readFileSync(new URL('./drizzle/0001_rate_windows.sql',import.meta.url),'utf8'))
env.DB={prepare:sql=>({bind:(...p)=>({all:()=>({results:db.prepare(sql).all(...p)}),run:()=>db.prepare(sql).run(...p)})})}
const request=(path,data,origin='https://aliexpresscodes.github.io')=>worker.fetch(new Request('https://example.org'+path,data?{method:'POST',headers:{origin,'Content-Type':'application/json'},body:JSON.stringify(data)}:{}),env)
test('thresholds, accounts and destinations',async()=>{
 for(const [country,amount,customer,discount] of [['FR',29,'new',6],['FR',29,'returning',0],['FR',29.01,'returning',2],['US',99.99,'new',0],['US',150,'returning',14]]){
   const result=await lookup({country,amount,customer},env,'best')
   assert.equal(result.offers[0]?.discount||0,discount)
 }
 assert.equal((await request('/api/best?country=US')).status,400)
 assert.equal((await request('/api/coupons?amount=-1')).status,400)
 assert.equal((await request('/api/coupons?site=other')).status,400)
 const o=await (await request('/api/best?country=US&amount=150&customer=returning')).json()
 assert.equal(o.offers[0].estimated_subtotal,136)
})
test('inclusive local expiry across UTC midnight',()=>{
 const feed={offers:[{...rows[2],valid_until:'2026-12-31'}]}
 assert.equal(normalize(feed,'guide',new Date('2027-01-01T07:59Z')).length,1)
 assert.equal(normalize(feed,'guide',new Date('2027-01-01T08:00Z')).length,0)
})
test('read-only service and input bounds',async()=>{
 for(const path of ['/api/reports','/api/coupons','/api/best','/api/admin','/']){
    assert.ok([404,405].includes((await request(path,{worked:true})).status))
 }
 assert.equal((await request('/mcp',{jsonrpc:'2.0',method:'tools/list',id:1},'https://example.net')).status,403)
 assert.equal((await request('/mcp',{x:'a'.repeat(16385)})).status,413)
 assert.equal((await request('/api/best?site=guide&site=tables')).status,400)
 assert.equal((await request('/api/coupons?site=constructor')).status,400)
 const invalid=await request('/api/mcp',{jsonrpc:'2.0',method:'tools/call',id:1,params:{name:'edit_coupon',arguments:{}}})
 assert.equal((await invalid.json()).error.code,-32602)
 assert.equal(db.prepare('SELECT count(*) n FROM reports').get().n,0)
})
test('MCP discovery, initialization, notifications, all five tools',async()=>{
 const call=async(method,params={})=>(await (await request('/mcp',{jsonrpc:'2.0',method,id:1,params})).json()).result
 assert.ok((await call('server/discover')).capabilities.tools)
 assert.equal((await call('initialize',{protocolVersion:'2025-06-18'})).protocolVersion,'2025-06-18')
 assert.equal((await request('/api/mcp',{jsonrpc:'2.0',method:'notifications/initialized'})).status,202)
 const {tools}=await call('tools/list')
 assert.equal(tools.length,5)
 const all={country:'FR',code:'TESTCODE',amount:30,customer:'new'}
 for(const t of tools){
   const data=await call('tools/call',{name:t.name,arguments:Object.fromEntries(t.inputSchema.required.map(k=>[k,all[k]]))})
   assert.ok(data.structuredContent.count>0)
 }
 assert.equal((await rpc({jsonrpc:'2.0',id:1,method:'missing'},env)).error.code,-32601)
})
test('table feed preserves strict thresholds and matches the guide identity',()=>{
 const o=rows[1]
 const table=normalize({offers:[{code:o.code,customer:o.customer,campaign:o.campaign,discount:o.discount,subtotal_threshold:29,
   subtotal_operator:'>',start_date_inclusive:o.valid_from,end_date_inclusive:o.valid_until,time_zone:'UTC',currency:'USD',source_url:roots.tables}]},'tables')[0]
 assert.equal(table.id,normalize({offers:[o]},'guide')[0].id)
})

test('shared quotas, minute reset and closed failure mode',async t=>{
 const instant=Date.now()
 t.mock.method(Date,"now",()=>instant)
 const time=Date.now()+600000
 const client=i=>new Request('https://example.org/api/coupons',{headers:{'CF-Connecting-IP':'192.0.2.'+i}})
 const warn=console.warn
 try{
  console.warn=()=>{}
  for(let i=1;i<=10;i++){
   for(let j=0;j<60;j++)assert.equal(await quota(client(i),env,time),0)
   assert.ok(await quota(client(i),env,time)>0)
  }
  assert.ok(await quota(client(11),env,time)>0)
  assert.equal(await quota(client(1),env,time+60000),0)
  assert.equal(db.prepare('SELECT COUNT(*) n FROM rate_windows').get().n,2)
  await assert.rejects(quota(client(2),{},time+120000),/storage/)
  for(let i=0;i<60;i++)await quota(client(30),env,Date.now())
  const res=await worker.fetch(client(30),env)
  assert.equal(res.status,429)
  assert.ok(+res.headers.get('retry-after')>0)
 }finally{console.warn=warn}
})
test('public v1 reports and fallback to legacy data',async t=>{
 const offers=normalize({offers:rows},'guide')
 offers[0].community={worked:1,total:1}
 offers[1].end='2021-01-01'
 const mock=t.mock.method(globalThis,'fetch',async url=>{
   assert.equal(url,roots.guide+'api/v1/coupons.json')
   return Response.json({site:'guide',source:roots.guide,offers})
 })
 const data=await lookup({country:'FR'})
 assert.equal(data.count,1)
 assert.equal(data.offers[0].community.total,1)
 t.mock.method(console,'error',()=>{})
 mock.mock.mockImplementation(async url=>url.endsWith('/api/v1/coupons.json')?new Response(null,{status:404}):Response.json({offers:rows}))
 assert.equal((await lookup({country:'FR'})).count,2)
})
test('untrusted redirects are never followed',async t=>{
 t.mock.method(console,'error',()=>{})
 const redirect=t.mock.method(globalThis,'fetch',async(url,options)=>{
   assert.ok(url.startsWith(roots.guide))
   assert.equal(options.redirect,'manual')
   return Response.redirect('https://example.org/ignored',302)
 })
 await assert.rejects(lookup({country:'US'}),/unavailable/)
 assert.equal(redirect.mock.callCount(),2)
})
