import { useState } from 'react'
import { ArrowLeft, ChartNoAxesCombined, Check, ChevronRight, CircleCheck, ClipboardCheck, Info, ListChecks,
  Play, RotateCcw, SlidersHorizontal, Sunrise, Sunset } from 'lucide-react'
import { codes, defaultWindows, number, periodNames, timeRange } from './model.ts'
import type { Item, Peak, Periods, Range } from './model.ts'
import { Alert, Cancel, Choice, Dialog, Forward, Header, LinkRow, Meta, Page, Panel, Previous } from './ui.tsx'
import { useStudio } from './workspace.tsx'
import { Hourly } from './Chart.tsx'

export function PceDialog() {
  const {item,config,patch,open} = useStudio()
  const [values,setValues] = useState<Record<string,string>>(
    Object.fromEntries(Object.entries(config.pce).map(([k,v])=>[k,String(v)])))
  const valid = Object.values(values).every(v=>v.trim() && Number.isFinite(+v) && +v>=0)
  return <Dialog title="ค่าตัวคูณรถยนต์นั่ง (PCE)" foot={<><Cancel/>
    <button className="solid" disabled={!valid} onClick={()=>{
      patch({pce:Object.fromEntries(Object.entries(values).map(([k,v])=>[k,+v]))})
      open(null)
    }}>ใช้ค่าเหล่านี้</button></>}>
    <div className="form-stack"><p>ใช้ค่าที่ระบุในการวิเคราะห์ครั้งถัดไป หน่วย PCU ต่อคัน</p>
      <div className="pce-grid">{Object.entries(values).map(([key,val])=>
        <label key={key} className="field">{key}
          <input type="number" step="any" min={0} value={val} onChange={e=>setValues({...values,[key]:e.target.value})}/>
        </label>)}</div>
      <button className="outline" onClick={()=>setValues(Object.fromEntries(
        Object.entries(item.defaults?.pce || config.pce).map(([k,v])=>[k,String(v)])))}><RotateCcw/>คืนค่าเริ่มต้น</button>
    </div>
  </Dialog>
}

function Windows() {
  const { config, patch, open } = useStudio()
  function field(k:Peak,i:number) {
    const cur = config.windows[k]
    const choices = Array.from({length:24},(_,idx)=>String(idx).padStart(2,'0')+':00')
    return <select aria-label={(i?'สิ้นสุด':'เริ่ม')+'ช่วง'+periodNames[k]} value={cur[i]}
      onChange={e=>{
        const next: Range = [...cur]
        next[i] = e.target.value
        patch({windows:{...config.windows,[k]:next}})
      }}>
      {!choices.includes(cur[i]) && <option value={cur[i]}>{cur[i]}</option>}
      {choices.map(v=><option key={v} disabled={(i===0&&v==='23:00')||(i===1&&v==='00:00')}>{v}</option>)}
    </select>
  }
  return <div className="periods scroll">
    {codes.map(k=><div className="period" key={k}>
      <div className="row"><b>{k==='AM'?<Sunrise/>:<Sunset/>}ช่วง{periodNames[k]}</b>
        <small>{Math.max(0,parseInt(config.windows[k][1])-parseInt(config.windows[k][0]))} ชั่วโมงเต็ม</small></div>
      <div className="row">{field(k,0)}ถึง{field(k,1)}</div>
    </div>)}
    <p>ใช้ชั่วโมงเต็ม 4 ช่วง ช่วงละ 15 นาที</p>
    <LinkRow title="ค่าตัวคูณรถยนต์นั่ง (PCE)" hint={'ค่าในโครงการ · '+Object.keys(config.pce).length+' ประเภท'}
      icon={<SlidersHorizontal/>} onClick={()=>open('pce')}/>
  </div>
}

export function PeakFields({item,periods,change}: {
  item: Item; periods: Partial<Periods>; change:(v:Partial<Periods>)=>void
}) {
  return <>{codes.map(k=>{
    const r = periods[k]
    const candidates = item.peakCandidates?.[k] || []
    const value = item.peaks.find(p=>p.period===k && p.start===r?.[0])
    const suggested = item.suggested[k]
    return <div className="period" key={k}>
      <div className="row"><b>{k==='AM'?<Sunrise/>:<Sunset/>}ช่วง{periodNames[k]}</b>
        {suggested && <button className="plain" onClick={()=>change({...periods,[k]:suggested})}>
          {r?.[0]===suggested[0]?'ชั่วโมงแนะนำ':'ใช้ '+timeRange(suggested)}</button>}</div>
      <select aria-label={'Peak '+periodNames[k]} data-period={k} disabled={!candidates.length}
        value={r?.[0]||''} onChange={e=>change({...periods,[k]:candidates.find(p=>p[0]===e.target.value)})}>
        {!r && <option value="">{candidates.length?'เลือกช่วงเวลา':'ไม่มีชั่วโมงเต็มในช่วงค้นหา'}</option>}
        {candidates.map(p=><option key={p[0]} value={p[0]}>{timeRange(p)}</option>)}
      </select>
      {value ? <div className="row"><span><strong>{number(value.pcu,2)}</strong> PCU/ชม.</span><span>PHF <b>{number(value.phf,3)}</b></span></div> :
        <small>คำนวณ PHF หลังยืนยันช่วงนี้</small>}
    </div>
  })}</>
}
export const selectedPeaks = (item: Item) => item.confirmed ? item.periods : item.suggested
export const validPeriods = (item: Item, periods: Partial<Periods>) => codes.every(k=>
  !!periods[k] && item.peakCandidates?.[k]?.some(c=>c[0]===periods[k]?.[0]))

export function QC() {
  const { item } = useStudio()
  return <Dialog title="ตรวจคุณภาพข้อมูล" wide="large" foot={<Cancel label="ปิด"/>}>
    <div className="form-stack">
      {[...(item.issues || []),...(item.warnings || [])].map((v,i)=><Alert key={i}>{v}</Alert>)}
      {item.qc.length ? <table><thead><tr><th>ระดับ</th><th>ชีต</th><th>รายละเอียด</th></tr></thead>
        <tbody>{item.qc.map((q,i)=><tr key={i}><td className={/err|warn/i.test(q.severity)?'amber':''}>{q.severity}</td>
          <td>{q.raw_sheet || '–'}</td><td>{q.message}</td></tr>)}</tbody></table> :
        <p>ไม่มีรายการ QC</p>}
    </div>
  </Dialog>
}
function Results({selection}: {selection?:Partial<Periods>}) {
  const { item, config, open, go, stage, dirty } = useStudio()
  const review = stage==='review'
  const computed = item.analyzed && !dirty
  const [view,setView] = useState<'chart'|'hourly'|'vehicles'>('chart')
  const [unit,setUnit] = useState<'count'|'pcu'>(computed?'pcu':'count')
  const rows = computed ? item.hourly : item.preview
  const current = computed ? unit : 'count'
  const count = computed ? item.total.count : rows.length ? rows.reduce((s,row)=>s+row.count,0) : null
  return <Panel title={review?'ผลวิเคราะห์รายชั่วโมง':'ปริมาณรายชั่วโมง'} tools={<Meta>{String(config.setup.survey_period||'')}</Meta>}
    foot={review?<><Meta><CircleCheck/>ตรวจคุณภาพ {item.qc.length + item.warnings.length} รายการ</Meta>
      <button className="plain" onClick={()=>open('qc')}>ดูผล QC<ChevronRight/></button></> :
      <><Meta><ChartNoAxesCombined/>{computed?'ผลการวิเคราะห์ล่าสุด':'จำนวนคันจากชีตที่เลือก'}</Meta>
        <button className="plain" onClick={()=>go('mapping')}><ArrowLeft/>จับคู่</button></>}>
    <div className="result-data scroll">
      <div className="stats"><div>รถทั้งหมด {rows.length} ชม.<b>{number(count)}<small>คัน</small></b></div>
        <div>ปริมาณจราจร<b>{computed?number(item.total.pcu,2):'—'}<small>PCU</small></b></div>
        <div>รวมทิศสำรวจ<b>{item.previewSheets.length}<small>ชีต</small></b></div>
      </div>
      {!!item.issues.length && <Alert><button className="plain" onClick={()=>go('mapping')}>{item.issues[0]}<ChevronRight/></button></Alert>}
      {!!item.warnings.length && <Alert><button className="plain" onClick={()=>open('qc')}>{item.warnings[0]}<ChevronRight/></button></Alert>}
      <div className="row view-tabs">
        <div className="tabs">{(['chart','hourly','vehicles'] as const).map((key,i)=>
          <button key={key} aria-pressed={view===key} onClick={()=>setView(key)} disabled={!computed&&i===2}>
            {['กราฟ','รายชั่วโมง','ประเภทรถ'][i]}
          </button>)}</div>
        {computed&&view==='chart'&&<Choice label="หน่วย" value={unit} options={[[ 'count','คัน' ],['pcu','PCU']]} onChange={setUnit}/>}
      </div>
      {view==='chart' || (!computed && view==='vehicles') ? <>
        <div className="row legend"><span>ช่วงเช้า</span><span>ช่วงเย็น</span><span>นอกช่วงค้นหา</span>
          <small>{current==='count'?'คัน':'PCU'} / ชม.</small></div>
        <Hourly data={rows} windows={config.windows} unit={current} selection={selection}/>
      </> : <div className="scroll"><table><thead><tr><th>{view==='vehicles'?'ประเภทรถ':'เวลา'}</th>
        <th>คัน</th>{computed&&<th>PCU</th>}</tr></thead><tbody>
        {(view==='vehicles'?item.vehicles:rows).map((r,i)=><tr key={i}><td>{'hour' in r?r.hour:r.vehicle_class}</td>
          <td>{number(r.count,2)}</td>{computed&&<td>{number(r.pcu,3)}</td>}</tr>)}
      </tbody></table></div>}
    </div>
  </Panel>
}

export function AnalysisPage() {
  const {item, open, stage, action, navigate, config, commit, patch, state} = useStudio()
  const review = stage === 'review' && item.analyzed
  const [draft,setDraft] = useState<Partial<Periods>>(selectedPeaks(item))
  const changed = item.confirmed && codes.some(k=>draft[k]?.[0]!==item.periods[k]?.[0])
  const invalid = codes.some(k=>config.windows[k][0]>=config.windows[k][1]) || !!item.issues.length
  async function analyze() {
    if (!(await commit())) return
    const result = await action('analyze',{},item.id,'กำลังวิเคราะห์และตรวจคุณภาพข้อมูล')
    const after = result?.items.find(i=>i.id===item.id)
    if (after?.analyzed && !after.error) navigate('review')
  }
  async function confirm() {
    const result = await action('confirm',{periods:draft},item.id,'กำลังยืนยัน Peak ทั้งสองช่วง')
    const after = result?.items.find(i=>i.id===item.id)
    if (after?.confirmed && !after.error) navigate(state.batch?'batch':'export')
  }
  return <>
    <Header>{review ? <button className="outline" onClick={()=>open('qc')}><ClipboardCheck/>ตรวจคุณภาพข้อมูล</button> :
      <button className="outline" onClick={()=>open('sheets')}><ListChecks/>ชีตที่ใช้คำนวณ</button>}</Header>
    <Page layout="analysis">
      <Results selection={review?draft:undefined}/>
      {review?<Panel title="ยืนยันชั่วโมงเร่งด่วน" foot={<>
        <Previous to="analysis" label="วิเคราะห์"/>
        {item.confirmed && !changed ? <Forward to="export" label="ไปส่งออก"/> :
          <button className="solid" data-action="confirm" disabled={!validPeriods(item,draft)} onClick={confirm}>
            <Check/>{changed?'เปลี่ยนคำยืนยัน':'ยืนยัน Peak ทั้งคู่'}
          </button>}
      </>}>
        <div className="periods scroll">
          <PeakFields item={item} periods={draft} change={setDraft}/>
          {item.confirmed ? <Alert tone="info">รายงานใช้ {timeRange(item.periods.AM)} และ {timeRange(item.periods.PM)}
            {changed?' จนกดเปลี่ยนคำยืนยัน':''}</Alert> :
            <div className="alert info"><Info/><span>ตรวจทั้งสองช่วงก่อนยืนยัน Peak<br/>แท่งสีเข้มแสดงช่วงที่กำลังเลือก</span></div>}
        </div>
      </Panel> : <Panel title="ช่วงค้นหา Peak"
        tools={<button className="plain" onClick={()=>patch({windows:item.defaults?.windows || defaultWindows})}><RotateCcw/>ค่าเริ่มต้น</button>}
        foot={<><Meta><CircleCheck/>{invalid?'ตรวจการจับคู่และเวลา':'พร้อมวิเคราะห์'}</Meta>
          <button className="solid" data-action="analyze" disabled={invalid} onClick={analyze}><Play/>วิเคราะห์ข้อมูล</button></>}>
        <Windows/>
      </Panel>}
    </Page>
  </>
}
