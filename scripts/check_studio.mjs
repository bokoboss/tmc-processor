// Browser acceptance for both packaged and development builds. Only synthetic workbooks.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'
import { performance } from 'node:perf_hooks'
const require = createRequire(new URL('../studio-web/package.json', import.meta.url))
const { chromium } = require('playwright')
const [url, out, twenty] = process.argv.slice(2)
assert.match(url, /^https?:\/\/127\.0\.0\.1:\d+\/$/)
const mode = url.startsWith('https') ? 'https' : 'local'
const base = fileURLToPath(new URL('../samples/demo/DEMO_TMC1_FourLeg', import.meta.url))
const browser = await chromium.launch({ executablePath:process.env.STUDIO_CHROMIUM || undefined })
const errors = []
const stats = {mode, downloads:[], views:[], errors, external:[]}
const file = label => path.join(out, mode+'-'+label)
const data = ['WN','NW','NE','SW']
const viewport = { width:1280, height:720 }
let current
async function fresh() {
  const ctx = await browser.newContext({viewport, ignoreHTTPSErrors: mode === 'https', acceptDownloads:true})
  const page = await ctx.newPage()
  current = page
  page.setDefaultTimeout(20000)
  page.on('request', req => {
    if (/^https?:/.test(req.url()) && !req.url().startsWith(url)) stats.external.push(new URL(req.url()).hostname)
  })
  page.on('pageerror', e => errors.push(e.message))
  page.on('response', r => { if(r.status()>=400) errors.push(new URL(r.url()).pathname+' '+r.status()) })
  await page.goto(url)
  await page.locator('.byline').waitFor()
  await idle(page)
  return page
}

async function idle(page) {
  await page.locator('.workspace[inert]').waitFor({state:'hidden',timeout:90000})
}
async function capture(page, label) {
  await idle(page)
  await page.evaluate(()=>document.fonts.ready)
  await page.locator('img').evaluateAll(images => Promise.all(images.map(img=>img.decode())))
  const credit = await page.locator('.byline').innerText()
  assert.equal(credit,'Orchestrated by KITTIPAT TANGITTINUNT')
  const dimensions = await page.evaluate(()=>[document.documentElement.scrollWidth,innerWidth,document.documentElement.scrollHeight,innerHeight])
  stats.views.push([label,...dimensions])
  await page.screenshot({path:file(label+'.png'),animations:'disabled'})
  assert.equal(dimensions[0],dimensions[1], label+' should fit the viewport')
  console.log(mode, label, ...dimensions)
}
async function action(page, name) {
  await page.locator('[data-action="'+name+'"]').click()
  await idle(page)
}
async function pack(page,label) {
  const downloaded = page.waitForEvent('download',{timeout:90000})
  await action(page,'zip')
  const zip = await downloaded
  const dest = file(label+'.zip')
  await zip.saveAs(dest)
  assert.ok(fs.statSync(dest).size > 150000)
  stats.downloads.push([label,fs.statSync(dest).size])
}

try {
  const one = await fresh()
  await capture(one, 'empty')
  assert.equal(await one.locator('svg[role="img"]').count(),0)
  await one.getByRole('button',{name:'เลี้ยงชาเย็น'}).click()
  await one.locator('.support img').waitFor()
  await capture(one,'support')
  await one.getByRole('button',{name:'กลับไปทำงานต่อ'}).click()
  await one.locator('#workbooks').setInputFiles(base+'.xlsx')
  await idle(one)
  await capture(one,'import')
  await one.locator('#preset').setInputFiles(base+'.mapping.json')
  await one.locator('[data-code]').first().waitFor()
  await capture(one,'mapping')
  await action(one,'analysis')
  await capture(one,'analysis')
  await action(one,'analyze')
  await capture(one,'review')
  await action(one,'confirm')
  const report = one.locator('.paper-area img')
  await report.waitFor({timeout:60000})
  await report.evaluate(img => img.decode())
  await capture(one,'report')
  const imgUrl = await report.getAttribute('src')
  // In the isolated test page, collect the ClipboardItem without replacing
  // the operator's system clipboard. Inspect its PNG bytes below.
  await one.evaluate(()=>{
    Object.defineProperty(navigator,'clipboard',{configurable:true,value:{
      write:async items=>{ window.copiedImage = await items[0].getType('image/png') },
    }})
  })
  await one.getByRole('button',{name:'คัดลอกภาพทั้งหน้า'}).click()
  await one.waitForFunction(()=>window.copiedImage?.size>0)
  stats.copyBytes = await one.evaluate(async src=>{
    const copied = new Uint8Array(await window.copiedImage.arrayBuffer())
    const original = new Uint8Array(await (await fetch(src)).arrayBuffer())
    return copied.length === original.length && copied.every((b,i)=>b===original[i]) ? copied.length : 0
  },imgUrl)
  assert.ok(stats.copyBytes>0)
  await one.getByRole('button',{name:'บันทึกภาพแยก'}).click()
  await one.locator('a[aria-label^="PNG "]').first().waitFor()
  await capture(one,'figures')
  for (let i=0;i<3;i++) {
    const wait = one.waitForEvent('download')
    await one.locator('a[aria-label^="PNG "]').nth(i).click()
    const png = await wait
    await png.saveAs(file('figure-'+i+'.png'))
  }
  await one.keyboard.press('Escape')
  await one.getByRole('button',{name:'Excel และ ZIP'}).click()
  const files = one.locator('dialog[open]')
  assert.match(await files.innerText(),/Normalized_Data/)
  assert.equal(await files.getByLabel('เพิ่มรายงาน Excel แบบเดิม').inputValue(),'studio')
  await capture(one,'single-excel')
  const xlsx = one.waitForEvent('download')
  await files.getByRole('link',{name:/ดาวน์โหลด Excel พร้อมภาพ A4/}).click()
  await (await xlsx).saveAs(file('single.xlsx'))
  await pack(one,'single')
  const two = await fresh()
  const other = await two.request.get(new URL(imgUrl,url).href)
  assert.equal(other.status(),404)
  await two.locator('[data-stage=batch]').click()
  await two.locator('#workbooks').setInputFiles([base+'.xlsx',base+'_Day2.xlsx'])
  await two.getByRole('button',{name:'ใช้ชุดเดิมทุกไฟล์'}).click()
  await two.locator('#preset').setInputFiles(base+'.mapping.json')
  await idle(two)
  await action(two,'bulk-analyze')
  await action(two,'accept-bulk')
  await capture(two,'batch-review')
  await action(two,'bulk-confirm')
  await action(two,'accept-bulk')
  await capture(two,'batch-confirm')
  await two.getByRole('button',{name:/ดู ZIP/}).click()
  assert.match(await two.locator('dialog[open]').innerText(),/Traffic_Database\.xlsx/)
  await capture(two,'batch-excel')
  await pack(two,'batch')
  await one.context().close()
  await two.context().close()

  const m = await fresh()
  await m.locator('#workbooks').setInputFiles(twenty)
  await idle(m)
  await m.getByRole('button',{name:'รูปแบบถนน',exact:true}).click()
  const splitArms = selector => m.locator(selector+' [data-arm]').evaluateAll(arms=>
    arms.filter(a=>a.querySelector('rect[fill^="url"]')).map(a=>a.dataset.arm))
  const selectAxis = axis => m.getByRole('button',{name:axis,exact:true}).click()
  await selectAxis('E–W')
  assert.deepEqual(await splitArms('.road-sample'),['E','W'])
  await capture(m,'partial-controls')
  await m.getByLabel('ทางขนาน E ตะวันออก',{exact:true}).uncheck()
  assert.deepEqual(await splitArms('.road-sample'),['W'])
  await selectAxis('N–S')
  assert.deepEqual(await splitArms('.road-sample'),['N','S'])
  await selectAxis('E–W')
  await m.getByRole('button',{name:'ใช้ผังนี้'}).click()
  await action(m,'mapping')
  await m.locator('[data-code]').first().waitFor()
  assert.deepEqual(await splitArms('.road-area'),['E','W'])
  const partial = await m.locator('button[data-code]').evaluateAll(keys=>keys.map(k=>k.dataset.code))
  assert.deepEqual(partial,'NE NS NW NU ES EWF EWM EN EUM SW SN SE SU WN WEF WEM WS WUM'.split(' '))
  await capture(m,'partial-mapping')
  await m.locator('[data-stage=data]').click()
  await idle(m)
  await m.getByRole('button',{name:'รูปแบบถนน',exact:true}).click()
  await selectAxis('ทุกขา')
  assert.deepEqual(await splitArms('.road-sample'),['N','E','S','W'])
  await m.getByRole('button',{name:'ใช้ผังนี้'}).click()
  await action(m,'mapping')
  await m.locator('[data-code]').first().waitFor()
  const codes = await m.locator('button[data-code]').evaluateAll(el=>el.map(x=>x.dataset.code))
  assert.equal(new Set(codes).size,20)
  // Read each rendered path in the arm's coordinate system before SVG rotation.
  const geometry = () => m.locator('.road-area .road').evaluate(svg=>{
    const paths = [...svg.querySelectorAll('[data-key]')].map(g=>{
      const line = g.querySelector('path')
      const origin = line.getPointAtLength(0)
      const tip = line.getPointAtLength(line.getTotalLength())
      return [g.dataset.key, {start:-origin.y, exit:-tip.x}]
    })
    const stripe = svg.querySelector('rect[fill^="url"]')
    const outer = -Number(stripe.getAttribute('y'))
    return {paths:Object.fromEntries(paths),outer,inner:outer-Number(stripe.getAttribute('height'))}
  })
  const standard = await geometry()
  for (const [left,front,main] of [['WN','WEF','WEM'],['NE','NSF','NSM'],['ES','EWF','EWM'],['SW','SNF','SNM']]) {
    const {paths,inner,outer} = standard
    assert.ok(paths[left].start > paths[front].start + 9 && paths[left].exit > outer)
    assert.ok(paths[front].start > outer && paths[main].start < inner)
  }
  const pair = m.getByLabel('คู่ทางเข้าออก')
  for (const [value,code,fromMain,toMain] of [
    ['0','WNM',true,true],['1','WN M→F',true,false],['2','WN F→M',false,true],['3','WNF',false,false],
  ]) {
    await pair.selectOption(value)
    const {paths,inner,outer} = await geometry()
    assert.ok(fromMain ? paths[code].start < inner : paths[code].start > outer)
    assert.ok(toMain ? paths[code].exit < inner : paths[code].exit > outer)
  }
  await pair.selectOption('-1')
  await m.locator('button[data-code="EWM"]').hover()
  await capture(m,'frontage')
  await m.locator('button[data-code="WN"]').hover()
  await capture(m,'left')
  await m.locator('.byline').hover()
  const keys = [...data, ...codes.filter(c=>!data.includes(c))]
  assert.equal(keys.length,20)
  let requests=0
  m.on('request',()=>requests++)
  const samples = await m.evaluate(async () => {
    const keys = Array.from(document.querySelectorAll('button[data-code]'))
    const ms = []
    for(let i=0;i<100;i++) {
      const key = keys[i%keys.length]
      await new Promise(resolve=>requestAnimationFrame(resolve))
      const now = performance.now()
      key.dispatchEvent(new PointerEvent('pointerover',{bubbles:true,pointerType:'mouse'}))
      await new Promise(resolve=>requestAnimationFrame(resolve))
      ms.push(performance.now()-now)
    }
    return ms.sort((a,b)=>a-b)
  })
  stats.hoverP95 = samples[94]
  stats.under100ms = samples.filter(t=>t<=100).length
  const start = performance.now()
  for(const [i,code] of keys.entries()) {
    await m.locator('[data-code="'+code+'"]').click()
    if(i===1) await capture(m,'from-to')
  }
  stats.mappingMs = performance.now()-start
  assert.equal(requests,0)
  await capture(m,'twenty')
  assert.equal(await m.locator('button[data-code].used').count(),20)
  await action(m,'analysis')
  const state = await (await m.request.get(url+'api/state')).json()
  assert.deepEqual(state.items[0].mapping.map(r=>r.movement_code),keys.map(c=>c.slice(0,2)))
  stats.clicks=keys.length
  await m.setViewportSize({width:390,height:844})
  await m.locator('[data-stage=mapping]').click()
  await capture(m,'narrow')
  await m.context().close()

  const dup = await fresh()
  await dup.locator('#workbooks').setInputFiles(base+'.xlsx')
  await idle(dup)
  await action(dup,'mapping')
  for (const code of ['WN','WN','SW','SW']) {
    await dup.locator('[data-code="'+code+'"]').click()
  }
  assert.equal(await dup.locator('.sheet-rows .warn').count(),4)
  assert.equal(await dup.locator('dialog[open]').count(),0)
  await action(dup,'analysis')
  await capture(dup,'duplicates')
  await dup.getByRole('button',{name:'ยืนยันว่าเป็นรถคนละชุด'}).click()
  await action(dup,'analysis')
  await dup.locator('[data-action=analyze]').waitFor()
  let analyzePosts=0
  dup.on('request', r=>{
    if(r.url()===url+'api/action' && r.postDataJSON().op==='analyze') analyzePosts++
  })
  const started = dup.waitForResponse(r=>r.url()===url+'api/action' && r.request().postDataJSON().op==='analyze')
  await dup.locator('[data-action=analyze]').click()
  await started
  await dup.context().setOffline(true)
  const reconnect = dup.getByRole('button',{name:'ตรวจสถานะงาน'})
  await reconnect.waitFor()
  await dup.context().setOffline(false)
  await reconnect.click()
  await idle(dup)
  await dup.locator('[data-stage=review]').click()
  await dup.locator('select[data-period=AM]').selectOption('09:00')
  await dup.locator('select[data-period=PM]').selectOption('16:00')
  await action(dup,'confirm')
  await dup.locator('.paper-area img').waitFor({timeout:60000})
  await idle(dup)
  const recovered = await (await dup.request.get(url+'api/state')).json()
  assert.deepEqual(recovered.items[0].periods,{AM:['09:00','10:00'],PM:['16:00','17:00']})
  assert.equal(analyzePosts,1)
  stats.reconnected=true
  const retired = recovered.items[0].downloads['a4.png']
  await dup.getByRole('button',{name:'ล้างงานและเริ่มใหม่'}).click()
  await dup.getByRole('button',{name:'ล้างงาน',exact:true}).click()
  await idle(dup)
  assert.equal((await dup.request.get(new URL(retired,url).href)).status(),404)
  assert.deepEqual((await (await dup.request.get(url+'api/state')).json()).items,[])
  stats.clearRevoked=true

  const mixed = dup
  await mixed.locator('[data-stage=batch]').click()
  await mixed.locator('#workbooks').setInputFiles([
    {name:'demo.xlsx',mimeType:'application/octet-stream',buffer:fs.readFileSync(base+'.xlsx')},
    {name:'bad.xlsx',mimeType:'application/octet-stream',buffer:Buffer.from('invalid')},
    {name:'held.xlsx',mimeType:'application/octet-stream',buffer:fs.readFileSync(base+'_Day2.xlsx')},
  ])
  await mixed.locator('.queue-row').nth(2).click()
  await mixed.getByRole('button',{name:'พักไฟล์นี้',exact:true}).click()
  await mixed.locator('dialog textarea').fill('ตรวจวันที่')
  await mixed.locator('dialog').getByRole('button',{name:'พักไฟล์นี้'}).click()
  await idle(mixed)
  await mixed.getByRole('button',{name:'ใช้ชุดเดิมทุกไฟล์'}).click()
  await mixed.locator('#preset').setInputFiles(base+'.mapping.json')
  await idle(mixed)
  await action(mixed,'bulk-analyze')
  await action(mixed,'accept-bulk')
  await action(mixed,'bulk-confirm')
  await action(mixed,'accept-bulk')
  await mixed.getByRole('button',{name:/ดู ZIP/}).click()
  await pack(mixed,'mixed')
  await capture(mixed,'mixed')
  assert.match(await mixed.locator('dialog').innerText(),/ไม่รวมรายงานอีก 2 ไฟล์/)
  await mixed.context().close()
  assert.deepEqual(errors,[])
  assert.deepEqual(stats.external,[])
  assert.ok(stats.under100ms>=95)
} catch(err) {
  if (current && !current.isClosed()) {
    console.error((await current.locator('body').innerText()).slice(-1000))
    await current.screenshot({path:file('error.png')})
  }
  throw err
} finally {
  fs.writeFileSync(file('checks.json'),JSON.stringify(stats,null,2))
  console.log(JSON.stringify(stats))
  await browser.close()
}
