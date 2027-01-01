import { useState } from 'react'
import { Archive, ArrowRight, CheckCheck, ChevronRight, CircleAlert, CircleCheck, Clock, FilePlus2,
  FolderOpen, Pause, Play, RotateCcw, Settings2, TriangleAlert } from 'lucide-react'
import { clean, attention, packageStatus, readable, textValue, timeRange, validItem } from './model.ts'
import type { Item } from './model.ts'
import { Cancel, Choice, Dialog, Header, Page, Panel, Alert, Meta } from './ui.tsx'
import { ProjectButton, VehiclePicker } from './Data.tsx'
import { PeakFields, selectedPeaks, validPeriods } from './Analysis.tsx'
import { useStudio } from './workspace.tsx'

export const batchLabel = (item: Item) => {
  if (item.excluded) return 'พักไว้'
  if (!readable(item)) return 'อ่านไม่สำเร็จ'
  if (item.error) return 'ตรวจข้อผิดพลาด'
  if (item.confirmed) return 'ยืนยันแล้ว'
  if (item.issues.length) return 'ตรวจการจับคู่'
  if (!item.analyzed) return 'รอวิเคราะห์'
  return attention(item) ? 'มีคำเตือน' : 'รอยืนยัน'
}
const pendingItem = (i: Item) => !i.excluded && (!i.confirmed || !!i.error)
export function BatchState({item}: {item: Item}) {
  const label = batchLabel(item)
  const warn = !item.excluded && (item.error || (!item.confirmed && attention(item)))
  return <span className={'state-label '+(warn?'amber':'')}>
    {item.excluded?<Pause/> : item.error?<CircleAlert/>:warn?<TriangleAlert/>:item.confirmed?<CircleCheck/>:<Clock/>}{label}
  </span>
}

function QueueItem({item}: {item: Item}) {
  const {go,action,open,navigate,choosePreset} = useStudio()
  const [periods,change] = useState(selectedPeaks(item) || {})
  const warning = item.qc?.find(q=>/warn|err/i.test(q.severity))
  const review = item.analyzed && !item.confirmed && !item.excluded
  async function approve() {
    const response = await action('confirm',{periods},item.id,'กำลังยืนยัน Peak')
    if (!response || response.error) return
    const ready = response.items.find(i=>pendingItem(i)&&i.analyzed)
    const next = response.items.find(pendingItem)
    navigate('batch',ready || next || response.items.find(i=>i.id===item.id))
  }
  return <Panel title={<span className="truncate" title={item.filename}>{item.filename}</span>} tools={<BatchState item={item}/>}
    foot={item.excluded?<button className="solid" onClick={()=>action('exclude',{reason:''})}><RotateCcw/>นำกลับมาทำต่อ</button> : <>
      <button className="plain" onClick={()=>open('exclude')}><Pause/>พักไฟล์นี้</button>
      {item.confirmed ? <button className="solid" onClick={()=>go('export')}>ดูรายงาน<ArrowRight/></button> :
       review ? <button className="solid" data-action="confirm" disabled={!validPeriods(item,periods)} onClick={approve}>ยืนยันไฟล์นี้<ArrowRight/></button> :
       readable(item) && <button className="solid" onClick={()=>go(item.issues.length?'mapping':'analysis')}>
         {item.issues.length?'จับคู่ไฟล์นี้':'วิเคราะห์ไฟล์นี้'}<ArrowRight/></button>}
    </>}>
    <div className="queue-detail scroll">
      {item.excluded && <Alert tone="info">เหตุผลที่พักไว้ · {item.excluded}</Alert>}
      {item.error && <Alert>{item.error}</Alert>}
      {validItem(item) && <>
        {!!item.warnings.length && <Alert>{item.warnings[0]}</Alert>}
        {!!item.issues.length && <Alert>{item.issues[0]}</Alert>}
        {warning && <Alert>{warning.message}</Alert>}
        {review && <>
          {!attention(item) && <Alert tone="info">ตรวจคุณภาพแล้ว ไม่มีคำเตือนหรือข้อผิดพลาด</Alert>}
          <PeakFields item={item} periods={periods} change={change}/>
          <Meta><ArrowRight/>ยืนยันแล้วไปไฟล์ถัดไปเอง</Meta>
        </>}
        {item.confirmed && <Alert tone="info">ยืนยัน {timeRange(item.periods.AM)} และ {timeRange(item.periods.PM)} แล้ว</Alert>}
        {!item.analyzed && <div className="form-stack"><b>{item.sheets.length} ชีต · {item.scheme==='from_to'?'V1':'V2'}</b>
          <button className="outline" onClick={()=>choosePreset(false)}><FolderOpen/>ใช้ชุดจับคู่เฉพาะไฟล์นี้</button></div>}
        <div className="row wrap">
          <button className="plain" onClick={()=>go('data')}>ข้อมูลและวันที่</button>
          <button className="plain" onClick={()=>go('mapping')}>จับคู่</button>
          {item.analyzed && <><button className="plain" onClick={()=>open('qc')}>ดูผล QC</button>
            <button className="plain" onClick={()=>go('review')}>ตรวจ Peak</button></>}
        </div>
      </>}
    </div>
  </Panel>
}

export function BatchPage() {
  const {state, item, go, files, choosePreset, open, navigate, action, pending} = useStudio()
  const [filter,setFilter] = useState<'pending'|'all'>('all')
  const [dialog,setDialog] = useState<'confirm'|'analyze'|null>(null)
  const {items} = state
  const todo = items.filter(pendingItem)
  const {successful,eligible} = packageStatus(items)
  const count = successful.length
  const group = items.filter(clean)
  const analyzable = items.filter(i=>validItem(i)&&!i.issues.length)
  const visible = filter==='pending'?todo:items
  async function run() {
    setDialog(null)
    const result = await action(dialog==='confirm'?'confirm':'analyze',{},'*',
      dialog==='confirm'?'กำลังยืนยันไฟล์ปกติ':'กำลังวิเคราะห์หลายไฟล์')
    if (result) {
      const target = result.items.find(i=>pendingItem(i)&&i.analyzed) || result.items.find(pendingItem)
      navigate('batch',target || result.items[0])
      if (!target) setFilter('all')
    }
  }
  return <>
    <Header>
      <button className="plain" onClick={()=>files.current?.click()}><FilePlus2/>เปลี่ยนชุดไฟล์</button>
      {validItem(item) && <ProjectButton/>}
      <VehiclePicker all/>
      <button className="outline" onClick={()=>choosePreset(true)}><FolderOpen/>ใช้ชุดเดิมทุกไฟล์</button>
      {group.length>0 && <button className="solid" data-action="bulk-confirm"
        onClick={()=>setDialog('confirm')}><CheckCheck/>ยืนยันไฟล์ปกติ {group.length} ไฟล์</button>}
    </Header>
    <Page layout="batch">
      <Panel title="คิวตรวจผล" tools={<Choice label="ชุดไฟล์" value={filter}
        options={[[ 'pending','รอตรวจ '+todo.length ],['all','ทุกไฟล์ '+items.length]]}
        onChange={v=>{setFilter(v);if (v==='pending' && !pendingItem(item) && todo.length) navigate('batch',todo[0])}}/>}
        foot={<>
          <button className="outline" data-action="bulk-analyze" disabled={!analyzable.length||!!pending}
            onClick={()=>setDialog('analyze')}><Play/>วิเคราะห์ทั้งชุด</button>
          <button className="solid" disabled={!eligible.length} onClick={()=>open('zip')}><Archive/>ดู ZIP · {eligible.length} ไฟล์</button>
        </>}>
        <div className="stats"><div>ผ่านแล้ว<b>{count}<small>ไฟล์</small></b></div>
          <div>ต้องตรวจ<b>{todo.length}<small>ไฟล์</small></b></div>
          <div>พักไว้<b>{items.filter(i=>i.excluded).length}<small>ไฟล์</small></b></div></div>
        <div className="queue scroll">
          {visible.map((i,n)=><button key={i.id} className="queue-row" aria-pressed={item.id===i.id} onClick={()=>go('batch',i)}>
            <span className="badge">{String(n+1).padStart(2,'0')}</span>
            <span className="truncate"><b>{i.filename}</b><small>{textValue(i.setup?.survey_date)}</small></span>
            <BatchState item={i}/><ChevronRight/>
          </button>)}
          {!visible.length && <div className="empty"><p>ไม่มีไฟล์รอตรวจ</p>
            <button className="outline" onClick={()=>setFilter('all')}>ดูทุกไฟล์</button></div>}
        </div>
      </Panel>
      <QueueItem key={item.id+'-'+state.revision} item={item}/>
    </Page>
    {dialog && <Dialog title={dialog==='confirm'?'ยืนยัน Peak จากชั่วโมงแนะนำ':'วิเคราะห์ทั้งชุด'}
      close={()=>setDialog(null)} foot={<>
        <button className="plain" onClick={()=>setDialog(null)}>ยกเลิก</button>
        <button className="solid" data-action="accept-bulk" onClick={run}>{dialog==='confirm'?'ยืนยัน Peak ทั้งคู่':'เริ่มวิเคราะห์'}</button>
      </>}>
      <div className="form-stack">
        {dialog==='confirm'?<>
          <p>เฉพาะไฟล์ที่ไม่มีข้อผิดพลาดหรือคำเตือน ตรวจเวลาทั้งสองช่วงก่อนยืนยัน</p>
          {group.map(i=><div className="row" key={i.id}><b className="truncate">{i.filename}</b>
            <span>{timeRange(i.suggested.AM)} · {timeRange(i.suggested.PM)}</span></div>)}
        </>:<>
          <p>ใช้การจับคู่ ค่า PCE และช่วงค้นหาของแต่ละไฟล์ ข้ามไฟล์ที่พักไว้และไฟล์ที่อ่านไม่ได้</p>
          {count>0 && <Alert>ไฟล์ที่เคยยืนยันแล้วจะต้องยืนยัน Peak ใหม่เมื่อวิเคราะห์ซ้ำ</Alert>}
          <Meta><Settings2/>พร้อมวิเคราะห์ {analyzable.length} ไฟล์</Meta>
        </>}
      </div>
    </Dialog>}
  </>
}
export function Exclude() {
  const [reason,setReason] = useState('')
  const {item,open,action,navigate} = useStudio()
  async function exclude() {
    const result = await action('exclude',{reason:reason.trim()})
    if (!result || result.error) return
    open(null)
    navigate('batch',result.items.find(pendingItem))
  }
  return <Dialog title="พักไฟล์" foot={<><Cancel/>
    <button className="solid" onClick={exclude} disabled={!reason.trim()}>พักไฟล์นี้</button></>}>
    <div className="form-stack"><b>{item.filename}</b>
      <label className="field">เหตุผลที่พักไว้<textarea rows={3} maxLength={500} value={reason} onChange={e=>setReason(e.target.value)}/></label>
      <p>ไฟล์นี้จะไม่สร้างรายงานใน ZIP และยังนำกลับมาทำต่อได้</p>
    </div>
  </Dialog>
}
