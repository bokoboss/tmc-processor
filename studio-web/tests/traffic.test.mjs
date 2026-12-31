import test from 'node:test'
import assert from 'node:assert/strict'
import { defaultSite, clean, configFrom, initialConfig, optionsMatch, defaultOptions } from '../src/model.ts'
import {
  assign, bearing, convertScheme, directionPad, duplicateGroups, hasFrontage, inUse, movementCode, withFrontage,
  nextBlank, overlapsFor, parseCode, physical, roadRows, route, routeKey, routeProblem, routeText, shortCode,
} from '../src/traffic.ts'

const frontage = { ...defaultSite, frontage:true }
const v1 = { scheme:'from_to', site:frontage }
const v2 = { scheme:'approach_movement', site:frontage }
const source = (index, r=route('')) => ({
  raw_sheet:'sheet '+index, ...r, include_in_report:true, include_in_peak:true,
})
const routes = config => directionPad(config).rows.flatMap(row=>row.cells).filter(Boolean)

test('mixed intersection splits only actual E/W arms, also under V2 and rotation',()=>{
  const site = withFrontage({...defaultSite,rotation:90},['W','E'])
  assert.deepEqual(site.frontageLegs,['E','W'])
  assert.deepEqual(routes({...v1,site}).map(shortCode),[
    'NE','NS','NW','NU','ES','EWF','EWM','EN','EUM',
    'SW','SN','SE','SU','WN','WEF','WEM','WS','WUM',
  ])
  for (const config of [v1,v2]){
    const keys=routes({...config,site})
    const turns=keys.map(r=>physical(r.movement_code,config.scheme))
    assert.equal(keys.length,18)
    assert.deepEqual(turns.filter((_,i)=>keys[i].from_stream==='F').map(d=>d.from),['E','W'])
    assert.equal(keys.every(r=>!routeProblem(r,config.scheme,site)),true)
  }
  assert.equal(parseCode('NSF',{...v1,site}),null)
  assert.equal(parseCode('WN M→F',{...v1,site}),null)
  assert.equal(parseCode('WN F→M',{...v1,site}).from_stream,'F')
  assert.equal(parseCode('NU',{...v1,site}).from_stream,'')
  assert.equal(parseCode('WU',{...v1,site}),null)
  assert.deepEqual(withFrontage(site,[]),{...defaultSite,rotation:90})
  assert.deepEqual(withFrontage(site,site.legs),{...frontage,rotation:90})
})

test('a frontage ending at the junction does not invent an exit on the opposite arm',()=>{
  const site = withFrontage({...defaultSite,type:'uturn',legs:['W','E'],uturns:['W','E']},['W','N'])
  assert.deepEqual(site.frontageLegs,['W'])
  assert.equal(hasFrontage(site,'E'),false)
  const pad = routes({...v1,site})
  assert.deepEqual(pad.map(shortCode),['EW','EU','WEF','WEM','WUM'])
  assert.deepEqual(pad.find(r=>r.from_stream==='F'),route('WE','F',''))
  assert.deepEqual(parseCode('WEF',{...v1,site}),route('WE','F',''))
  assert.equal(parseCode('WE F→F',{...v1,site}),null)
  assert.equal(parseCode('EW F→M',{...v1,site}),null)
})

test('all physical frontage subsets respect both ends of a route in V1 and V2',()=>{
  const arms = defaultSite.legs
  const forms = [
    ['four_leg',arms],
    ...arms.map(missing=>['three_leg',arms.filter(k=>k!==missing)]),
    ...['segment','uturn'].flatMap(type=>[[type,['N','S']],[type,['E','W']]]),
  ]
  for (const [type,legs] of forms) for (let mask=0;mask<2**legs.length;mask++) {
    const enabled = legs.filter((_,i)=>mask & (1<<i))
    const uturns = type==='segment' ? [] : type==='uturn' ? legs.slice(0,1) : legs
    const site = withFrontage({...defaultSite,type,legs,uturns},enabled)
    assert.deepEqual(arms.filter(l=>hasFrontage(site,l)),enabled)
    for (const {scheme} of [v1,v2]) {
      const pad = routes({site,scheme})
      const throughF = enabled.filter(l=>legs.includes(arms[(arms.indexOf(l)+2)%4]))
      assert.equal(pad.length,legs.length*(legs.length-1)+uturns.length+throughF.length)
      assert.deepEqual(pad.filter(r=>r.from_stream==='F').map(r=>physical(r.movement_code,scheme).from),throughF)
      for (const r of pad) {
        assert.deepEqual(parseCode(shortCode(r),{site,scheme}),r)
        const {from,to} = physical(r.movement_code,scheme)
        for (const [f,t] of [['F','F'],['M','F'],['F','M']]) {
          const valid = (f!=='F'||enabled.includes(from)) && (t!=='F'||enabled.includes(to))
          assert.equal(!routeProblem(route(r.movement_code,f,t),scheme,site),valid)
        }
      }
    }
  }
})

test('a saved left turn keeps its source and exit, including a junction without U-turns',()=>{
  for (const [base,code] of [[v1,'WN'],[v2,'EL']]) {
    const site = {...frontage,type:'three_leg',legs:['W','N','E'],uturns:[]}
    const mapping = [source(1,route(code,'M','F')),source(2,route(code,'F','M')),
      {...source(3,route(code,'M')),include_in_report:false}]
    const config = {...base,site,mapping}
    const pad=directionPad(config).rows
    const left=active=>roadRows(config,pad,active).flatMap(row=>row.cells)
      .filter(r=>r?.movement_code===code).map(shortCode)
    const pairs=[code+' M→F',code+' F→M']
    assert.deepEqual(left(),pairs)
    assert.deepEqual(left(route(code)),[code])
    assert.deepEqual(left(),pairs)
    assert.deepEqual(mapping[0],source(1,route(code,'M','F')))
  }
})

test('restored U-turn arrows reflect real transfers, with a separate temporary keypad preview',()=>{
  for (const [base,code] of [[v1,'WU'],[v2,'EU']]) {
    const site = {...frontage,type:'uturn',legs:['W','E'],uturns:['W']}
    const mapping = [source(1,route(code,'M','F')),source(2,route(code,'F','M')),
      source(3,route(code,'M','F')),{...source(4,route(code,'F')),include_in_report:false}]
    const config={...base,site,mapping}
    const pad=directionPad(config).rows
    const keys=active=>roadRows(config,pad,active).flatMap(row=>row.cells)
      .filter(r=>r?.movement_code.endsWith('U')).map(shortCode)
    const saved=[code+' M→F',code+' F→M']
    assert.deepEqual(keys(),saved)
    assert.deepEqual(keys(route(code,'M')),[...saved,code+'M'])
    assert.deepEqual(keys(),saved)
    assert.equal(routes(config).length,5)
  }
})

test('V1 physical route uses incoming arm first and U returns to that arm',()=>{
  const paths = {
    N:['NE','NS','NW','NU'],
    E:['ES','EW','EN','EU'],
    S:['SW','SN','SE','SU'],
    W:['WN','WE','WS','WU'],
  }
  for (const [leg,codes] of Object.entries(paths)) {
    codes.forEach((code,index)=>{
      const end = code[1]==='U'?leg:code[1]
      const move = 'LTRU'[index]
      assert.deepEqual(physical(code,v1.scheme),{ from:leg, to:end, turn:move })
      assert.equal(movementCode(leg,move,v1.scheme),code)
    })
  }
  assert.equal(routeText(route('WN'),{west_label:'ปราจีนบุรี',north_label:'นครราชสีมา'},v1.scheme),
    'ปราจีนบุรี → นครราชสีมา')
  assert.equal(routeText(route('NW'),{west_label:'ปราจีนบุรี',north_label:'นครราชสีมา'},v1.scheme),
    'นครราชสีมา → ปราจีนบุรี')
})

test('V2 heading and V1 arm stay separate, conversion round-trips all movements',()=>{
  const equivalents = {
    NT:'SN', NL:'SW', NR:'SE', NU:'SU',
    ET:'WE', EL:'WN', ER:'WS', EU:'WU',
    ST:'NS', SL:'NE', SR:'NW', SU:'NU',
    WT:'EW', WL:'ES', WR:'EN', WU:'EU',
  }
  for (const [heading,pair] of Object.entries(equivalents)) {
    assert.deepEqual(physical(heading,v2.scheme),physical(pair,v1.scheme))
    const row = source(1,route(heading,'F','M'))
    const converted = convertScheme([row],v2.scheme,v1.scheme)
    assert.deepEqual(converted,[source(1,route(pair,'F','M'))])
    assert.deepEqual(convertScheme(converted,v1.scheme,v2.scheme),[row])
  }
  assert.equal(physical('NT',v1.scheme),null)
  assert.equal(physical('NS',v2.scheme),null)
  assert.equal(physical('NN',v1.scheme),null)
})

test('Single-click assignment advances 20 sheets and never changes the workbook order',()=>{
  let mapping = Array.from({length:20},(_,i)=>source(i))
  const original = mapping
  let index = 0
  const keys = routes(v1)
  assert.equal(keys.length,20)
  assert.equal(new Set(keys.map(routeKey)).size,20)
  keys.forEach((r,i)=>{
    assert.equal(index,i)
    mapping = assign(mapping,index,r)
    index = nextBlank(mapping,index)
  })
  assert.equal(index,19)
  assert.deepEqual(mapping.map(row=>row.raw_sheet),original.map(row=>row.raw_sheet))
  assert.equal(original.every(row=>!row.movement_code),true)
  assert.equal(mapping.every(row=>!routeProblem(row,v1.scheme,v1.site)),true)
  assert.deepEqual(duplicateGroups(mapping),[])
})

test('A repeated code still advances, skips assigned/excluded sheets, undo restores the prior row',()=>{
  const excluded = { ...source(2), include_in_report:false }
  const first = source(0,route('WE','F'))
  let rows = [first,source(1),excluded,source(3,route('NW')),source(4)]
  const before = rows
  rows = assign(rows,1,route('WE','F'))
  assert.equal(nextBlank(rows,1),4)
  assert.deepEqual(duplicateGroups(rows),[[0,1]])
  assert.equal(inUse(excluded),false)
  const fixed = assign(rows,1,route('WE','M'))
  assert.deepEqual(duplicateGroups(fixed),[])
  assert.equal(before[1].movement_code,'')
  assert.equal(nextBlank(before,4),1)
})

test('Physical lane pairs and named openings are separate even if the report merges them',()=>{
  const inbound = source(1,route('WU','M','F'))
  const outbound = source(2,route('WU','F','M'))
  const third = { ...inbound, raw_sheet:'sheet 3', opening_id:'2' }
  const fourth = { ...outbound, raw_sheet:'sheet 4' }
  const fifth = { ...third, raw_sheet:'sheet 5' }
  assert.deepEqual(duplicateGroups([inbound,outbound,third,fourth,fifth]),[[1,3],[2,4]])
  assert.equal(shortCode(inbound),'WU M→F')
  assert.equal(shortCode(outbound),'WU F→M')
  assert.ok(routeProblem(route('WU','M',''),v1.scheme,v1.site))
  assert.equal(shortCode(route('WU','M','')),'WU M→?')
  assert.equal(routeProblem(route('WE','M',''),v1.scheme,v1.site),'')
  assert.equal(shortCode(route('WE','combined')),'WE M+F')
  assert.equal(shortCode(route('WN')),'WN')
})

test('Aggregate overlap permits the shortcut only for verified, fully included, unambiguous components',()=>{
  const rows = ['1','2','3','1+2','2+3'].map(n=>source(n))
  const sum = {aggregate:'sheet 1+2',children:['sheet 1','sheet 2'],matched:true}
  const shared = {aggregate:'sheet 1+2',children:['sheet 2+3'],matched:false,shared:['2']}
  assert.deepEqual([...overlapsFor(rows,[sum]).safeTotals],['sheet 1+2'])
  assert.equal(overlapsFor(rows,[sum,shared]).safeTotals.size,0)
  assert.equal(overlapsFor(rows,[sum,shared]).conflicts.length,2)
  assert.equal(overlapsFor(rows,[{...sum,matched:false}]).safeTotals.size,0)
  rows[1].include_in_report=false
  assert.equal(overlapsFor(rows,[sum]).safeTotals.size,0)
  rows[3].include_in_report=false
  assert.equal(overlapsFor(rows,[sum,shared]).conflicts.length,0)
})

test('Three-leg, road segment and one-sided U openings expose only valid choices',()=>{
  const three = { ...frontage, type:'three_leg', legs:['N','E','W'], uturns:[] }
  const section = { ...frontage, type:'segment', legs:['E','W'], uturns:[] }
  for (const config of [v1,v2]) {
    assert.equal(routes({...config,site:three}).every(r=>{
      const d = physical(r.movement_code,config.scheme)
      return d.from!=='S' && d.to!=='S' && d.turn!=='U'
    }),true)
  }
  assert.deepEqual(routes({...v1,site:section}).map(shortCode),['EWF','EWM','WEF','WEM'])
  for (const leg of ['W','E']) for (const f of ['M','F']) for (const t of ['M','F']) {
    const site = { ...section,type:'uturn',uturns:[leg] }
    const rows = directionPad({...v1,site},[f,t]).rows.flatMap(r=>r.cells).filter(Boolean)
    assert.deepEqual(rows.filter(r=>r.movement_code.endsWith('U')),[route(leg+'U',f,t)])
  }
})

test('Custom road angles and rotation leave codes and route identities unchanged',()=>{
  const slant = { ...frontage, angles:{N:15,E:87,S:166,W:279},rotation:100 }
  assert.deepEqual(routes({...v1,site:slant}),routes(v1))
  assert.equal(bearing('N',slant),115)
  assert.equal(bearing('W',slant),19)
  assert.equal(bearing('W',{...slant,rotation:-300}),339)
})

test('Paste validates codec, pair, frontage and disabled legs before assignment',()=>{
  for (const r of routes(v1)) assert.deepEqual(parseCode(shortCode(r),v1),r)
  assert.deepEqual(parseCode(' wu M → F ',v1),route('WU','M','F'))
  assert.deepEqual(parseCode('WU F->M',v1),route('WU','F','M'))
  assert.deepEqual(parseCode('WE M+F',v1),route('WE','combined'))
  assert.equal(parseCode('WU',v1),null)
  assert.equal(parseCode('WEF',{...v1,site:defaultSite}),null)
  assert.equal(parseCode('WN',v2),null)
  assert.equal(parseCode('99',v1),null)
  assert.equal(parseCode('SRT',v1),null)
})

test('Group confirmation requires an analyzed, unreviewed, warning-free item',()=>{
  const item = { sheets:[{}], analyzed:true, qc:[{severity:'info'}] }
  assert.equal(clean(item),true)
  for (const patch of [{confirmed:true},{qc:[{severity:'warning'}]},{issues:['dup']},
    {warnings:['date']},{sheets:[]},{analyzed:false},{excluded:'hold'},{error:'failed'}])
    assert.equal(clean({...item,...patch}),false)
  assert.equal(configFrom({sheets:[]}),initialConfig)
  assert.equal(optionsMatch(defaultOptions,undefined),false)
  for (const key of ['splitDiagram','splitTable','period'])
    assert.equal(optionsMatch(defaultOptions,{...defaultOptions,[key]:key==='period'?'AM':false}),false)
})
