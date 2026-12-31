import test from 'node:test'
import assert from 'node:assert/strict'
import { defaultOptions, packageStatus, zipMatches } from '../src/model.ts'
import { readState, readSheet, write, RequestError } from '../src/api.ts'

test('A previous ZIP link is valid only for its exact report and legacy output modes',()=>{
  const state = { zip:'/api/download/first', zipOptions:defaultOptions, zipMode:'studio' }
  assert.equal(zipMatches(state,defaultOptions,'studio'),true)
  for (const mode of ['standard','safe']) assert.equal(zipMatches(state,defaultOptions,mode),false)
  for (const change of [{splitDiagram:false},{splitTable:false},{period:'AM'}])
    assert.equal(zipMatches(state,{...defaultOptions,...change},'studio'),false)
  assert.equal(zipMatches({...state,zip:null},defaultOptions,'studio'),false)
})

test('Mixed ZIP results include successes only, and retry only eligible, still-confirmed export errors',()=>{
  const valid = { id:'a',sheets:[{}],confirmed:true }
  const retry = { ...valid,id:'b',error:'failed to render',exportError:'failed to render' }
  const issue = { ...valid,id:'c',error:'mapping failed' }
  const paused = { ...valid,id:'d',excluded:'paused' }
  const bad = { id:'e', sheets:[], error:'bad input' }
  const pending = { ...valid,id:'f',confirmed:false }
  assert.deepEqual(packageStatus([valid,retry,issue,paused,bad,pending]),{
    eligible:[valid,retry], successful:[valid],waiting:[pending],omitted:[retry,issue,paused,bad,pending],
  })
})

test('Same-origin requests always use session cookies, no cache and the reviewed revision for writes',async t=>{
  const calls = []
  t.mock.method(globalThis,'fetch',async (path,opts)=>{
    calls.push([path,opts])
    return Response.json({revision:5})
  })
  await readState()
  await readSheet('A1','ทิศ 1+2')
  const payload = { op:'configure',id:'A1',config:{setup:{tmc_name:'ทดสอบ'}} }
  await write('action',4,payload)
  const file = new FormData()
  file.append('batch','false')
  await write('import',5,file)
  for (const [path,opts] of calls) {
    assert.ok(path.startsWith('/api/'))
    assert.equal(opts.credentials,'same-origin')
    assert.equal(opts.cache,'no-store')
    assert.equal(opts.headers['X-Studio'],'1')
  }
  assert.equal(calls[0][0],'/api/state')
  assert.equal(calls[1][0],'/api/items/A1/sheet?name='+encodeURIComponent('ทิศ 1+2'))
  assert.equal(calls[2][1].method,'POST')
  assert.equal(calls[2][1].headers['X-Revision'],'4')
  assert.deepEqual(JSON.parse(calls[2][1].body),payload)
  assert.equal(calls[3][1].body,file)
  assert.equal(calls[3][1].headers['Content-Type'],undefined)
})

test('Conflicts, expiration and errors surface without replaying commands',async t=>{
  for (const status of [409,410,422,500]) {
    const mock = t.mock.method(globalThis,'fetch',async ()=>Response.json({detail:'ตรวจสถานะ'},{status}))
    await assert.rejects(write('action',4,{op:'analyze',id:'abc'}),e=>
      e instanceof RequestError && e.status===status && e.message==='ตรวจสถานะ')
    assert.equal(mock.mock.callCount(),1)
    mock.mock.restore()
  }
})
