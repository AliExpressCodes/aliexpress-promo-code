// Only explicitly submitted public reports count. Never publish issue text or usernames.
export function aggregate(offers,issues,approved={}){
 const buckets=new Map(offers.map(o=>[o.report_id,new Map()]))
 for(const issue of issues){
   if(issue.pull_request||issue.user?.type!=='User'||!issue.user.id||issue.locked||issue.state_reason==='not_planned')continue
   if(!Number.isSafeInteger(issue.number)||!Object.hasOwn(approved,issue.number)||approved[issue.number]!==issue.title)continue
   const match=/^\[coupon\] (worked|failed) ([a-f0-9]{24})$/.exec(issue.title)
   if(!match||!buckets.has(match[2]))continue
   const voters=buckets.get(match[2]),last=voters.get(issue.user.id)
   if(!last||last.time<issue.created_at)voters.set(issue.user.id,{ok:match[1]==='worked',time:issue.created_at})
 }
 return new Map([...buckets].map(([key,voters])=>{
  const votes=[...voters.values()],total=votes.length,yes=votes.filter(x=>x.ok)
  return [key,{total,worked:yes.length,failed:total-yes.length,success_rate_percent:total?Math.round(yes.length*1000/total)/10:null,last_reported_success:yes.map(x=>x.time).sort().at(-1)??null}]
 }))
}
