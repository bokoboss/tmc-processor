import { useEffect, useState } from 'react'
import { Archive, Copy, Download, FileSpreadsheet, FileText, Image, Images, Maximize2, RefreshCw, Sunrise, Sunset } from 'lucide-react'
import { download } from './api.ts'
import { codes, number, optionsMatch, packageStatus, timeRange, zipMatches } from './model.ts'
import type { Options, ZipMode } from './model.ts'
import { Alert, Cancel, Choice, Dialog, Header, LinkRow, Meta, Page, Panel, Previous, SaveButton } from './ui.tsx'
import { ProjectButton } from './Data.tsx'
import { useStudio } from './workspace.tsx'

const figures = [
  ['flow.png','ผังปริมาณจราจร'],['hourly.png','กราฟปริมาณจราจรรายชั่วโมง'],['vehicles.png','กราฟสัดส่วนยานพาหนะ'],
]
function Controls() {
  const { options, setOptions } = useStudio()
  const [chart, table] = ['splitDiagram','splitTable'] as const
  return <div className="options">
    <label className="check"><input type="checkbox" checked={!!options.hideZero}
      onChange={e=>setOptions({...options,hideZero:e.target.checked})}/>ซ่อนประเภทรถยอดศูนย์ทั้งวัน</label>
    <h3>ทางหลักและทางขนาน</h3>
    {[chart,table].map((key,i)=><div className="row" key={key}>
      <span>{i?'ตาราง':'แผนภาพ'}</span>
      <Choice label={i?'แยกหรือรวมตาราง':'แยกหรือรวมแผนภาพ'} options={[[ 'split','แยก' ],['merge','รวม']]}
        value={options[key]?'split':'merge'} onChange={v=>setOptions({...options,[key]:v==='split'})}/>
    </div>)}
    <div className="row"><span>ช่วงเวลา</span>
      <Choice label="ช่วงรายงาน" value={options.period} options={[[ 'all','ทั้งวัน' ],['AM','เช้า'],['PM','เย็น']]}
        onChange={period=>setOptions({...options,period})}/>
    </div>
  </div>
}
function CopyButton({url,label}: {url:string;label:string}) {
  const [status,setStatus] = useState('')
  async function copy() {
    try {
      const response = await fetch(url, {cache:'no-store'})
      if (!response.ok) throw new Error()
      const png = await response.blob()
      await navigator.clipboard.write([new ClipboardItem({'image/png':png})])
      setStatus('คัดลอกแล้ว วางใน Word ได้เลย')
    } catch {
      setStatus('เบราว์เซอร์ไม่ให้คัดลอก ใช้ปุ่ม PNG เพื่อบันทึกภาพ')
    }
  }
  return <><button className="solid copy" onClick={copy}><Copy/>{label}</button>
    {status&&<small role="status">{status}</small>}</>
}
export function ExportPage() {
  const {state,item,options,open,action,go,dirty,stage} = useStudio()
  const ready = item.confirmed && !dirty && optionsMatch(options,item.reportOptions) && !!item.downloads['a4.png']
  const make = (settings: Options) => action('report',{ options:settings },item.id,'กำลังจัดหน้ารายงาน A4')
  useEffect(()=>{
    if (!ready && item.confirmed && !dirty && stage==='export' && !item.error) void make(options)
  },[item.id,options,item.confirmed,JSON.stringify(item.setup)])
  const links = item.downloads
  const url = links['a4.png']
  const combined = item.mapping.some(r=>r.include_in_report && (r.from_stream==='combined'||r.to_stream==='combined'))
  return <>
    <Header><ProjectButton/><SaveButton/></Header>
    <Page layout="export">
      <section className="paper panel">
        <div className="paper-tools">
          <h2><FileText/>รายงานแบบ A</h2><Meta>A4 แนวนอน · 1 หน้า</Meta>
          <button className="outline" onClick={()=>open('figures')} disabled={!ready}><Images/>บันทึกภาพแยก</button>
          <button className="plain" onClick={()=>open('zoom')} disabled={!ready}><Maximize2/>ขยาย</button>
        </div>
        {ready ? <div className="paper-area"><img src={url} alt="ตัวอย่างรายงานปริมาณจราจร A4 แนวนอน"/></div> :
          <div className="empty"><button className="solid" data-action="report" onClick={()=>make(options)}>
            <RefreshCw/>สร้างรายงาน A4</button></div>}
      </section>
      <Panel title="รายงานสำหรับ Word" foot={<>
        <Previous to={state.batch?'batch':'review'} label={state.batch?'คิวไฟล์':'ตรวจผล'}/>
        <button className="outline" onClick={()=>open('zip')}><Download/>Excel และ ZIP</button>
      </>}>
        <div className="report-settings scroll">
          <Controls/>
          {combined && (options.splitTable||options.splitDiagram) && <Alert>บางชีตมีเฉพาะยอดรวม M+F จึงแยกเฉพาะชีตที่นับแยกไว้</Alert>}
          <div className="confirmed">
            <div className="row"><h3>Peak ที่ยืนยัน</h3><button className="plain" onClick={()=>go('review')}>แก้ไข</button></div>
            {codes.map(k=><div key={k} className="row"><b>{k==='AM'?<Sunrise/>:<Sunset/>}{timeRange(item.periods[k])}</b>
              <small>{number(item.peaks.find(p=>p.period===k)?.pcu,2)} PCU/ชม.</small></div>)}
          </div>
          {ready?<div className="copy-group">
            <CopyButton url={url} label="คัดลอกภาพทั้งหน้า"/>
            <div className="grid2">
              <a className="outline" href={url} download><Image/>PNG</a>
              <a className="outline" href={links['report.pdf']} download><FileText/>PDF</a>
            </div>
          </div>:<Meta>สร้างรายงานตามตัวเลือกนี้เพื่อดาวน์โหลด</Meta>}
        </div>
      </Panel>
    </Page>
  </>
}
export function Pieces() {
  const { item, options, modal } = useStudio()
  const [index,setIndex] = useState(0)
  const [zoom,setZoom] = useState(100)
  const [ready,setReady] = useState('')
  const [failed,setFailed] = useState(false)
  const links = item.downloads
  if (modal==='zoom') return <Dialog title="รายงาน A4 แนวนอน" wide="extra"
    foot={<><label className="row">ขนาด {zoom}%<input type="range" min="70" max="250" value={zoom} onChange={e=>setZoom(+e.target.value)}/></label>
      <a href={links['a4.png']} className="outline" download><Download/>PNG</a><Cancel label="ปิด"/></>}>
    <img className="zoom-page" style={{width:zoom+'%'}} src={links['a4.png']} alt="รายงาน A4 เต็มหน้า"/>
  </Dialog>
  return <Dialog title="บันทึกภาพแยก" wide="extra">
    <div className="pieces">
      <div>
        {ready!==figures[index][0]&&<small role="status">{failed?'เปิดตัวอย่างไม่ได้ ลองดาวน์โหลด PNG':'กำลังเปิดภาพ…'}</small>}
        <img key={index} src={links[figures[index][0]]} alt={figures[index][1]}
          onLoad={()=>setReady(figures[index][0])} onError={()=>setFailed(true)}/>
      </div>
      <div className="form-stack">
        {figures.map(([name,label],i)=><div key={name} className="row">
          <button aria-pressed={index===i} onClick={()=>{setIndex(i);setFailed(false)}}><b>{label}</b>
            <small>{i===0?(options.splitDiagram?'แยก M/F':'รวม M/F'):i===1?'ปริมาณตามช่วงเวลา':'ร้อยละของจำนวนคัน'}</small>
          </button>
          <a className="outline" href={links[name]} download aria-label={'PNG '+label}><Download/>PNG</a>
        </div>)}
        <CopyButton key={index} url={links[figures[index][0]]} label="คัดลอกภาพที่เลือก"/>
      </div>
    </div>
  </Dialog>
}
export function ZipDialog() {
  const {state,item,action,options,open} = useStudio()
  const [mode,setMode] = useState<ZipMode>(state.zipMode || 'studio')
  const [problem, setProblem] = useState('')
  const { eligible, successful, waiting, omitted } = packageStatus(state.items)
  const allowSafe = eligible.every(i=>i.scheme==='from_to')
  const retry = eligible.some(i=>i.exportError)
  const matching = zipMatches(state,options,mode)
  async function legacy(kind:'safe'|'standard') {
    setProblem('')
    const result = await action('legacy',{mode:kind},item.id,'กำลังสร้าง Excel')
    const current = result?.items.find(i=>i.id===item.id)
    if (current && !current.error && !result?.error && current.downloads[kind]) download(current.downloads[kind])
    else setProblem(current?.error || 'สร้าง Excel ไม่สำเร็จ')
  }
  async function pack() {
    setProblem('')
    const result = await action('zip',{options, ...(mode==='studio'?{}:{mode})},
      state.batch?'*':item.id,'กำลังจัดชุด ZIP')
    if (result?.zip && zipMatches(result,options,mode)) {
      download(result.zip)
      if (!state.batch || !packageStatus(result.items).omitted.length) open(null)
    } else setProblem('สร้าง ZIP ไม่สำเร็จ โปรดตรวจรายการไฟล์')
  }
  return <Dialog title={state.batch?'ส่งออกหลายไฟล์':'Excel และ ZIP'} wide="large" foot={<><Cancel label="ปิด"/>
    <button className="solid" data-action="zip" disabled={!eligible.length || !!waiting.length} onClick={pack}>
      <Archive/>{retry?'ลองสร้าง ZIP อีกครั้ง':'สร้าง ZIP'} · {eligible.length} ไฟล์</button></>}>
    <div className="form-stack">
      {problem && <Alert>{problem}</Alert>}
      {!state.batch && optionsMatch(options,item.reportOptions) && item.downloads['report.xlsx'] &&
        <a className="outline excel" href={item.downloads['report.xlsx']} download><FileSpreadsheet/>ดาวน์โหลด Excel พร้อมภาพ A4 และฐานข้อมูลราย 15 นาที</a>}
      {!state.batch && <div className="grid2">
        <LinkRow title="Standard" hint="Excel เทมเพลตเดิม" icon={<FileSpreadsheet/>} onClick={()=>legacy('standard')}/>
        {allowSafe && <LinkRow title="Safe PNG" hint="Excel พร้อมภาพ" icon={<Image/>} onClick={()=>legacy('safe')}/>}
      </div>}
      {item.legacyNotice && <Alert>{item.legacyNotice}</Alert>}
      {!state.batch && item.legacyMode && <Meta>ไฟล์ Excel เดิมที่สร้างล่าสุด · {item.legacyMode}</Meta>}
      {state.batch && <><Controls/>
        {!!waiting.length && <Alert>มี {waiting.length} ไฟล์รอตรวจ โปรดยืนยัน Peak หรือพักไฟล์ก่อนสร้าง ZIP</Alert>}
        {matching && !!omitted.length && <Alert>
          ดาวน์โหลด ZIP เฉพาะ {successful.length} ไฟล์ที่สำเร็จ ไม่รวมรายงานอีก {omitted.length} ไฟล์
          <ul>{omitted.map(i=><li key={i.id}>{i.filename} · {i.excluded || i.error || 'รอยืนยัน'}</li>)}</ul>
        </Alert>}
        <table><thead><tr><th>ไฟล์</th><th>รายการใน ZIP</th></tr></thead><tbody>
          {state.items.map(i=><tr key={i.id}><td>{i.filename}</td>
            <td>{i.excluded?'พัก · '+i.excluded:i.error?i.error:i.confirmed?
              matching?'สำเร็จ':'ยืนยันแล้ว':'รอยืนยัน'}</td></tr>)}
        </tbody></table></>}
      <h3>ชุด ZIP พร้อมรายงาน A4</h3>
      <p>รวม Excel, PDF, ภาพทั้งหน้า และภาพแยก 3 ภาพ เฉพาะงานที่ยืนยันแล้ว ไม่แนบไฟล์ต้นฉบับ</p>
      <Meta>{state.batch
        ? 'Traffic_Database.xlsx รวมข้อมูลเต็มวันของทุกไฟล์ที่ส่งออกสำเร็จ แยกตามไฟล์และชีตต้นทาง'
        : 'ชีต Normalized_Data เก็บข้อมูลทั้งวันแยกตามชีตและประเภทรถ แม้เลือกดูเฉพาะช่วงเร่งด่วน'}</Meta>
      <label className="field">เพิ่มรายงาน Excel แบบเดิม
        <select value={mode} onChange={e=>setMode(e.target.value as typeof mode)}>
          <option value="studio">ไม่เพิ่ม</option><option value="standard">Standard</option>
          {allowSafe && <option value="safe">Safe PNG</option>}
        </select>
      </label>
      {state.zip && matching &&
        <a className="outline" href={state.zip} download><Archive/>ดาวน์โหลด ZIP ล่าสุดอีกครั้ง</a>}
    </div>
  </Dialog>
}
