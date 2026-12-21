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
test('latest eligible public issue per account, independent of order',()=>{
 const actual=aggregate([{report_id:id}],issues.reverse()).get(id)
 assert.deepEqual(actual,{worked:1,failed:1,total:2,last_reported_success:'2026-03-01',success_rate_percent:50})
 assert.equal(aggregate([{report_id:id}],[]).get(id).success_rate_percent,null)
})
