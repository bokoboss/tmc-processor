import { useState } from 'react'
import { ArrowRight, ArrowUp, CheckCircle2, ChevronRight, FileSpreadsheet, FileText, FolderOpen, Layers3,
  MapPin, PencilLine, Route, Signpost, SlidersHorizontal, Table2, UploadCloud, X } from 'lucide-react'
import { vehicleTypes, cardinals, defaultAngles, legs, names, number, siteNames, textValue } from './model.ts'
import type { Leg, Scheme, Setup, Site } from './model.ts'
import { convertScheme, hasFrontage, inUse, routeProblem, withFrontage } from './traffic.ts'
import { sharedSetup, useStudio } from './workspace.tsx'
import { Alert, Cancel, Choice, Dialog, Forward, Header, Meta, Page, Panel, SaveButton, Streams } from './ui.tsx'
import { Hourly } from './Chart.tsx'
import Road from './Road.tsx'

const fields = [
  ['project_name','ชื่อโครงการ','ระบุชื่อโครงการ'], ['tmc_id','TMC ID','เช่น TMC 1'],
  ['tmc_name','ชื่อจุดนับ','ระบุชื่อจุดนับ'], ['survey_point','จุดสำรวจ','เช่น ทล. 33 × ทล. 304'],
  ['survey_date','วันที่สำรวจ','วัน เดือน ปี'], ['survey_period','ช่วงเวลาสำรวจ','เช่น 07:00–19:00 น.'],
]
function Field({k, label, hint='', setup, change, disabled}: {
  k:string;label:string;hint?:string;setup:Setup;change:(setup:Setup)=>void;disabled?:boolean
}) {
  return <label className={'field ' + k}>
    {label}<input type="text" name={k} maxLength={512} value={textValue(setup[k])}
      disabled={disabled} placeholder={hint} onChange={e=>change({ ...setup,[k]:e.target.value })}/>
  </label>
}
function Basics({setup,change,shared=false}: {setup:Setup;change:(s:Setup)=>void;shared?:boolean}) {
  return <div className="basics">
    {fields.map(([k,label,hint]) => <Field key={k} k={k} label={label} setup={setup}
      hint={shared && k==='survey_date'?'กำหนดแยกรายไฟล์':hint} change={change} disabled={shared && k==='survey_date'}/>)}
  </div>
}

export function ProjectDialog() {
  const { stage, config, state, batch, patch, open, commit, action, loaded, item, setNotice } = useStudio()
  const [setup, change] = useState(config.setup)
  const [shared, setShared] = useState(state.batch && stage==='batch')
  const [error, setError] = useState('')
  const many = state.batch || (batch && !loaded)
  async function apply() {
    if (loaded && shared) {
      if (!(await commit())) return
      const next = await action('configure',{ config: { setup:sharedSetup(setup) } }, '*')
      if (!next || next.error || next.items.some(i=>i.sheets.length && i.error)) {
        setError('บันทึกข้อมูลบางไฟล์ไม่สำเร็จ ตรวจรายการงานอีกครั้ง')
        return
      }
      setNotice('ใช้ข้อมูลโครงการร่วมแล้ว')
    } else if (loaded && stage === 'export') {
      const next = await commit({ setup })
      if (!next) { setError('บันทึกไม่สำเร็จ ตรวจรายละเอียดโครงการอีกครั้ง'); return }
      setNotice('บันทึกข้อมูลแล้ว ตรวจและสร้างรายงานอีกครั้ง')
    } else if (loaded && stage === 'batch') {
      if (!(await commit({setup}))) { setError('บันทึกข้อมูลไม่สำเร็จ'); return }
      setNotice('บันทึกข้อมูลเฉพาะไฟล์นี้แล้ว')
    } else patch({setup})
    open(null)
  }
  return <Dialog title="รายละเอียดรายงาน" wide="large" foot={<><Cancel/>
    <button className="solid" onClick={apply}>ใช้ข้อมูลนี้</button></>}>
    <div className="form-stack">
      {error && <Alert>{error}</Alert>}
      {state.batch && <div className="row"><b className="truncate">{item?.filename}</b>
        <Choice label="ขอบเขตข้อมูล" value={shared?'all':'item'} options={[[ 'item','ไฟล์นี้' ],['all','ข้อมูลร่วม']]}
          onChange={v=>setShared(v==='all')}/></div>}
      {stage !== 'data' && <Basics setup={setup} change={change} shared={shared}/>}
      <div className="grid2">
        <Field k="weather" label="สภาพอากาศ" setup={setup} change={change}/>
        <Field k="surveyor" label="ผู้รับผิดชอบ" setup={setup} change={change}/>
      </div>
      {many && !shared && loaded && <div className="grid2">
        <Field k="output_name" label="ชื่อไฟล์ส่งออก" setup={setup} change={change}/>
        <Field k="note" label="หมายเหตุเฉพาะไฟล์" setup={setup} change={change}/>
      </div>}
      {shared && <Meta>คงวันที่ ชื่อไฟล์ส่งออก และหมายเหตุของแต่ละไฟล์</Meta>}
      <div className="arms">
        <p>{config.scheme==='from_to'?'กรอกชื่อครั้งเดียวต่อด้าน รหัส WN คือจากฝั่ง W ไปฝั่ง N ส่วน NW คือทางย้อนกัน':
          'รหัส V2 ใช้ทิศที่รถวิ่ง เช่น NT คือจากใต้ไปเหนือ'}</p>
        <b>ด้านของจุด</b><b>ชื่อสถานที่ฝั่งนั้น</b><b>ชื่อถนน / ทางหลวง</b>
        {config.site.legs.map(leg=><div className="arm-line" key={leg}>
          <span><strong>{leg}</strong>{cardinals[leg]}</span>
          {['label','road'].map((type)=>{
            const k = names[leg]+'_'+type
            return <input key={k} name={k} maxLength={512} aria-label={(type==='road'?'ชื่อถนน':'สถานที่')+'ฝั่ง'+cardinals[leg]}
              value={textValue(setup[k])} onChange={e=>change({...setup,[k]:e.target.value})}/>
          })}
        </div>)}
      </div>
      <Field k="caption_text" label="คำบรรยายรูป Diagram" setup={setup} change={change}/>
      <label className="check"><input type="checkbox" checked={setup.show_uturn!==false}
        onChange={e=>change({...setup,show_uturn:e.target.checked})}/>แสดงลูกศรกลับรถบนผังรายงาน</label>
    </div>
  </Dialog>
}

function setOfLegs(type:Site['type'],pick:Leg): Leg[] {
  if (type==='four_leg') return [...legs]
  if (type==='three_leg') return legs.filter(l=>l!==pick)
  return pick==='N' || pick==='S' ? ['N','S'] : ['E','W']
}
export function RoadDialog() {
  const {config, patch, open} = useStudio()
  const [site,setSite] = useState(config.site)
  const [scheme,setScheme] = useState<Scheme>(config.scheme)
  const [missing, setMissing] = useState<Leg>(legs.find(l=>!site.legs.includes(l)) || 'S')
  const [bearing,setBearing] = useState<Leg>(site.legs.includes('W')?'W':'N')
  const two = ['segment','uturn'].includes(site.type)
  const enabled = site.legs.filter(l=>hasFrontage(site,l))
  const axes: Leg[][] = [['E','W'], ['N','S']]
  function changeType(type:Site['type'], missingLeg=missing, axis=bearing) {
    const visible = setOfLegs(type,type==='three_leg'?missingLeg:axis)
    const selected = site.frontage && !site.frontageLegs ? visible : enabled
    setSite(withFrontage({...site,type,legs:visible,uturns:type==='segment'?[]:[...visible]},selected))
  }
  const mapped = convertScheme(config.mapping,config.scheme,scheme)
  const problemCount = mapped.filter(m=>m.movement_code && inUse(m) && routeProblem(m,scheme,site)).length
  const sorted = site.legs.map(l=>site.angles[l]).sort((a,b)=>a-b)
  const crossed = sorted.some((degrees,i)=> ((sorted[(i+1)%sorted.length]-degrees+360)%360)<35)
  const invalid = crossed || (site.type==='uturn' && !site.uturns.length)
  return <Dialog title="รูปแบบถนนและทิศทาง" wide="large" foot={<><Cancel/>
    <button className="solid" disabled={invalid}
      onClick={()=>{patch({site,scheme,mapping:mapped,reviewed:false});open(null)}}>ใช้ผังนี้</button></>}>
    <div className="form-stack">
      <div className="row wrap"><Choice label="รูปแบบถนน" value={site.type}
        options={Object.entries(siteNames) as [Site['type'],string][]} onChange={v=>changeType(v)}/>
        <label className="check"><input type="checkbox" checked={site.frontage}
          onChange={e=>setSite(withFrontage(site,e.target.checked ? site.legs : []))}/>มีทางขนาน</label></div>
      {site.type==='three_leg' && <div className="row">ด้านที่ไม่มีขาถนน
        <Choice label="ด้านที่ไม่มีขาถนน" value={missing}
          options={legs.map(k=>[k,cardinals[k]])} onChange={v=>{setMissing(v);changeType(site.type,v)}}/></div>}
      {two && <div className="row">แนวถนน<Choice label="แนวถนน" value={bearing}
        options={[[ 'W','ตะวันตก–ตะวันออก' ],['N','เหนือ–ใต้']]}
        onChange={v=>{setBearing(v);changeType(site.type,missing,v)}}/></div>}
      <div className="row wrap frontage-controls" role="group" aria-label="ขาที่มีทางขนาน">
        <b>ทางขนาน</b>
        {site.legs.map(l=><label key={l} className="check">
          <input type="checkbox" aria-label={'ทางขนาน '+l+' '+cardinals[l]} checked={enabled.includes(l)}
            onChange={e=>setSite(withFrontage(site,e.target.checked ? [...enabled,l] : enabled.filter(k=>k!==l)))}/>
          {l} {cardinals[l]}
        </label>)}
        {!two && <div className="choice" aria-label="เลือกแนวทางขนาน">
          {axes.filter(axis=>axis.every(l=>site.legs.includes(l))).map(axis=>
            <button key={axis[0]} title={axis.map(l=>cardinals[l]).join('–')}
              aria-pressed={enabled.length===2 && axis.every(l=>enabled.includes(l))}
              onClick={()=>setSite(withFrontage(site,axis))}>{axis.join('–')}</button>)}
          <button aria-pressed={enabled.length===site.legs.length}
            onClick={()=>setSite(withFrontage(site,site.legs))}>ทุกขา</button>
        </div>}
      </div>
      <div className="road-sample dotted"><Road config={{...config,site,scheme,mapping:mapped}} compact/></div>
      {site.type !== 'segment' && <div className="row wrap"><b>เปิดกลับรถฝั่ง</b>{site.legs.map(l=>
        <label className="check" key={l}><input type="checkbox" checked={site.uturns.includes(l)}
          onChange={e=>setSite({...site,uturns:e.target.checked?[...site.uturns,l]:site.uturns.filter(k=>k!==l)})}/>
          {l} {cardinals[l]}</label>)}</div>}
      <div className="row wrap">
        <b>หมุนทั้งผัง {site.rotation}°</b>
        <input type="range" aria-label="หมุนทั้งผัง" min="0" max="359" value={site.rotation}
          onChange={e=>setSite({...site,rotation:+e.target.value})}/>
        <button className="outline" onClick={()=>setSite({...site,rotation:0,angles:defaultAngles})}>คืนมุมมาตรฐาน</button>
      </div>
      <div className="angles">{site.legs.map(l=><label className="field" key={l}>{cardinals[l]} (°)
        <input type="number" min="0" max="359" value={site.angles[l]}
          onChange={e=>setSite({...site,angles:{...site.angles,[l]:Math.min(359,Math.max(0,+e.target.value))}})}/>
      </label>)}</div>
      {invalid && <Alert>{crossed?'มุมขาถนนต้องห่างกันอย่างน้อย 35°':'เปิดช่องกลับรถอย่างน้อยหนึ่งฝั่ง'}</Alert>}
      <div className="row wrap"><b>ระบบรหัส</b><Choice label="ระบบรหัส" value={scheme}
        options={[[ 'from_to','V1 · ขาเข้า–ขาออก' ],['approach_movement','V2 · ทิศเดินทาง']]} onChange={setScheme}/></div>
      {scheme!==config.scheme && <Meta>แปลงเฉพาะรหัสตามเส้นทางจริง คงต้นทาง ปลายทาง และคู่ทาง M/F</Meta>}
      {problemCount>0 && <Alert>มี {problemCount} ชีตที่ไม่ตรงผังใหม่ ระบบจะเก็บร่างไว้ให้แก้ก่อนวิเคราะห์</Alert>}
    </div>
  </Dialog>
}

export function ProjectButton() {
  const { open } = useStudio()
  return <button className="plain" onClick={()=>open('project')}><PencilLine/>ข้อมูลโครงการ</button>
}

function DropArea() {
  const {files, project, setProject, importFiles, batch} = useStudio()
  const [over, setOver] = useState(false)
  return <div className={'drop dotted'+(over?' drag':'')} onDragOver={e=>{e.preventDefault();setOver(true)}}
    onDragLeave={()=>setOver(false)} onDrop={e=>{e.preventDefault();setOver(false);void importFiles([...e.dataTransfer.files])}}>
    <div className="upload-icon" aria-hidden="true">
      <div><span/><i/></div><strong><ArrowUp/></strong>
    </div>
    <h2>{project?'เลือก Excel ต้นฉบับ':'เลือกไฟล์สำรวจ Excel'}</h2>
    {project ? <button className="plain" onClick={()=>setProject(null)}>{project.name}<X/></button> :
      <p>{import.meta.env.MODE==='browser'?'Beta 2 · ประมวลผลในแท็บนี้ ปิดหรือรีโหลดแล้วงานจะหาย':'ลากไฟล์มาวางที่นี่ หรือเลือกจากเครื่อง'}</p>}
    <button className="solid large-btn" onClick={()=>files.current?.click()}><FolderOpen/>{batch?'เลือกหลายไฟล์':'เลือกไฟล์สำรวจ'}</button>
    <small>{batch?'สูงสุด 24 ไฟล์ · ไฟล์ละไม่เกิน 24 MB · รวม 96 MB':project?'ระบบจะตรวจชื่อชีตก่อนเปิดงาน':'หรือเลือก “หลายไฟล์” สำหรับการสำรวจหลายวัน'}</small>
  </div>
}
function Workbook() {
  const { item, files, open, draft } = useStudio()
  const used = item.mapping.filter(inUse).map(m=>m.raw_sheet)
  const safe = !!item.preview?.length && !draft.mapping && !draft.vehicleClasses
  const count = safe ? item.preview.reduce((s,row)=>s+row.count,0) : null
  return <div className="workbook scroll">
    <div className="file-info">
      <span className="badge"><FileSpreadsheet/></span><div>
        <h2 title={item.filename} className="truncate">{item.filename}</h2>
        <Meta><CheckCircle2/>อ่านครบ {item.sheets.length} ชีต <i/>{textValue(item.setup.survey_period)}</Meta>
      </div>
      <button className="outline" onClick={()=>files.current?.click()}>เปลี่ยนไฟล์</button>
    </div>
    <div className="stats">
      <div>ใช้ในรายงาน<b>{number(used.length)}<small>ชีต</small></b></div>
      <div>พักไว้<b>{number(item.sheets.length-used.length)}<small>ชีต</small></b></div>
      <div>ช่วง 15 นาที<b>{number(Math.max(...item.sheets.map(s=>s.rows)))}<small>ช่วง</small></b></div>
        <div>ปริมาณรวม<b>{number(count)}<small>คัน</small></b></div>
    </div>
    {item.warnings?.length>0 && <Alert>{item.warnings[0]}</Alert>}
    {safe ? <>
      <div className="row"><h2>ปริมาณรถรายชั่วโมง</h2>
        <button className="plain" onClick={()=>open('sheets')} title={used.join(', ')}>รวม {used.length} ชีต · คัน</button>
      </div>
      <Hourly data={item.preview} line/>
    </> : <div className="empty"><p>ตรวจชุดชีตก่อนแสดงยอดรวมและกราฟ</p>
      <button className="outline" onClick={()=>open('sheets')}>ตรวจชีตที่ใช้คำนวณ<ArrowRight/></button></div>}
  </div>
}
const vehicleLabels = ['จักรยาน','จยย./สามล้อ','รถนั่ง ≤ 7 คน','รถนั่ง > 7 คน','โดยสารเล็ก','โดยสารกลาง',
  'โดยสารใหญ่','บรรทุก 4 ล้อ','บรรทุก 6 ล้อ','บรรทุก 10 ล้อ','พ่วง','กึ่งพ่วง']

export function VehiclePicker({all=false}:{all?:boolean}) {
  const {config,patch,commit,loaded,state,action} = useStudio()
  const current = config.vehicleClasses ?? vehicleTypes
  const [selection,setSelection] = useState<string[] | null>(null)
  const mixed = all && state.items.some(i=>i.sheets.length && !i.excluded &&
    (i.vehicleClasses ?? vehicleTypes).join()!==current.join())
  const close = ()=>setSelection(null)
  async function apply() {
    if (!selection?.length) return
    const change = {vehicleClasses:vehicleTypes.filter(v=>selection.includes(v))}
    if (!loaded && !all) patch(change)
    else if (all) {
      const result = await action('configure',{config:change},'*')
      if (!result || result.error) return
    } else if (!(await commit(change))) return
    close()
  }
  return <>
    <button className="outline" onClick={()=>setSelection(current)}>
      ประเภทรถที่สำรวจ · {mixed?'หลายชุด':current.length+'/12'}</button>
    {selection && <Dialog title="ประเภทรถที่สำรวจ" close={close} foot={<>
      <button className="plain" onClick={close}>ยกเลิก</button>
      <button className="solid" disabled={!selection.length} onClick={apply}>
        {all?'ใช้ทั้งชุด':'ใช้การเลือก'} · {selection.length} ประเภท</button></>}>
      <div className="form-stack">
        <p>เฉพาะรถที่เลือกจะรวมในยอดรถ PCU และ Peak เมื่อเปลี่ยนต้องวิเคราะห์และยืนยัน Peak ใหม่</p>
        <div className="row"><button className="plain" onClick={()=>setSelection(vehicleTypes)}>เลือกทั้งหมด</button>
          <button className="plain" onClick={()=>setSelection([])}>ล้างทั้งหมด</button></div>
        <div className="grid2">{vehicleTypes.map((code,i)=><label key={code} className="check">
          <input type="checkbox" checked={selection.includes(code)} onChange={e=>setSelection(
            e.target.checked?[...selection,code]:selection.filter(v=>v!==code))}/>
          {code} · {vehicleLabels[i]}</label>)}</div>
      </div>
    </Dialog>}
  </>
}

export function DataPage() {
  const { state, loaded, item, batch, switchMode, config, files, choosePreset, open, patch, showRaw } = useStudio()
  const replacing = state.items.length>0 && state.batch!==batch
  const show = loaded && !replacing
  return <>
    <Header><button className="plain" onClick={()=>choosePreset(false)}><FolderOpen/>เปิดงานเดิม</button>
      <SaveButton/></Header>
    <Page layout="data">
      <Panel title="สมุดงานสำรวจ" tools={<Choice label="รูปแบบงาน" value={batch?'batch':'single'}
        options={[[ 'single','ไฟล์เดียว' ],['batch','หลายไฟล์']]} onChange={v=>switchMode(v==='batch')}/>}
        foot={show ? <><button className="plain" onClick={()=>open('sheets')}><Layers3/>ชีตที่ใช้คำนวณ</button>
          <button className="plain" onClick={()=>showRaw(item.sheets[0].name)}><Table2/>ดูข้อมูลดิบ</button></> :
          <Meta>{state.mode==='online'?<><UploadCloud/>งานออนไลน์เก็บชั่วคราว ดาวน์โหลดผลก่อนหมดรอบ</> : <><FileSpreadsheet/>ไฟล์ประมวลผลในเครื่องนี้</>}</Meta>}>
        {show ? <Workbook/> : <DropArea/>}
      </Panel>
      <Panel title="ข้อมูลโครงการ" variant={show?'has-data':''}
        tools={<button className="plain" onClick={()=>open('project')}><SlidersHorizontal/>รายละเอียดรายงาน</button>}
        foot={show ? <><Meta><Route/>จับคู่แล้ว {config.mapping.filter(m=>inUse(m)&&m.movement_code).length} / {config.mapping.filter(inUse).length} ชีต</Meta>
          <Forward to="mapping" label="ไปจับคู่ทิศทาง"/></> :
          <><Meta><FileSpreadsheet/>รอเลือกสมุดงานสำรวจ</Meta>
            <button className="solid" onClick={()=>files.current?.click()} disabled>{batch?'ดูคิวงาน':'ไปจับคู่ทิศทาง'}<ArrowRight/></button></>}>
        <div className="project-content scroll">
          <VehiclePicker/>
          <Basics setup={config.setup} change={setup=>patch({setup})} shared={batch && !show}/>
          {show ? <div className="home-map dotted"><Road config={config} compact/></div> :
            <article className="intro">
              <FileText/><div><h2>ข้อมูลสำหรับหน้ารายงาน A4</h2><p>กรอกตอนนี้หรือแก้ภายหลังที่หน้าส่งออกได้</p>
                <button className="plain" onClick={()=>open('project')}><Signpost/>ชื่อสถานที่และถนนแต่ละด้าน<ChevronRight/></button>
              </div>
            </article>}
          <div className="road-line"><b>{siteNames[config.site.type]}</b>{config.site.frontage && <Streams/>}
            <button className="plain" onClick={()=>open('road')}><MapPin/>รูปแบบถนน</button></div>
        </div>
      </Panel>
    </Page>
  </>
}
