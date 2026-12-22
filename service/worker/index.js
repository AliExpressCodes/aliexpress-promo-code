// The allowlist is fixed. User input cannot select a fetch destination.
export const roots = {
  guide:'https://aliexpresscodes.github.io/aliexpress-promo-code/',
  tables:'https://aliexpresscodes.github.io/Latest-Aliexpress-Promo-Codes/'
}
const own = (o,k) => Object.prototype.hasOwnProperty.call(o,k)
class Invalid extends Error {}
function requireInput(condition, reason) { if(!condition) throw new Invalid(reason) }
const cents = n => Math.round(Number(n)*100)
const localDay = (date, timeZone) => new Intl.DateTimeFormat('sv-SE',
  {year:'numeric',month:'2-digit',day:'2-digit',timeZone}).format(date)

export function normalize(feed,site,now=new Date()){
  const offers=[]
  for(const row of feed.offers){
    const guide=site==='guide'
    const country=guide ? (row.scope.split('-')[1]||'GLOBAL') : row.required_shipping_country||'GLOBAL'
    const start=row.valid_from??row.start_date_inclusive
    const end=row.valid_until??row.end_date_inclusive
    const zone=row.timezone??row.time_zone
    const today=localDay(now,zone)
    if(today<start || today>end) continue
    const minimum=row.minimum_order??row.subtotal_threshold
    const rule=guide ? (row.minimum_inclusive?'>=':'>') : row.subtotal_operator
    const source=row.url??row.source_url
    if(!source.startsWith(roots[site]) || !['>','>='].includes(rule) || row.currency!=='USD'
      || !['any','new','returning'].includes(row.customer) || !(minimum>=row.discount&&row.discount>0))
      throw Error('Invalid coupon source')
    // Both guides share votes only for identical terms and validity windows.
    const id=[row.campaign,row.code,row.customer,country,rule==='>'?'gt':'gte',cents(minimum),cents(row.discount),start,end,zone].join(':')
    offers.push({id,code:row.code,customer:row.customer,country,discount:row.discount,minimum,operator:rule,
      currency:'USD',start,end,time_zone:zone,source_url:source,source:'Publisher submission',
      checkout_verified_at:row.checkout_verified_at??null})
  }
  return offers
}

const properties={
  site:{type:'string',enum:['guide','tables'],description:'Guide or single-page tables. Default guide.'},
  country:{type:'string',description:'Shipping country such as US, FR, SA or GLOBAL. US uses USA-only offers. Other destinations use local and Global offers where available.'},
  amount:{type:'number',minimum:0,maximum:9999999.99,description:'Eligible subtotal in USD before shipping and taxes, up to two decimals.'},
  customer:{type:'string',enum:['new','returning'],description:'AliExpress account type.'},
  code:{type:'string',description:'Exact promo code.'}
}
const all=Object.keys(properties)
const spec=[
 ['get_country_coupons','List date-eligible USD terms. Availability is confirmed only at checkout.',all,['country']],
 ['get_best_coupon','Find the largest single listed discount for a subtotal and account type.',all,['country','amount','customer']],
 ['calculate_savings','Estimate the subtotal with a specific code. Discounts do not stack.',all,['country','amount','customer','code']],
 ['get_new_customer_codes','List matching new-account offers.',all.filter(k=>k!=='customer'),['country']],
 ['check_coupon_expiration','Look up the inclusive end date and time zone. A missing code is unlisted, not necessarily expired.',['site','code','country'],['code']]
]
export const tools=spec.map(([name,description,fields,required])=>({name,description,
  annotations:{readOnlyHint:true,destructiveHint:false,idempotentHint:true,openWorldHint:true},
  inputSchema:{type:'object',additionalProperties:false,required,properties:Object.fromEntries(fields.map(k=>[k,properties[k]]))}}))

function checkedOffer(o,site,now){
  const base=roots[site]
  if(!o||typeof o.source_url!=='string'||!o.source_url.startsWith(base)||
     !new URL(o.source_url).href.startsWith(base)||!/^[-A-Za-z0-9_]{2,48}$/.test(o.code)||
     !['any','new','returning'].includes(o.customer)||!['>','>='].includes(o.operator)||
     !Number.isFinite(o.discount)||!Number.isFinite(o.minimum)||o.discount<=0||o.discount>o.minimum||
     o.currency!=='USD'||!/^([A-Z]{2}|GLOBAL)$/.test(o.country))throw Error('Invalid offer')
  const day=localDay(now,o.time_zone)
  return o.start<=day && day<=o.end && o.publisher_check?.result!=='rejected'
}
async function catalogue(site,env){
  requireInput(typeof site==='string'&&own(roots,site),'Unknown site')
  if(env.loadFeed)return normalize(await (await env.loadFeed(roots[site]+'coupons.json')).json(),site)
  const base=roots[site]
  // Prefer the versioned data including evidence. Allow the original format during rollouts.
  for(const path of ['api/v1/coupons.json','coupons.json']){
    try{
      const response=await fetch(base+path,{redirect:'manual',headers:{Accept:'application/json','User-Agent':'AliExpressCodes-Reader/1.0'}})
      if(!response.ok)throw Error('status '+response.status)
      const feed=await response.json()
      if(path==='coupons.json')return normalize(feed,site)
      if(feed.site!==site||feed.source!==base||!Array.isArray(feed.offers))throw Error('Unexpected source')
      const date=new Date()
      return feed.offers.filter(o=>checkedOffer(o,site,date))
    }catch(e){console.error('Coupon feed',site,path,String(e.message).slice(0,160))}
  }
  throw Error('Both data sources are unavailable')
}
function validateQuery(args){
  requireInput(args&&typeof args==='object'&&!Array.isArray(args)&&Object.keys(args).every(k=>own(properties,k)),'Invalid query fields')
  if(args.customer!==undefined) requireInput(['new','returning'].includes(args.customer),'Expected new or returning')
  if(args.country!==undefined)requireInput(typeof args.country==='string'&&/^(GLOBAL|[a-z]{2})$/i.test(args.country),'Expected two-letter country or GLOBAL')
  if(args.amount!==undefined)requireInput(['string','number'].includes(typeof args.amount)&&/^\d{1,7}(\.\d{1,2})?$/.test(String(args.amount)),'Invalid USD subtotal')
  if(args.code!==undefined)requireInput(typeof args.code==='string'&&/^[a-z0-9_-]{2,48}$/i.test(args.code),'Invalid code')
}
export async function lookup(args,env={},mode='list'){
  validateQuery(args)
  const {site='guide',amount,customer,code}=args
  const country=args.country?.toUpperCase()
  if(mode==='best')requireInput(country&&amount!==undefined&&customer,'Include country, amount and customer')
  const items=(await catalogue(site,env)).filter(o=>
    (!country||o.country===country||(o.country==='GLOBAL'&&country!=='US')) &&
    (!code||o.code.toUpperCase()===code.toUpperCase())&&(!customer||o.customer==='any'||o.customer===customer)&&
    (amount===undefined||(o.operator==='>'?cents(amount)>cents(o.minimum):cents(amount)>=cents(o.minimum))))
  items.sort((a,b)=>b.discount-a.discount||a.minimum-b.minimum||a.id.localeCompare(b.id))
  if(mode==='best') items.splice(1)
  if(amount!==undefined)for(const o of items)o.estimated_subtotal=(cents(amount)-cents(o.discount))/100
  return {site,source:roots[site],currency:'USD',count:items.length,offers:items,
    note:'Publisher terms, inclusive dates. Global availability varies. Community reports are unverified. Confirm the discount at checkout.'}
}

export async function rpc(message,env){
  const raw=message?.id
  const id=(typeof raw==='string'&&raw.length<=256)||Number.isSafeInteger(raw)?raw:null
  const error=(code,message)=>({jsonrpc:'2.0',id,error:{code,message}})
  if((own(message||{},'id')&&id===null)||message?.jsonrpc!=='2.0'||typeof message.method!=='string')return error(-32600,'Invalid Request')
  if(!own(message,'id'))return null
  const {method,params={}}=message
  const versions=['2026-07-28','2025-11-25','2025-06-18','2025-03-26','2024-11-05']
  const serverInfo={name:'aliexpresscodes-independent',version:'1.0.0'}
  const capabilities={tools:{listChanged:false}}
  let result
  if(method==='server/discover')result={supportedVersions:versions,serverInfo,capabilities}
  else if(method==='initialize')result={protocolVersion:versions.includes(params?.protocolVersion)?params.protocolVersion:versions[0],serverInfo,capabilities}
  else if(method==='ping')result={}
  else if(method==='tools/list')result={tools}
  else if(method==='tools/call'){
    const tool=tools.find(t=>t.name===params?.name)
    if(!tool)return error(-32602,'Unknown tool')
    const args=params.arguments
    const schema=tool.inputSchema
    if(!args||typeof args!=='object'||Array.isArray(args)||schema.required.some(k=>!own(args,k))||
      Object.keys(args).some(k=>!own(schema.properties,k)||typeof args[k]!==schema.properties[k].type))
      return error(-32602,'Invalid arguments')
    try{
      const query=tool.name==='get_new_customer_codes'?{...args,customer:'new'}:args
      const data=await lookup(query,env,['get_best_coupon','calculate_savings'].includes(tool.name)?'best':'list')
      result={content:[{type:'text',text:JSON.stringify(data)}],structuredContent:data}
    }catch(e){if(!(e instanceof Invalid))console.error('Tool source error',String(e.message).slice(0,140));result={isError:true,content:[{type:'text',text:e instanceof Invalid?e.message:'Coupon source temporarily unavailable'}]}}
  }else return error(-32601,'Method not found')
  return {jsonrpc:'2.0',id,result}
}

const documentation=`<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AliExpress coupon API · Independent guide</title>
<style>body{font:17px/1.6 system-ui;margin:6vh auto;padding:0 6%;max-width:760px;color:#173b36}h1,h2{line-height:1.2}h1{font-size:clamp(30px,5vw,46px)}h2{margin-top:2em;font-size:23px}a{color:#006957}code,pre{background:#edf6f3;overflow-wrap:anywhere;padding:.1em .3em}pre{padding:16px;white-space:pre-wrap;font-size:15px;border-left:4px solid #08795f}footer{margin-top:3em;border-top:1px solid #bad7ce;padding-top:1em}</style>
<main><a href="${roots.guide}">Country guides</a> · <a href="${roots.tables}">Coupon tables</a>
<h1>AliExpress coupon API</h1>
<p>Find a code by delivery country, eligible subtotal in US dollars and customer type. This independent service uses publisher-supplied offers.</p>
<h2>Find a discount</h2>
<pre>GET /api/best?country=US&amp;amount=150&amp;customer=returning&amp;site=tables</pre>
<a href="/api/best?country=US&amp;amount=150&amp;customer=returning&amp;site=tables">Try the $150 example →</a>
<p>Use <code>site=guide</code> or <code>site=tables</code>. Enter a two-letter country code or GLOBAL, and customer new or returning. US searches use the US table. Choose GLOBAL to check worldwide offers separately. Shipping and taxes are excluded.</p>
<p>Use <a href="/api/coupons?site=guide">guide data</a> or <a href="/api/coupons?site=tables">table data</a> to list offers. The same filters and an optional <code>code</code> work on <code>/api/coupons</code>.</p>
<h2>Connect an assistant</h2><p>Send JSON-RPC requests to <code>POST /mcp</code> or use the public read-only endpoint <code>POST /api/mcp</code>.</p>
<pre>{"jsonrpc":"2.0","id":1,"method":"tools/list"}</pre>
<p>${tools.map(t=>'<code>'+t.name+'</code>').join(' · ')}</p>
<h2>How to read the data</h2><p>Dates are inclusive in the specified time zone. A strict minimum excludes the amount shown. A missing result can mean the campaign ended or the order does not qualify.</p>
<p>“Worked” and “Didn’t work” are unverified visitor reports. Reports are separate from coupon terms. Only reviewed reports count, once per GitHub account per offer. Reports never determine discounts or eligibility. Reports on GitHub are public. The service allows 60 API or MCP calls per client address and 600 overall per minute. Temporary rate counters are separate from coupon data. The percentage is the share of positive reports, not an acceptance guarantee. Without reports it is null. No purchase data is requested. Only AliExpress can confirm a discount at checkout.</p>
<footer>Independent coupon data · USD</footer></main></html>`

// The public service has no coupon or report write path. D1 stores quota counters only.
const windows=new Map()
let currentMinute=-1
export async function quota(request,env,now=Date.now()){
  const minute=Math.floor(now/60000)
  if(currentMinute!==minute){windows.clear();currentMinute=minute}
  const retry=60-Math.floor(now/1000)%60
  const global='all'
  if(windows.get(global)>=600)return retry
  // Use the platform-assigned client address, never a caller's X-Forwarded-For.
  const ip=request.headers.get('CF-Connecting-IP')||'shared'
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(minute+'|'+ip))
  const client=Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('')
  async function take(bucket,maximum){
    if(windows.get(bucket)>=maximum)return false
    let hits
    if(env.DB){
      const sql='INSERT INTO rate_windows(minute,bucket,hits) VALUES (?,?,1) ON CONFLICT(minute,bucket) DO UPDATE SET hits=hits+1 WHERE hits<? RETURNING hits'
      const {results}=await env.DB.prepare(sql).bind(minute,bucket,maximum).all()
      hits=results[0]?.hits
      if(bucket===global&&hits===1)await env.DB.prepare('DELETE FROM rate_windows WHERE minute < ?').bind(minute).run()
    }else if(env.local===true){
      hits=(windows.get(bucket)||0)+1
    }else throw Error('Unavailable quota storage')
    if(currentMinute===minute)windows.set(bucket,hits??maximum)
    if(hits===maximum)console.warn('Coupon service quota reached',bucket===global?'service':'client',minute)
    return Number.isInteger(hits)&&hits>0&&hits<=maximum
  }
  if(!await take(client,60)||!await take(global,600))return retry
  return 0
}

export default {async fetch(request,env){
 const url=new URL(request.url),path=url.pathname,origin=request.headers.get('Origin')
 const headers={'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store',
  'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY',
  'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
  'Permissions-Policy':'camera=(), microphone=(), geolocation=()',
  'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Content-Type,MCP-Protocol-Version,Accept,Mcp-Session-Id'}
 const json=(data,status=200)=>new Response(JSON.stringify(data),{status,headers})
 const mcp=path==='/mcp'||path==='/api/mcp'
 if(!mcp&&!['/','/api/best','/api/coupons'].includes(path))return json({error:'Not found'},404)
 if(mcp&&origin&&!['https://aliexpresscodes.github.io',url.origin,'https://chatgpt.com'].includes(origin))return json({error:'Origin not allowed'},403)
 const method=mcp?'POST':'GET'
 headers['Access-Control-Allow-Methods']=method+', OPTIONS'
 if(request.method==='OPTIONS')return new Response(null,{status:204,headers})
 if(request.method!==method)return new Response(null,{status:405,headers:{...headers,Allow:method+', OPTIONS'}})
 if(url.search.length>512)return json({error:'Query too long'},414)
 if(path==='/')return new Response(documentation,{headers:{...headers,'Content-Type':'text/html; charset=utf-8'}})
 try{
  const wait=await quota(request,env)
  if(wait){
    headers['Retry-After']=String(wait)
    return json({error:'Too many requests'},429)
  }
  if(!mcp){
    const args=Object.fromEntries(url.searchParams)
    if(url.searchParams.size!==Object.keys(args).length)throw new Invalid('Duplicate query parameter')
    return json(await lookup(args,env,path==='/api/best'?'best':'list'))
  }
  if(!/^application\/json(?:;|$)/i.test(request.headers.get('Content-Type')||''))return json({error:'Use application/json'},415)
  const limit=16384
  if(Number(request.headers.get('Content-Length'))>limit)return json({error:'Request too large'},413)
  let body='',size=0
  if(request.body){
    const decoder=new TextDecoder()
    for await(const block of request.body){
      size+=block.byteLength
      if(size>limit)return json({error:'Request too large'},413)
      body+=decoder.decode(block,{stream:true})
    }
    body+=decoder.decode()
  }
  let data
  try{data=JSON.parse(body)}catch{return json({jsonrpc:'2.0',id:null,error:{code:-32700,message:'Parse error'}},400)}
  const response=await rpc(data,env)
  return response?json(response):new Response(null,{status:202,headers})
 }catch(e){
  if(e instanceof Invalid)return json({error:e.message},400)
  console.error('Read service unavailable',path)
  return json({error:'Service temporarily unavailable'},503)
 }
}}
