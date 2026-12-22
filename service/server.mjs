// Node 22+. Standard I/O by default. Pass --http for a loopback HTTP server.
import { createInterface } from 'node:readline'
import { createServer } from 'node:http'
import { readFileSync } from 'node:fs'
import { once } from 'node:events'
import worker, {rpc,roots} from './worker/index.js'
import {site} from './config.mjs'

const env={local:true}
if (process.argv.includes('--local')) {
  env.loadFeed=async url=>{
    if (url!==roots[site]+'coupons.json') throw Error('Build the selected site first.')
    const dir=site==='guide'?'_site':'public'
    return new Response(readFileSync(new URL('../'+dir+'/coupons.json',import.meta.url)))
  }
}
function defaults(msg){
 if(msg?.method==='tools/call' && msg.params?.arguments && typeof msg.params.arguments==='object' && !Object.hasOwn(msg.params.arguments,'site'))
   msg.params.arguments.site=site
 return msg
}
if(process.argv.includes('--http')){
 const port=Number(process.env.PORT||8787)
 const server=createServer(async(req,res)=>{
   try{
     if(!['127.0.0.1:'+port,'localhost:'+port].includes(req.headers.host)) {res.writeHead(403).end();return}
     const url=new URL(req.url,'http://127.0.0.1:'+port)
     if(url.pathname==='/api/reports'){res.writeHead(405).end();return}
     if(!url.searchParams.has('site'))url.searchParams.set('site',site)
     let body
     if(req.method==='POST'){
       let text=''
       req.setEncoding("utf8")
       for await(const b of req){text+=b;if(text.length>65536){res.writeHead(413).end();return}}
       try{body=JSON.stringify(defaults(JSON.parse(text)))}catch{body=text}
     }
     const result=await worker.fetch(new Request(url,{method:req.method,headers:req.headers,body}),env)
     res.writeHead(result.status,Object.fromEntries(result.headers))
     res.end(Buffer.from(await result.arrayBuffer()))
   }catch{res.writeHead(400).end()}
 })
 server.listen(port,'127.0.0.1',()=>console.error('Coupon API on http://127.0.0.1:'+port))
}else{
 const lines=createInterface({input:process.stdin,crlfDelay:Infinity})
 for await(const line of lines){
   let response
   try{response=await rpc(defaults(JSON.parse(line)),env)}
   catch{response={jsonrpc:'2.0',id:null,error:{code:-32700,message:'Invalid JSON'}}}
   if(response&&!process.stdout.write(JSON.stringify(response)+'\n'))await once(process.stdout,'drain')
 }
}
