import { useEffect, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { AlertTriangle, ArrowRight, Check, ChevronDown, CircleCheck, ClipboardPaste, FileSpreadsheet,
  FolderOpen, History, Keyboard, Layers3, ListChecks, MousePointerClick, Save, SlidersHorizontal, Undo2 } from 'lucide-react'
import { number, place, streamNames } from './model.ts'
import type { Mapping, Route, Stream, Turn } from './model.ts'
import { assign, directionPad, duplicateGroups, hasFrontage, inUse, nextBlank, overlapsFor, parseCode, physical,
  route, routeKey, routeProblem, routeText, shortCode } from './traffic.ts'
import Road, { TurnIcon } from './Road.tsx'
import { Alert, Cancel, Dialog, Header, Meta, Page, Panel, StreamLabel, Streams } from './ui.tsx'
import { useStudio } from './workspace.tsx'

type Memento = { mapping: Mapping[]; index: number; reviewed:boolean }
const turnNames: Record<Turn,string> = { L:'ซ้าย', T:'ตรง', R:'ขวา', U:'กลับรถ' }
const paths: [Stream,Stream][] = [['M','M'],['M','F'],['F','M'],['F','F'],['combined','combined']]
const pairs = ['M→M','M→F','F→M','F→F','รวม M+F']

function Pasted({close,apply}: {close:()=>void;apply:(next: Mapping[])=>void}) {
  const {config} = useStudio()
  const [typed,setTyped] = useState('')
  const active = config.mapping.filter(inUse)
  const lines = typed.trim().split(/\r?\n/)
  const parsed = lines.map(t=>parseCode(t, config))
  const valid = lines.length === active.length && parsed.every(Boolean)
  let counter = 0
  const next = config.mapping.map(m=>inUse(m)?{...m,...parsed[counter++]}:m)
  return <Dialog title="วางรหัสจาก Excel" close={close} foot={<>
    <button className="plain" onClick={close}>ยกเลิก</button>
    <button className="solid" disabled={!valid} onClick={()=>apply(next)}>ใช้รหัส {active.length} ชีต</button></>}>
    <div className="form-stack">
      <label className="field">รหัสเรียงตามชีตที่ใช้งาน คอลัมน์เดียว {active.length} แถว
        <textarea rows={5} autoFocus value={typed}
          placeholder={config.scheme==='from_to'?'เช่น WN, WEM หรือ WU M→F แยกบรรทัด':'เช่น EL, ETM หรือ EU M→F แยกบรรทัด'}
          onChange={e=>setTyped(e.target.value)}/></label>
      {typed && !valid && <Alert>ตรวจจำนวนแถวและรหัสอีกครั้ง จุดกลับรถที่มีทางขนานให้ใส่คู่ทางเข้าและออก</Alert>}
      <table><thead><tr><th>ชื่อชีต</th><th>รหัสเดิม</th><th>รหัสใหม่</th><th>เส้นทาง</th></tr></thead>
        <tbody>{active.map((m,i)=><tr key={m.raw_sheet}>
          <td>{m.raw_sheet}</td><td>{shortCode(m)}</td><td>{parsed[i]?shortCode(parsed[i]):lines[i]?'ตรวจรหัส':'–'}</td>
          <td>{parsed[i] && routeText(parsed[i],config.setup,config.scheme)}</td>
        </tr>)}</tbody></table>
    </div>
  </Dialog>
}

export function MappingPage() {
  const { config, patch, open, item, go, choosePreset, showRaw, modal, state, commit, action, navigate, setNotice } = useStudio()
  const { setup, mapping, site, scheme } = config
  const issues = mapping.map(m=>routeProblem(m,scheme,site))
  const working = mapping.map((m,i)=>inUse(m)?i:-1).filter(i=>i>=0)
  const remaining = working.filter(i=>issues[i])
  const [current, setCurrent] = useState(remaining[0] ?? working[0] ?? 0)
  const index = working.includes(current) ? current : working[0] ?? 0
  const selected = mapping[index]
  const [history, setHistory] = useState<Memento[]>([])
  const [message, setMessage] = useState('')
  const [auto, setAuto] = useState(true)
  const [hover, setHover] = useState<Route>()
  const [pairsMode,setPairsMode] = useState(-1)
  const [openingId,setOpeningId] = useState('')
  const [prefix, setPrefix] = useState('')
  const [popup,setPopup] = useState<'paste'|'review'|'settings'|'all'|null>(null)
  const rowRef = useRef<HTMLButtonElement>(null)
  const groupList = duplicateGroups(mapping)
  const repeated = new Set(groupList.flat())
  const active = working.length - remaining.length
  const reviewed = !groupList.length || config.reviewed
  const streams = site.frontage ? paths[pairsMode] : undefined
  const { rows, columns } = directionPad(config,streams)
  const used = new Set(mapping.filter(inUse).map(routeKey))
  const sheetData = new Map(item.sheets.map(s=>[s.name,s]))
  const total = sheetData.get(selected?.raw_sheet)?.total
  const keyCodes = rows.flatMap(row=>row.cells).filter((r):r is Route=>!!r)
  function change(next:Mapping[], focus:number, label:string) {
    setHistory(old=>[...old.slice(-79),{mapping,index,reviewed:config.reviewed}])
    patch({mapping:next,reviewed:false})
    setCurrent(focus)
    setPrefix('')
    setMessage(label)
    setPopup(null)
  }
  function select(i:number) {
    setPopup(null)
    setCurrent(i)
    setPrefix('')
    setMessage('')
  }
  function choose(r:Route) {
    if (!working.length) return
    const next = assign(mapping,index,r)
    const focus = auto ? nextBlank(next,index) : index
    change(next,focus,selected.raw_sheet+' ใช้ '+shortCode(r)+(focus!==index?' · ต่อที่ '+mapping[focus].raw_sheet:''))
  }
  function undo() {
    const previous = history.at(-1)
    if (!previous) return
    patch({ mapping:previous.mapping, reviewed:previous.reviewed })
    setHistory(history.slice(0,-1))
    setMessage('ย้อนการแก้ไขล่าสุดแล้ว')
    setCurrent(previous.index)
    setPrefix('')
  }
  useEffect(()=>{
    const row = rowRef.current, list = row?.parentElement
    if (!row || !list) return
    const pos = row.getBoundingClientRect(), area = list.getBoundingClientRect()
    if (pos.top < area.top) list.scrollTop += pos.top-area.top
    else if (pos.bottom > area.bottom) list.scrollTop += pos.bottom-area.bottom
  },[index,mapping])
  useEffect(()=>{
    function keydown(ev:KeyboardEvent) {
      if (modal || popup || document.querySelector('dialog[open]') || ev.altKey ||
        (ev.target as HTMLElement).closest('input,select,textarea')) return
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase()==='z') {
        ev.preventDefault()
        undo()
        return
      }
      if (ev.ctrlKey || ev.metaKey) return
      if (ev.key==='Escape') { setPrefix(''); return }
      if (['ArrowUp','ArrowDown'].includes(ev.key)) {
        ev.preventDefault()
        const dest = working.indexOf(index)+(ev.key==='ArrowUp'?-1:1)
        if (working[dest]!==undefined) select(working[dest])
        return
      }
      if (!/^[NEWSLTRUFM]$/i.test(ev.key)) return
      const input = prefix + ev.key.toUpperCase()
      const matches = keyCodes.filter(r=>shortCode(r).replace(/\s|→/g,'').startsWith(input))
      if (matches.length===1 && shortCode(matches[0]).replace(/\s|→/g,'')===input) choose(matches[0])
      else setPrefix(matches.length?input:'')
    }
    window.addEventListener('keydown',keydown)
    return ()=>window.removeEventListener('keydown',keydown)
  })
  async function useAll() {
    setPopup(null)
    if (!(await commit())) return
    const next = await action('configure',{config:{mapping,site,scheme,reviewed:config.reviewed}},'*')
    if (!next) return
    navigate('batch')
    if (!next.error && !next.items.some(i=>!i.excluded&&i.error)) setNotice('ใช้ชุดจับคู่กับไฟล์ที่ตรงกันแล้ว')
  }
  const close = () => setPopup(null)
  const currentRoute = selected && physical(selected.movement_code,scheme)
  const cross = currentRoute && hasFrontage(site,currentRoute.from)
  const turn = currentRoute?.turn
  const focusedPair = site.frontage && !streams && selected && !issues[index] &&
    ((turn==='U' && (selected.from_stream!=='M' || selected.to_stream!=='M')) ||
      (turn==='L' && selected.from_stream)) ? selected : undefined
  return <>
    <Header>
      <button className="outline icon" title="ตั้งค่าการจับคู่" aria-label="ตั้งค่าการจับคู่"
        onClick={()=>{setOpeningId(selected?.opening_id || '');setPopup('settings')}}><SlidersHorizontal/></button>
      <button className="plain" disabled={!history.length} onClick={undo} title="ย้อนกลับ Ctrl+Z"><Undo2/>ย้อนกลับ</button>
      <button className="outline" onClick={()=>setPopup('paste')}><ClipboardPaste/>วางรหัสจาก Excel</button>
      <button className="solid" onClick={()=>choosePreset()}><FolderOpen/>ใช้ชุดเดิม</button>
    </Header>
    <Page layout="mapping">
      <Panel variant="sheet-list" foot={<>
        <button className="plain" onClick={()=>open('sheets')}><Layers3/>{mapping.length-working.length?
          'พักไว้ '+(mapping.length-working.length)+' ชีต':'ชีตที่ใช้คำนวณ'}</button>
        <button className="plain" disabled={!active} onClick={()=>open('save')}><Save/>บันทึกชุดจับคู่</button>
      </>}>
        <div className="section-head">
          <h2>ชีตสำรวจ <small>{active} / {working.length}</small></h2>
          <button className="plain" disabled={!remaining.length}
            onClick={()=>select(remaining.find(i=>i>index)??remaining[0])}>
            {!working.length?'ไม่มีชีต':remaining.length?'เหลือ '+remaining.length+' ชีต':'ครบทุกชีต'}{remaining.length?<ChevronDown/>:<CircleCheck/>}
          </button>
          <div className="track"><i style={{width:(working.length?active/working.length*100:0)+'%'}}/></div>
        </div>
        <div className="matrix sheet-head"><span>ชื่อชีต</span><span>คัน</span><span>รหัส</span><span>มาจาก</span><span>ทิศ</span><span>ไปทาง</span></div>
        <div className="sheet-rows scroll" role="group" aria-label="เลือกชีตเพื่อแก้ไข">
          {working.map(i=>{
            const m = mapping[i]
            const d = physical(m.movement_code, scheme)
            const warn = repeated.has(i) || (!!d && !!issues[i])
            const s = sheetData.get(m.raw_sheet)
            return <button key={m.raw_sheet} ref={i===index?rowRef:null} aria-pressed={i===index}
              className={'matrix'+(warn?' warn':'')} onClick={()=>select(i)}
              title={[m.raw_sheet,routeText(m,setup,scheme),m.opening_id,issues[i],repeated.has(i)?'รหัสซ้ำ':'',s?.warning].filter(Boolean).join(' · ')}>
              <span>{warn?<AlertTriangle/>:<i className={d?'done':''}/>}{m.raw_sheet}</span>
              <span>{s?.rows ? number(s.total) : '—'}</span>
              <b className={'code '+m.from_stream}>{shortCode(m)}</b>
              {d?<><span>{place(setup,d.from)}</span><TurnIcon r={m} scheme={scheme} site={site}/>
                <span>{place(setup,d.to)}</span></> :
                <span className="await">{i===index?'กำลังจับคู่':issues[i]}</span>}
            </button>
          })}
          {!working.length && <div className="empty"><p>ยังไม่ได้เลือกชีตที่ใช้คำนวณ</p>
            <button className="outline" onClick={()=>open('sheets')}>เลือกชีต</button></div>}
        </div>
      </Panel>
      <Panel variant="palette" foot={<>
        {groupList.length ? <button className={'plain '+(reviewed?'':'amber')} onClick={()=>setPopup('review')}>
          {reviewed?<Check/>:<AlertTriangle/>}รหัสซ้ำ {groupList.length} กลุ่ม · {reviewed?'ตรวจแล้ว':'ตรวจรวม'}</button> :
          <Meta><History/><span className="truncate">{message || (selected?.movement_code && issues[index]) || 'คลิกครั้งเดียวต่อชีต'}</span></Meta>}
        {state.batch && <button className="outline" disabled={!active || !!remaining.length || !reviewed} onClick={()=>setPopup('all')}>ใช้ทั้งชุด</button>}
        <button className="solid" data-action="analysis" disabled={!active || !!remaining.length}
          onClick={()=>reviewed?go('analysis'):setPopup('review')}>{reviewed?'ไปวิเคราะห์':'ตรวจรหัสซ้ำ'}<ArrowRight/></button>
      </>}>
        <div className="active-sheet">
          <button className="badge" title="ดูข้อมูลดิบ" aria-label="ดูข้อมูลดิบ" disabled={!selected}
            onClick={()=>showRaw(selected.raw_sheet)}><FileSpreadsheet/></button>
          <div><h2>{selected?.raw_sheet || 'เลือกชีต'}<small>{number(total)} คัน</small></h2>
            <p>{selected?.movement_code && issues[index] || 'คลิกลูกศรหรือเลือกรหัสด้านล่าง'}</p></div>
          <label className="switch">ไปชีตว่างถัดไปเอง<input type="checkbox" checked={auto}
            onChange={e=>setAuto(e.target.checked)}/><i/></label>
        </div>
        <div className="road-area dotted">
          {site.frontage && <Streams/>}
          <Road config={config} rows={rows} active={hover ?? focusedPair} explicitPair={!!streams}
            onAssign={choose} hover={setHover}/>
          <span className="shortcut"><Keyboard/>{prefix || 'พิมพ์รหัสได้ทันที'}</span>
        </div>
        <div className="pad">
          <div className="row pad-title"><b><MousePointerClick/>เลือกทิศทาง</b>
            <span className="truncate">{hover ? routeText(hover,setup,scheme) :
              scheme==='from_to'?'ชี้รหัสเพื่อดูเส้นทางบนผัง':'V2 · ทิศที่รถวิ่ง'}</span>
            {site.frontage && <select aria-label="คู่ทางเข้าออก" value={pairsMode} onChange={e=>setPairsMode(+e.target.value)}>
              <option value={-1}>คู่ทางมาตรฐาน</option>
              {paths.map((_,i)=><option key={i} value={i}>{pairs[i]}</option>)}
            </select>}
            <span><Check/>ใช้แล้ว</span></div>
          <div className="direction-grid" style={{'--columns':columns.length,gridTemplateColumns:'minmax(68px, 1.55fr) repeat('+columns.length+', minmax(0, 1fr))'} as CSSProperties}>
            <span className="origin">รถมาจาก</span>
            {columns.map(([t,s],i)=><span key={i} title={t==='U'&&s&&!streams&&!site.frontageLegs?'คู่ทางมาตรฐาน M→M':undefined}>
              {turnNames[t]} {s&&!streams&&!(t==='U'&&site.frontageLegs)&&<StreamLabel value={s}/>}</span>)}
            {rows.map(({leg,cells})=><div className="pad-row" key={leg}>
            <div className="origin" title={place(setup,leg)}><b>{leg}</b><span className="truncate">{place(setup,leg)}</span></div>
              {cells.map((r,i)=>{
                const plain = site.frontage && !streams && !hasFrontage(site,leg) && columns[i][0]==='T'
                if (plain && columns[i][1]==='F') return null
                const style = plain ? {gridColumn:'span 2'} : undefined
                return r?
                <button key={i} data-code={shortCode(r)} aria-label={shortCode(r)} disabled={!working.length}
                  style={style}
                  className={'key '+r.from_stream+(used.has(routeKey(r))?' used':'')+(selected && routeKey(selected)===routeKey(r)?' chosen':'')}
                  title={routeText(r,setup,scheme)} onClick={()=>choose(r)}
                  onPointerEnter={()=>setHover(r)} onPointerLeave={()=>setHover(undefined)}
                  onFocus={()=>setHover(r)} onBlur={()=>setHover(undefined)}>
                  <TurnIcon r={r} scheme={scheme} site={site}/><strong>{shortCode(r)}</strong>
                  {used.has(routeKey(r)) && <Check/>}
                </button> : <span className="forbid" style={style} key={i} title="ไม่มีเส้นทางนี้">—</span>
              })}
            </div>)}
          </div>
          {cross && selected?.movement_code?.endsWith('U') && <div className="row u-pairs">
            <b>กลับรถ</b>{paths.map(([f,t],i)=><button key={i}
              aria-pressed={selected.from_stream===f && selected.to_stream===t}
              onClick={()=>choose(route(selected.movement_code,f,t))}>{pairs[i]}</button>)}
          </div>}
        </div>
      </Panel>
    </Page>
    {popup==='paste' && <Pasted close={close} apply={next=>change(next,index,'วางรหัสทั้งชุดแล้ว')}/>}
    {popup==='review' && <Dialog title="ตรวจรายการที่ใช้เส้นทางซ้ำ" close={close} foot={<>
      <button className="plain" onClick={close}>กลับไปแก้</button>
      <button className="solid" disabled={!!remaining.length} onClick={()=>{patch({reviewed:true});close()}}>ยืนยันว่าเป็นรถคนละชุด</button>
    </>}>
      <div className="form-stack">
        <Alert>ระบบจะรวมยอดของชีตในกลุ่มเดียวกัน ตรวจว่าไม่ได้เลือกชีตรวมซ้อนกับชีตย่อย</Alert>
        {groupList.map(group=><div key={group[0]}><b>{shortCode(mapping[group[0]])} · {routeText(mapping[group[0]],setup,scheme)}</b>
          <div className="row wrap">{group.map(i=><button className="outline" key={i} onClick={()=>select(i)}>
            {mapping[i].raw_sheet} · {number(sheetData.get(mapping[i].raw_sheet)?.total)} คัน</button>)}</div></div>)}
      </div>
    </Dialog>}
    {popup==='settings' && <Dialog title="ตั้งค่าการจับคู่" close={close}>
      <div className="form-stack">
        <div className="row wrap">
          <button className="outline" onClick={()=>{close(); open('road')}}><SlidersHorizontal/>รูปแบบถนนและระบบรหัส</button>
          <button className="outline" onClick={()=>{close();open('project')}}>ชื่อสถานที่และถนน</button>
          <button className="outline" onClick={()=>{close();open('sheets')}}><ListChecks/>ชีตที่ใช้คำนวณ</button>
        </div>
        {selected && <div className="form-stack">
          <b>{selected.raw_sheet} · รหัส {shortCode(selected)}</b>
          <p>เลือกคู่ทางเข้าและออกที่นับจริง หากแยกไม่ได้ให้ใช้ยอดรวม M+F</p>
          {selected.movement_code.endsWith('U') && <div className="row wrap">
            <label className="field">รหัสช่องเปิด หากมีหลายช่องเปิด
              <input type="text" value={openingId} maxLength={80} onChange={e=>setOpeningId(e.target.value)}/>
            </label>
            <button className="outline" onClick={()=>
              change(mapping.map((m,i)=>i===index?{...m,opening_id:openingId.trim()}:m),index,'บันทึกช่องเปิดแล้ว')
            }>บันทึกช่องเปิด</button>
          </div>}
          {currentRoute && (cross || hasFrontage(site,currentRoute.to)) && <div className="row wrap">{paths.map(([f,t],i)=>
            <button key={i} className="outline" title={streamNames[f]+' → '+streamNames[t]}
              disabled={!!routeProblem(route(selected.movement_code,f,t),scheme,site)}
              onClick={()=>choose(route(selected.movement_code,f,t))}>{pairs[i]}</button>)}</div>}
          <button className="outline" disabled={!selected.movement_code}
            onClick={()=>change(assign(mapping,index,route('')),index,'ล้างรหัสชีตนี้แล้ว')}>ล้างรหัสชีตนี้</button>
        </div>}
      </div>
    </Dialog>}
    {popup==='all' && <Dialog title="ใช้ชุดจับคู่กับไฟล์อื่น" close={close} foot={<>
      <button className="plain" onClick={close}>ยกเลิก</button>
      <button className="solid" onClick={useAll}>ใช้ทั้งชุด</button></>}>
      <p>นำการจับคู่จาก {item.filename} ไปใช้ในไฟล์ที่มีรายการชีตตรงกัน ตรวจผลรายไฟล์ก่อนวิเคราะห์</p>
    </Dialog>}
  </>
}

export function SheetDialog() {
  const {config,item,commit,open,showRaw} = useStudio()
  const [rows,setRows] = useState(config.mapping)
  const { conflicts,safeTotals } = overlapsFor(rows,item.overlaps || [])
  const unchanged = rows === config.mapping
  function toggle(i:number,k:'include_in_peak'|'include_in_report',on:boolean) {
    setRows(rows.map((m,n)=>n!==i ? m : k==='include_in_report' && !on ?
      {...m, include_in_report:false, include_in_peak:false} : {...m,[k]:on}))
  }
  return <Dialog title="ชีตที่ใช้คำนวณ" wide="large" foot={<><Cancel/>
    <button className="solid" disabled={!!conflicts.length} onClick={async()=>{
      if (await commit(unchanged?{}:{mapping:rows,reviewed:false})) open(null)
    }}>ใช้ชุดชีตนี้</button></>}>
    <div className="form-stack">
      {!!safeTotals.size && <button className="outline" onClick={()=>setRows(rows.map(r=>
        safeTotals.has(r.raw_sheet)?{...r,include_in_report:false,include_in_peak:false}:r))}>
        ใช้เฉพาะชีตย่อย · พักยอดรวมที่ตรวจตรงกัน {safeTotals.size} ชีต
      </button>}
      {conflicts.map(g=><Alert key={JSON.stringify([g.aggregate,...g.children])}>
        {g.shared?.length ? <>{g.aggregate} และ {g.children.join(', ')} ต่างรวมทิศ {g.shared.join(', ')} ไว้แล้ว
          กรุณาเลือกเพียงชีตเดียวเพื่อป้องกันการนับซ้ำ</> :
          <>เลือก {g.aggregate} หรือชีตย่อย {g.children.join(', ')} อย่างใดอย่างหนึ่ง
            {!g.matched && ' · ยอดรายช่วงและประเภทรถไม่ตรงกัน ตรวจข้อมูลดิบก่อนเลือก'}</>}
      </Alert>)}
      <p>การหา Peak ใช้เฉพาะชีตที่รวมในรายงาน เมื่อปิดรายงาน ระบบจะพักชีตนั้นทั้งสองส่วน</p>
      <table><thead><tr><th>ชีตสำรวจ</th><th>ช่วงเวลา</th><th>คัน</th><th>รายงาน</th><th>หา Peak</th><th>หมายเหตุ</th></tr></thead>
        <tbody>{rows.map((r,i)=>{
          const sheet = item.sheets.find(s=>s.name===r.raw_sheet)
          return <tr key={r.raw_sheet}>
            <td><button className="plain" onClick={()=>showRaw(r.raw_sheet)}>{r.raw_sheet}</button></td>
            <td>{sheet?.start}–{sheet?.end}</td><td>{sheet?.rows?number(sheet?.total):'—'}</td>
            {(['include_in_report','include_in_peak'] as const).map(k=>
              <td key={k}><input type="checkbox" checked={r[k] && inUse(r)}
                disabled={k==='include_in_peak'&&!inUse(r)} onChange={e=>toggle(i,k,e.target.checked)}
                aria-label={r.raw_sheet+' '+(k==='include_in_peak'?'หา Peak':'รายงาน')}/></td>)}
            <td>{sheet?.warning || (sheet?.aggregate ? 'ชีตยอดรวม' : inUse(r)?'':'พักไว้')}
              {sheet?.date && <small> {sheet.date}</small>}</td>
          </tr>
        })}</tbody>
      </table>
    </div>
  </Dialog>
}
