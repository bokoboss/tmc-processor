import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import {
  ArrowLeft, ArrowRight, ChevronRight, CircleAlert, Cloud, Coffee, Files, LoaderCircle,
  MapPin, Monitor, RefreshCw, Route, Save, Trash2, X,
} from 'lucide-react'
import { readable, textValue } from './model.ts'
import type { Stage, Stream } from './model.ts'
import { useStudio } from './workspace.tsx'

type Children = { children?: ReactNode }
const steps: [Stage,string][] = [
  ['data','นำเข้า'],['mapping','จับคู่'],['analysis','วิเคราะห์'],['review','ตรวจผล'],['export','ส่งออก'],
]
const titles: Record<Stage,string> = {
  data:'นำเข้าข้อมูล', mapping:'จับคู่ทิศทาง', analysis:'วิเคราะห์ข้อมูล',
  review:'ตรวจผลและยืนยัน Peak', export:'ส่งออกรายงาน', batch:'ตรวจงานหลายไฟล์',
}

export function Nav() {
  const { state, stage, open, go, item, dirty, switchMode, modal } = useStudio()
  const enabled: Record<Stage,boolean> = {
    data:true, mapping:readable(item) && !item.excluded, analysis:readable(item) && !item.excluded,
    review:!!item?.analyzed && !item.excluded, export:!!item?.confirmed && !item.excluded, batch:true,
  }
  function openBatch() {
    if (state.batch) void go('batch')
    else { switchMode(true); void go('data') }
  }
  return <aside className="top">
    <div className="bar">
      <nav aria-label="ขั้นตอนการทำงาน">
        {steps.map(([key,label],i) => <button key={key} onClick={() => go(key)} data-stage={key}
          disabled={!enabled[key]} aria-current={stage === key ? 'step' : undefined}>
          <b>{i+1}</b>{label}
        </button>)}
        <button onClick={openBatch} data-stage="batch" aria-current={stage === 'batch' ? 'step' : undefined}>
          <Files/>หลายไฟล์
        </button>
      </nav>
      <span lang="en" className="byline">Orchestrated by <strong>KITTIPAT TANGITTINUNT</strong></span>
      <div className="quick">
        <span className="mode" title={state.mode === 'online' ? 'ไฟล์อยู่ชั่วคราว โปรดดาวน์โหลดผลก่อนหมดรอบ' : 'ประมวลผลในเครื่อง'}>
          {state.mode === 'online' ? <><Cloud/>ออนไลน์{state.expiresAt && state.items.length>0
            ? ' · ถึง '+new Date(state.expiresAt).toLocaleTimeString('th-TH',{hour:'2-digit',minute:'2-digit'}) : ''}</> : <><Monitor/>ในเครื่อง</>}
        </span>
        <button className="tea" aria-label="เลี้ยงชาเย็น" onClick={() => open('support')}><Coffee/><span>เลี้ยงชาเย็น</span></button>
        {!!state.items.length && <button className="icon" title="ล้างงานและเริ่มใหม่" aria-label="ล้างงานและเริ่มใหม่"
          onClick={() => open('clear')}><Trash2/></button>}
      </div>
    </div>
    {dirty && !modal && <span className="visually-hidden">มีร่างที่ยังไม่ได้บันทึก</span>}
  </aside>
}
export function Header({children}: Children) {
  const { state, config, stage, item, go } = useStudio()
  const station = textValue(config.setup.tmc_name) || textValue(config.setup.survey_point)
  return <header>
    <div className="bar">
      <div className="identity"><Route/><strong>TMC</strong></div>
      <h1>{titles[stage]}</h1>
      {state.batch && item && stage !== 'batch' ? <button className="file-jump plain" title={item.filename}
        onClick={() => go('batch')}><Files/><span>{item.filename}</span></button> :
        station && stage !== 'data' && <span className="location"><MapPin/>{station}</span>}
      <div className="tools">{children}</div>
    </div>
  </header>
}

export function Page({children, layout}: Children & {layout: string}) {
  return <main className={'stage ' + layout}>{children}</main>
}
export function Panel({children, variant = '', title, tools, foot}: Children & {
  variant?: string; title?: ReactNode; tools?: ReactNode; foot?: ReactNode
}) {
  return <section className={'panel ' + variant}>
    {title && <div className="section-head"><h2>{title}</h2>{tools}</div>}
    {children}
    {foot && <footer>{foot}</footer>}
  </section>
}
export function Meta({children}: Children) { return <span className="meta">{children}</span> }
export function Previous({to,label}: {to: Stage;label:string}) {
  const { go } = useStudio()
  return <button className="plain" onClick={() => go(to)}><ArrowLeft/>{label}</button>
}
export function Forward({to,label,disabled}: {to:Stage;label:string;disabled?:boolean}) {
  const { go } = useStudio()
  return <button className="solid" data-action={to} disabled={disabled} onClick={() => go(to)}>{label}<ArrowRight/></button>
}
export function SaveButton() {
  const { loaded, open } = useStudio()
  return <button className="outline" disabled={!loaded} onClick={() => open('save')}><Save/>บันทึกงาน</button>
}
export function Choice<T extends string>({value, options, onChange, label}: {
  value: T; options: [T,string][]; onChange:(selection:T)=>void; label:string
}) {
  return <div className="choice" role="group" aria-label={label}>
    {options.map(([key,text]) => <button key={key} aria-pressed={key === value} onClick={() => onChange(key)}>{text}</button>)}
  </div>
}
export function Dialog({children,title,foot,wide='',close}: Children & {
  title:string; foot?:ReactNode; wide?:string; close?:()=>void
}) {
  const { open, pending, message } = useStudio()
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  },[])
  const done = () => { if (!pending) close ? close() : open(null) }
  return <dialog ref={ref} className={'dialog ' + wide} aria-label={title}
    onCancel={ev => { ev.preventDefault(); done() }}
    onClick={ev => { if (ev.target === ev.currentTarget) done() }}>
    <div className="dialog-frame">
      <div className="section-head"><h2>{title}</h2><button aria-label="ปิด" className="icon" onClick={done}><X/></button></div>
      {message && <Alert>{message}</Alert>}
      <div className="dialog-body">{children}</div>
      {foot && <footer>{foot}</footer>}
      {pending && <div className="working"><LoaderCircle className="spin"/>{pending}</div>}
    </div>
  </dialog>
}
export function Cancel({label = 'ยกเลิก'}: {label?:string}) {
  const { open } = useStudio()
  return <button className="plain" onClick={() => open(null)}>{label}</button>
}
export function LinkRow({icon, title, hint, onClick, disabled}: {
  icon:ReactNode; title:string; hint?:string;onClick:()=>void;disabled?:boolean
}) {
  return <button className="link-row" onClick={onClick} disabled={disabled}>
    <span className="badge">{icon}</span><span><b>{title}</b>{hint && <small>{hint}</small>}</span><ChevronRight/>
  </button>
}
export function Alert({children, tone='warning'}: Children & {tone?:string}) {
  return <div className={'alert ' + tone}><CircleAlert/><div>{children}</div></div>
}
export function StreamLabel({value}: {value: Stream}) {
  return <span className={'stream ' + value}>{value}</span>
}
export function Streams() {
  return <span className="streams"><span><StreamLabel value="M"/>ทางหลัก</span><span><StreamLabel value="F"/>ทางขนาน</span></span>
}
export function Status() {
  const { state, pending, message, item, stage, setMessage, notice, setNotice, disconnected, sync, expiring } = useStudio()
  const [hidden, hide] = useState<string>()
  const error = (stage === 'batch' ? '' : item?.error) || state.error
  const key = state.revision + (item?.id || '') + error
  const status = message || (hidden === key ? '' : error)
  return <>
    {pending && <div className="overlay" role="status"><div className="working">
      <LoaderCircle className="spin"/>{state.busy && state.progress || pending}
    </div></div>}
    {disconnected && !pending && <div className="overlay" role="alert">
      <div className="working stack-error"><b>{status || 'การเชื่อมต่อขัดข้อง'}</b>
        <button className="solid" onClick={sync}><RefreshCw/>ตรวจสถานะงาน</button></div>
    </div>}
    {!disconnected && !pending && expiring && <div className="toast error" role="alert">
      <span>ใกล้หมดเวลา กรุณาดาวน์โหลดงานหรือต่อเวลา</span>
      <button className="outline" onClick={sync}>ต่อเวลา</button>
    </div>}
    {!disconnected && !pending && !expiring && (status || notice) &&
      <div className={'toast ' + (status ? 'error' : '')} role={status ? 'alert' : 'status'}>
        <span>{status || notice}</span>
        <button className="icon" aria-label="ปิดข้อความ" onClick={() => {
          setMessage(''); hide(key); setNotice('')
        }}><X/></button>
      </div>}
  </>
}
