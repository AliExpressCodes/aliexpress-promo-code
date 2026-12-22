import test from 'node:test'
import assert from 'node:assert/strict'
import {aggregate} from './reports.mjs'
const id='ab'.repeat(12)
const issues=[
 {title:'[coupon] worked '+id,created_at:'2026-01-01',user:{type:'User',id:3}},
 {title:'[coupon] failed '+id,created_at:'2026-02-01',user:{type:'User',id:3}},
 {title:'[coupon] worked '+id,created_at:'2026-03-01',user:{type:'User',id:7}},
 {title:'[coupon] worked '+id,created_at:'2026-03-01',user:{type:'Bot',id:10}},
 {title:'[coupon] worked '+id,created_at:'2026-03-01',user:{type:'User',id:11},locked:true}
]
issues.forEach((issue,i)=>issue.number=i+1)
const approved=Object.fromEntries(issues.map(i=>[i.number,i.title]))
test('unknown issues and edited titles are not counted',()=>{
 assert.equal(aggregate([{report_id:id}],issues).get(id).total,0)
 const changed={...issues[0],title:'[coupon] failed '+id}
 assert.equal(aggregate([{report_id:id}],[changed],approved).get(id).total,0)
 assert.equal(aggregate([{report_id:id}],[{...issues[0],number:100}],approved).get(id).total,0)
})
test('latest eligible public issue per account, independent of order',()=>{
 const actual=aggregate([{report_id:id}],issues.reverse(),approved).get(id)
 assert.deepEqual(actual,{worked:1,failed:1,total:2,last_reported_success:'2026-03-01',success_rate_percent:50})
 assert.equal(aggregate([{report_id:id}],[]).get(id).success_rate_percent,null)
})
