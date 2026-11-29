import {test} from 'node:test'
import assert from 'node:assert/strict'
import {compareLedger,rejectedPlans} from '../src/utils/replay.mjs'

test('unavailable costs sort after observed zeroes and losses in both directions',()=>{
  const rows=[null,0,-1,NaN,2].map(cost=>({cost}))
  for(const [ascending,expected] of [[true,[-1,0,2]],[false,[2,0,-1]]]){
    const sorted=[...rows].sort((a,b)=>compareLedger(a,b,t=>t.cost,ascending))
    assert.deepEqual(sorted.slice(0,3).map(t=>t.cost),expected)
  }
})

test('older rejections retain their plan attribution and exact reason across pagination',()=>{
  const old={key:'A',state:'WAITING',strategy:'bos_order_block'}
  const events=[old,{key:'A',state:'INVALIDATED',reason:'liquidity level breached'},
    ...Array.from({length:125},(_,i)=>({key:String(i),state:'FILLED'})),
    {key:'B',state:'REJECTED',strategy:'displacement_fvg',reason:'waiting plan limit'}]
  assert.deepEqual(rejectedPlans(events,'BOS'),[{key:'A',state:'INVALIDATED',strategy:'bos_order_block',reason:'liquidity level breached'}])
  assert.deepEqual(rejectedPlans(events,'').map(e=>e.key),['B','A'])
  assert.deepEqual(events[0],old)
})
