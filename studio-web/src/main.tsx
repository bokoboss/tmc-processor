import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Coffee, FileJson, FileSpreadsheet, FolderOpen, Save } from 'lucide-react'
import type { Detail, Stage } from './model.ts'
import { errorText, readSheet } from './api.ts'
import { Studio, useStudio } from './workspace.tsx'
import { Alert, Cancel, Dialog, LinkRow, Nav, Status } from './ui.tsx'
import { DataPage, ProjectDialog, RoadDialog } from './Data.tsx'
import { MappingPage, SheetDialog } from './Mapping.tsx'
import { AnalysisPage, PceDialog, QC } from './Analysis.tsx'
import { BatchPage, Exclude } from './Batch.tsx'
import { ExportPage, Pieces, ZipDialog } from './Export.tsx'
import './studio.css'

function RawSheet() {
  const { item,rawName } = useStudio()
  const [name, setName] = useState(rawName)
  const [table,setTable] = useState<Detail>()
  const [error,setError] = useState('')
  const sheet = item.sheets.find(s=>s.name===name)
  useEffect(()=>{
    let current = true
    setTable(undefined);setError('')
    readSheet(item.id,name).then(v=>{if(current)setTable(v)}).catch(e=>{if(current)setError(errorText(e))})
    return ()=>{current=false}
  },[item.id,name])
  return <Dialog title="ข้อมูลดิบ" wide="extra" foot={<Cancel label="ปิด"/>}>
    <div className="form-stack">
      <div className="row"><select aria-label="ชีตสำรวจ" value={name} onChange={e=>setName(e.target.value)}>
        {item.sheets.map(s=><option key={s.name}>{s.name}</option>)}
      </select><small>ช่องว่างแสดง — ศูนย์ที่นับจริงแสดง 0</small></div>
      {(sheet?.warning||error)&&<Alert>{error||sheet?.warning}</Alert>}
      {table?<div className="scroll"><table><thead><tr>{table.columns.map((c,i)=><th key={i}>{c}</th>)}</tr></thead>
        <tbody>{table.rows.map((row,i)=><tr key={i}>{row.map((v,j)=><td key={j}>{v??'—'}</td>)}</tr>)}</tbody></table></div>
        : !error && <p>กำลังเปิดชีต</p>}
    </div>
  </Dialog>
}
function Support() {
  const [missing,setMissing] = useState(false)
  return <Dialog title="เลี้ยงชาเย็น" foot={<Cancel label="กลับไปทำงานต่อ"/>}>
    <div className="support">
      <Coffee/><h2>ขอบคุณที่สนับสนุน TMC Processor</h2>
      <p>ใช้งานได้ฟรีทุกฟังก์ชัน หากอยากเลี้ยงชาเย็นทีมพัฒนา สแกน QR ที่นี่ได้เลยค่ะ</p>
      {missing ? <Alert>ไม่พบรูป QR ขณะนี้ ใช้งานต่อได้ตามปกติ</Alert>:
        <img src={import.meta.env.MODE==='browser'?'/support_qr.png':'/api/qr'} alt="QR สนับสนุน เลี้ยงชาเย็น" onError={()=>setMissing(true)}/>}
      <small lang="en">Orchestrated by KITTIPAT TANGITTINUNT</small>
    </div>
  </Dialog>
}
function Modal() {
  const {modal,state,clear,replacement,importFiles,save,preset,restoreAll} = useStudio()
  switch (modal) {
    case 'project': return <ProjectDialog/>
    case 'road': return <RoadDialog/>
    case 'support':return <Support/>
    case 'raw':return <RawSheet/>
    case 'sheets':return <SheetDialog/>
    case 'pce':return <PceDialog/>
    case 'qc':return <QC/>
    case 'exclude':return <Exclude/>
    case 'figures':case 'zoom':return <Pieces/>
    case 'zip':return <ZipDialog/>
    case 'clear':case 'replace':return <Dialog title={modal==='clear'?'ล้างงานและเริ่มใหม่':'เปลี่ยนชุดข้อมูล'}
      foot={<><Cancel/><button className="solid" onClick={()=>modal==='clear'?clear():importFiles(replacement,true)}>
        {modal==='clear'?'ล้างงาน':'ใช้ไฟล์ใหม่'}</button></>}>
      <p>ไฟล์และผลลัพธ์ในรอบนี้จะถูกล้าง บันทึกงานที่ต้องการเก็บก่อนดำเนินการต่อ</p>
    </Dialog>
    case 'save':return <Dialog title="บันทึกงาน" foot={<Cancel label="ปิด"/>}>
      <div className="form-stack">
        {!state.batch && <LinkRow title="ไฟล์โครงการ" hint="เปิดคู่กับ Excel ต้นฉบับ แล้ววิเคราะห์และยืนยัน Peak ใหม่"
          icon={<Save/>} onClick={()=>save('project')}/>}
        <LinkRow title="ชุดจับคู่ Preset" hint="เก็บเป็น JSON สำหรับใช้กับจุดเดิมในวันถัดไป"
          icon={<FileJson/>} onClick={()=>save('preset')}/>
        <LinkRow title="Mapping Excel" hint="ตรวจและแก้ไขการจับคู่ใน Excel"
          icon={<FileSpreadsheet/>} onClick={()=>save('mapping')}/>
        {state.batch && <p>งานหลายไฟล์ใช้ชุดจับคู่และดาวน์โหลด ZIP แทนไฟล์โครงการ</p>}
      </div>
    </Dialog>
    case 'preset':return <Dialog title={state.items.length?'ใช้ชุดจับคู่เดิม':'เปิดงานเดิม'} foot={<Cancel/>}>
      <div className="form-stack">
        <p>{!state.items.length?'เลือกไฟล์โครงการหรือชุดจับคู่ จากนั้นเลือก Excel ต้นฉบับบนหน้านำเข้า':
          restoreAll?'ชุดจับคู่จะแทนที่ร่างของทุกไฟล์ที่ตรงกัน โปรดตรวจการจับคู่อีกครั้ง':
          'ชุดจับคู่จะแทนที่ร่างในไฟล์นี้ ตรวจรายชื่อชีตและทิศทางก่อนวิเคราะห์'}</p>
        <LinkRow title={state.batch?'เลือก Preset หรือ Mapping Excel':'เลือกไฟล์งานเดิม'}
          hint={state.batch?'Mapping JSON หรือ Excel':'ไฟล์ .tmcproj.json, Preset JSON หรือ Mapping Excel'}
          icon={<FolderOpen/>} onClick={()=>preset.current?.click()}/>
      </div>
    </Dialog>
    default:return null
  }
}
const screens: Record<Stage, typeof DataPage> = {
  data:DataPage, mapping:MappingPage,analysis:AnalysisPage,review:AnalysisPage,export:ExportPage,batch:BatchPage,
}
function WorkspaceView() {
  const {stage,item,loaded,files,preset,batch,importFiles,restoreFile,pending} = useStudio()
  const Screen = !loaded && (stage!=='batch' || !item) ? DataPage : screens[stage]
  return <>
    <input id="workbooks" ref={files} type="file" hidden multiple={batch} accept=".xlsx,.xlsm,.xls" onChange={e=>{
      const list = [...(e.currentTarget.files || [])]
      e.currentTarget.value = ''
      void importFiles(list)
    }}/>
    <input id="preset" ref={preset} type="file" hidden accept=".xlsx,.xlsm,.json" onChange={e=>{
      const file = e.currentTarget.files?.[0]
      e.currentTarget.value = ''
      if (file) void restoreFile(file)
    }}/>
    <div inert={!!pending} className="workspace">
      <Nav/>
      <Screen key={stage==='batch'?stage:stage+item?.id}/>
    </div>
    <Modal/>
    <Status/>
  </>
}
createRoot(document.getElementById('root')!).render(<Studio><WorkspaceView/></Studio>)
