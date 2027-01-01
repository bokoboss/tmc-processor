import {chromium} from '../studio-web/node_modules/playwright/index.mjs'
import {mkdirSync,writeFileSync,readdirSync,readFileSync} from 'node:fs'
import assert from 'node:assert/strict'

const mode = process.argv[2] || 'demo'
assert(['reference','reference-five','matrix','demo','v2','five-v2','batch','mixed','isolation','five','batch-five'].includes(mode))
const real = mode==='reference' || mode==='reference-five' || mode==='matrix'
const v2 = mode==='v2' || mode==='five-v2'
const five = ['five','five-v2','reference-five'].includes(mode)
const out = 'outputs/browser-check/'+mode+'/'
mkdirSync(out,{recursive:true})
const browser = await chromium.launch({executablePath:process.env.CHROMIUM})
const context = await browser.newContext({viewport:{width:1550,height:950},serviceWorkers:'block'})
const page = await context.newPage()
const origin = process.env.TMC_PAGES==='1' ? 'https://tmc-studio-clw.pages.dev/' : 'http://127.0.0.1:8795/'
assert(!real || origin.startsWith('http://127.0.0.1:'))
const capture = async name => {
  if(mode==='demo' && process.env.TMC_SCREENSHOTS==='1') {
    await page.evaluate(()=>document.fonts.ready.then(()=>true))
    await page.screenshot({path:'docs/figures/studio-'+name+'.png',animations:'disabled'})
  }
}
let offline = false, blocked = 0
const assets=new Set()
await context.routeWebSocket('**/*',socket=>{blocked++;socket.close()})
await context.route('**/*',route=>{
  if (!offline && route.request().url().startsWith(origin) && route.request().method()==='GET') {
    assets.add(route.request().url().slice(origin.length))
    return route.continue()
  }
  blocked++
  return route.abort()
})
page.on('console',m=>{if(!real && ['error','warning'].includes(m.type())) console.log(m.text().slice(-1300))})
page.on('pageerror',e=>console.log(real?'page error':e.message))
await context.addInitScript(()=>{
  window.Worker = class extends Worker {
    constructor(...args) {
      super(...args)
      this.addEventListener('message',e=>{
        if(e.data.result?.items) window.snapshot = structuredClone(e.data.result)
      })
    }
  }
})
let start = Date.now()
function time(label) {console.log(label,Date.now()-start);start=Date.now()}
const action = key=>page.locator('[data-action="'+key+'"]').click()
async function chooseFive(batch) {
  await page.getByRole('button',{name:/ประเภทรถที่สำรวจ/}).click()
  const dialog=page.getByRole('dialog',{name:'ประเภทรถที่สำรวจ'})
  await dialog.getByText('ล้างทั้งหมด').click()
  assert(await dialog.locator('button.solid').isDisabled())
  for(let i=0;i<5;i++) await dialog.getByRole('checkbox').nth(i).check()
  await dialog.getByText(batch?'ใช้ทั้งชุด · 5 ประเภท':'ใช้การเลือก · 5 ประเภท').click()
  await dialog.waitFor({state:'hidden'})
}
const idle = async()=>{
  await page.locator('.workspace:not([inert])').waitFor()
  if(await page.locator('.toast.error,.overlay[role=alert]').count()) throw Error('workspace error')
}
page.setDefaultTimeout(150000)
try {
  await page.goto(origin)
  await page.waitForFunction(()=>window.snapshot || document.querySelector('[role=alert]'))
  await idle()
  time('boot')
  console.log('startup GET paths',assets.size)
  if(mode!=='isolation') {
    offline=true
    await context.setOffline(true)
  }
  const base='samples/demo/DEMO_TMC1_FourLeg'
  const file=real?'samples/raw/'+readdirSync('samples/raw').find(n=>n.includes('กบินทร์บุรี')&&n.endsWith('.xlsx')):base+'.xlsx'
  const preset=real?'outputs/browser-check/reference/preset.json':base+(v2?'_approach_v2':'')+'.mapping.json'
  if(mode==='isolation') {
    const other=await context.newPage()
    await other.goto(origin)
    await other.waitForFunction(()=>window.snapshot?.items.length===0)
    // Leave networking enabled but reject any HTTP request after startup.
    offline=true
    const load=async (tab,source)=>{
      await tab.setInputFiles('#workbooks',{name:'same.xlsx',mimeType:'application/octet-stream',
        buffer:readFileSync(source)})
      await tab.waitForFunction(()=>window.snapshot.items[0]?.sheets.length)
      await tab.setInputFiles('#preset',preset)
      await tab.locator('[data-action=analysis]').click()
      await tab.locator('[data-action=analyze]').click()
      await tab.waitForFunction(()=>window.snapshot.items[0].analyzed)
      return tab.evaluate(()=>window.snapshot.items[0].total)
    }
    const [a,b]=await Promise.all([load(page,file),load(other,base+'_Day2.xlsx')])
    assert.notDeepEqual(a,b)
    offline=false
    await page.reload()
    await page.waitForFunction(()=>window.snapshot?.items.length===0)
    assert.deepEqual(await other.evaluate(()=>window.snapshot.items[0].total),b)
    time('two tabs + reload')
  } else if(mode==='batch' || mode==='mixed' || mode==='batch-five') {
    await page.locator('[data-stage=batch]').click()
    if(mode==='mixed') {
      const upload=(name,buffer)=>({name,mimeType:'application/octet-stream',buffer})
      await page.setInputFiles('#workbooks',[
        upload('test.xlsx',readFileSync(file)),upload('test.xlsx',readFileSync(base+'_Day2.xlsx')),
        upload('hold.xlsx',readFileSync(file)),upload('broken.xlsx',Buffer.from('invalid')),
      ])
      await idle()
      await page.locator('.queue-row').filter({hasText:'hold.xlsx'}).click()
      await page.getByText('พักไฟล์นี้',{exact:true}).click()
      await page.locator('dialog textarea').fill('test')
      await page.locator('dialog').getByText('พักไฟล์นี้',{exact:true}).click()
    } else await page.setInputFiles('#workbooks',[file,base+'_Day2.xlsx'])
    await idle()
    await page.getByText('ใช้ชุดเดิมทุกไฟล์').click()
    await page.setInputFiles('#preset',preset)
    await idle()
    time('batch import + restore')
    if(mode==='batch-five') await chooseFive(true)
    await action('bulk-analyze')
    await action('accept-bulk')
    await idle()
    time('batch analyze')
    if(mode==='batch-five') assert(await page.evaluate(()=>window.snapshot.items.every(i=>i.vehicles.length===5)))
    for(let i=0;i<2;i++) {
      await action('confirm')
      await idle()
    }
    await page.getByText(/ดู ZIP/).click()
    if(mode==='mixed') await page.locator('dialog select').selectOption('standard')
    const [download]=await Promise.all([page.waitForEvent('download'),action('zip')])
    await download.saveAs(out+'batch.zip')
    time('batch confirm + zip')
  } else {
    if(five) await chooseFive(false)
    await page.setInputFiles('#workbooks',file)
    await idle()
    time('import')
    if(mode==='demo') {
      await page.getByText('ดูข้อมูลดิบ').click()
      await page.locator('dialog tbody tr').first().waitFor()
      await page.keyboard.press('Escape')
    }
    await page.setInputFiles('#preset',preset)
    await idle()
    time('restore')
    await capture('mapping')
    await action('analysis')
    await action('analyze')
    await idle()
    time('analyze')
    await capture('review')
    assert(await page.locator('[data-stage=export]').isDisabled())
    await action('confirm')
    await page.waitForFunction(()=>window.snapshot.items[0]?.downloads['report.xlsx'] || document.querySelector('[role=alert]'))
    await idle()
    time('confirm + report')
    await page.locator('.paper-area img').evaluate(img=>img.decode())
    await capture('export')
    const state=await page.evaluate(()=>window.snapshot.items[0])
    writeFileSync(out+'state.json',JSON.stringify(state))
    assert(state.confirmed)
    if(five) {
      assert.equal(state.vehicles.length,5)
      if(!real) assert.equal(state.total.count,21605)
      assert(state.warnings.some(w=>w.includes('นอกขอบเขต')))
    }
    async function save(name, locator) {
      const [d]=await Promise.all([page.waitForEvent('download'),locator.click()])
      assert(d.suggestedFilename().endsWith(name))
      await d.saveAs(out+name)
    }
    await save('a4.png',page.locator('.copy-group a').first())
    await save('report.pdf',page.locator('.copy-group a').last())
    await page.getByText('บันทึกภาพแยก',{exact:true}).click()
    for (const [i,name] of ['flow.png','hourly.png','vehicles.png'].entries())
      await save(name,page.locator('.pieces a').nth(i))
    await page.keyboard.press('Escape')
    await page.getByText('Excel และ ZIP',{exact:true}).click()
    await save('report.xlsx',page.locator('a.excel'))
    time('downloads')
    if(mode==='matrix') {
      for(const [label,value,tag] of [
        ['แยกหรือรวมแผนภาพ','รวม','01'],
        ['แยกหรือรวมตาราง','รวม','00'],
        ['แยกหรือรวมแผนภาพ','แยก','10'],
        ['ช่วงรายงาน','เช้า','am'],
        ['ช่วงรายงาน','เย็น','pm'],
      ]) {
        await page.keyboard.press('Escape')
        const rev=await page.evaluate(()=>window.snapshot.revision)
        await page.getByRole('group',{name:label}).getByText(value,{exact:true}).click()
        await page.waitForFunction(r=>window.snapshot.revision>r,rev)
        await idle()
        await page.getByText('Excel และ ZIP',{exact:true}).click()
        const [d]=await Promise.all([page.waitForEvent('download'),page.locator('a.excel').click()])
        await d.saveAs(out+tag+'.xlsx')
        time(tag)
      }
    } else {
      await save('standard.xlsx',page.getByText('Standard',{exact:true}).first())
      time('standard')
      if(!v2) {
        await save('safe.xlsx',page.getByText('Safe PNG',{exact:true}).first())
        time('safe')
      } else {
        assert.equal(await page.getByText('Safe PNG',{exact:true}).count(),0)
      }
      if(mode==='demo') {
        await page.keyboard.press('Escape')
        await page.locator('[data-stage=analysis]').click()
        await page.getByText('ค่าตัวคูณรถยนต์นั่ง (PCE)',{exact:true}).click()
        await page.locator('.pce-grid input').first().fill('1.234')
        await page.getByText('ใช้ค่าเหล่านี้').click()
        await page.locator('[data-stage=data]').click()
        await idle()
        const edited=await page.evaluate(()=>window.snapshot.items[0])
        assert(!edited.confirmed && !edited.analyzed && !Object.keys(edited.downloads).length)
        await page.getByLabel('ล้างงานและเริ่มใหม่',{exact:true}).click()
        await page.locator('dialog').getByText('ล้างงาน',{exact:true}).click()
        await idle()
        assert.equal(await page.evaluate(()=>window.snapshot.items.length),0)
        time('invalidate and clear')
      }
    }
  }
} catch(e) {
  if (!real) console.log((await page.locator('body').innerText()).slice(-550))
  throw e
} finally {
  console.log('blocked requests',blocked)
  await browser.close()
  assert.equal(blocked,0)
}
