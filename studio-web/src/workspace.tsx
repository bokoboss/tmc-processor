import { createContext, useContext, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { RequestError, download, errorText, readState, write } from './api.ts'
import { blankWorkspace, configFrom, defaultOptions, normalizedOptions, readable } from './model.ts'
import type { Config, Item, Options, SaveKind, Setup, Stage, Workspace } from './model.ts'

type Modal = 'project' | 'road' | 'support' | 'raw' | 'sheets' | 'qc' | 'save' |
  'zip' | 'preset' | 'clear' | 'replace' | 'pce' | 'figures' | 'zoom' | 'exclude'
type Payload = FormData | Record<string, unknown>
type Result = Promise<Workspace | undefined>

export function sharedSetup(setup: Setup) {
  return Object.fromEntries(Object.entries(setup).filter(([key]) =>
    !['survey_date','note','output_name'].includes(key)))
}

function useWorkspace() {
  const [state, setState] = useState(blankWorkspace)
  const latest = useRef(state)
  const [pending, setPending] = useState('กำลังเปิดพื้นที่ทำงาน')
  const [disconnected, setDisconnected] = useState(false)
  const [expiring, setExpiring] = useState(false)
  const [message, setMessage] = useState('')
  const [notice, setNotice] = useState('')
  const [stage, setStage] = useState<Stage>('data')
  const [selected, setSelected] = useState('')
  const [modal, open] = useState<Modal | null>(null)
  const [batch, setBatch] = useState(false)
  const [draft, setDraft] = useState<Partial<Config>>({})
  const [options, setOptions] = useState<Options>(defaultOptions)
  const [project, setProject] = useState<File | null>(null)
  const [restoreAll, setRestoreAll] = useState(false)
  const [replacement, setReplacement] = useState<File[]>([])
  const [rawName, setRawName] = useState('')
  const files = useRef<HTMLInputElement>(null)
  const preset = useRef<HTMLInputElement>(null)
  const item = state.items.find(i => i.id === selected) ?? state.items[0]
  const loaded = readable(item)
  const config = { ...configFrom(item), ...draft }
  const dirty = Object.keys(draft).length > 0
  const locked = useRef(false)

  function patch(change: Partial<Config>) {
    setDraft(old => ({ ...old, ...change }))
    setMessage('')
  }
  function accept(next: Workspace) {
    latest.current = next
    setState(next)
  }
  function navigate(page: Stage, target?: Item) {
    setNotice('')
    if (target) {
      setSelected(target.id)
      setOptions(normalizedOptions(target.reportOptions))
    }
    open(null)
    setStage(page)
    window.scrollTo(0,0)
  }
  function resetView(next: Workspace) {
    setDraft({})
    setBatch(next.batch)
    setProject(null)
    setReplacement([])
    navigate(next.batch && next.items.length ? 'batch' : 'data', next.items[0])
  }
  async function settle(next: Workspace) {
    accept(next)
    while (next.busy) {
      await new Promise(resolve => window.setTimeout(resolve, 350))
      next = await readState()
      accept(next)
    }
    if (next.error) setMessage(next.error)
    return next
  }
  async function sync() {
    if (locked.current) return
    locked.current = true
    setPending(import.meta.env.MODE==='browser'?'กำลังโหลดเครื่องมือวิเคราะห์ในเบราว์เซอร์…':'กำลังตรวจสถานะงาน')
    try {
      const before = latest.current
      const next = await settle(await readState())
      if (before !== blankWorkspace && before.revision === next.revision
          && before.items[0]?.id === next.items[0]?.id) setMessage('')
      else {
        resetView(next)
        if (before.items.length && !next.items.length) setMessage('รอบใช้งานสิ้นสุดแล้ว โปรดเลือกไฟล์ใหม่')
      }
      setDisconnected(false)
    } catch (error) {
      if (error instanceof RequestError && error.status === 410) {
        resetView(blankWorkspace)
        accept(blankWorkspace)
      }
      setMessage(errorText(error))
      setDisconnected(true)
    } finally {
      locked.current = false
      setPending('')
    }
  }
  useEffect(() => { void sync() }, [])
  // No background keepalive. An idle web workspace must actually expire.
  useEffect(() => {
    setExpiring(false)
    if (state.mode!=='online' || !state.idleSeconds || !state.items.length || state.busy) return
    const lifetime = state.idleSeconds * 1000
    const warning = window.setTimeout(()=>setExpiring(true),lifetime-Math.min(120000,lifetime/5))
    const deadline = window.setTimeout(()=>{
      if (locked.current || latest.current!==state) return
      open(null)
      setDisconnected(true)
      setMessage('ครบเวลาพักงานบนเว็บแล้ว โปรดตรวจสถานะก่อนทำต่อ')
    },lifetime)
    return ()=>{window.clearTimeout(warning);window.clearTimeout(deadline)}
  },[state])
  useEffect(() => {
    if (!notice) return
    const t = window.setTimeout(() => setNotice(''), 3600)
    return () => window.clearTimeout(t)
  }, [notice])
  useEffect(() => {
    if (!dirty) return
    const warn = (ev: BeforeUnloadEvent) => ev.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])
  async function send(path: string, payload: Payload, label: string): Result {
    if (locked.current || disconnected) return
    locked.current = true
    setMessage('')
    setPending(label)
    try {
      const next = await settle(await write(path, latest.current.revision, payload))
      return next
    } catch (error) {
      const code = error instanceof RequestError ? error.status : 0
      setMessage(errorText(error))
      open(null)
      if (code === 409 || code === 410) {
        setDraft({})
        if (code === 410) {
          resetView(blankWorkspace)
          accept(blankWorkspace)
        }
        try {
          const next = await settle(await readState())
          resetView(next)
          setMessage(code === 409 ? 'ข้อมูลเปลี่ยนจากอีกหน้าต่าง โหลดสถานะล่าสุดแล้ว โปรดตรวจอีกครั้ง' :
            'รอบใช้งานหมดอายุแล้ว โปรดเลือกไฟล์ใหม่')
        } catch { setDisconnected(true) }
      } else if (code === 0 || code >= 500) setDisconnected(true)
    } finally {
      locked.current = false
      setPending('')
    }
  }
  const action = (op: string, fields: object = {}, id = item?.id ?? '', label = 'กำลังบันทึก') =>
    send('action', { op, id, ...fields }, label)
  async function commit(change: Partial<Config> = {}, all = false): Result {
    const changes = { ...draft, ...change }
    if (!loaded || !Object.keys(changes).length) return latest.current
    const target = all ? '*' : item.id
    const next = await action('configure', { config: changes }, target)
    if (!next || next.error || next.items.find(i => i.id === item.id)?.error) return
    setDraft({})
    return next
  }
  async function go(page: Stage, target?: Item) {
    if (pending || disconnected) return
    const result = await commit()
    if (!result) return
    const chosen = result.items.find(i => i.id === (target || item)?.id)
    if (page !== 'data' && page !== 'batch' && (!readable(chosen) || chosen.excluded)) {
      setMessage('เลือกไฟล์สำรวจที่อ่านได้ก่อน')
      return
    }
    if ((page === 'review' || page === 'export') && !chosen?.analyzed) {
      setMessage('ข้อมูลเปลี่ยนแล้ว โปรดวิเคราะห์ใหม่ก่อนตรวจผล')
      navigate('analysis', target)
      return
    }
    if (page === 'export' && !chosen?.confirmed) {
      setMessage('ยืนยัน Peak เช้าและเย็นก่อนส่งออก')
      navigate('review', target)
      return
    }
    navigate(page, target && chosen)
  }
  async function restore(file: File, id: string) {
    const data = new FormData()
    data.append('file',file)
    data.append('id',id)
    const next = await send('restore',data,'กำลังตรวจชุดจับคู่')
    if (!next || next.error) return
    setDraft({})
    setProject(null)
    const i = next.items.find(t => t.id === id) || next.items.find(readable)
    if (!i) return
    navigate(id === '*' ? 'batch' : 'mapping',i)
  }
  async function restoreFile(file: File) {
    if (!state.items.length) {
      setBatch(false)
      setProject(file)
      open(null)
      return
    }
    if (!(await commit())) return
    open(null)
    await restore(file, restoreAll ? '*' : item.id)
  }
  async function importFiles(list: File[], replace = false) {
    if (!list.length) return
    if (list.length>24 || list.some(f=>f.size>24*1024*1024) || list.reduce((sum,f)=>sum+f.size,0)>96*1024*1024) {
      setMessage('เลือกได้สูงสุด 24 ไฟล์ ไฟล์ละไม่เกิน 24 MB และรวมไม่เกิน 96 MB')
      return
    }
    if (!batch && list.length > 1) {
      setMessage('เลือกโหมดหลายไฟล์เพื่อนำเข้าพร้อมกัน')
      return
    }
    if (state.items.length && !replace) {
      setReplacement(list)
      open('replace')
      return
    }
    open(null)
    const data = new FormData()
    data.append('batch',String(batch))
    for (const file of list) data.append('files', file)
    const meta = draft.setup || {}
    let next = await send('import',data,'กำลังอ่านสมุดงาน')
    if (!next || !next.items.length) return
    setDraft({})
    setReplacement([])
    const first = next.items.find(readable) || next.items[0]
    setSelected(first.id)
    setOptions(defaultOptions)
    const init: Partial<Config> = {}
    if (Object.keys(meta).length) init.setup = batch ? sharedSetup(meta) : meta
    if (draft.site) init.site = draft.site
    if (draft.vehicleClasses) init.vehicleClasses = draft.vehicleClasses
    if (draft.scheme) init.scheme = draft.scheme
    if (Object.keys(init).length && readable(first)) {
      const configured = await action('configure', { config:init }, batch ? '*' : first.id)
      if (configured) next = configured
      else { setDraft(init); return }
    }
    navigate(batch ? 'batch' : 'data')
    if (project && !batch && readable(first)) await restore(project, first.id)
  }
  async function save(kind: SaveKind) {
    open(null)
    if (!(await commit())) return
    const next = await action('save',{kind})
    const url = next?.items.find(i => i.id === item.id)?.downloads[kind]
    if (next && !next.error && url) download(url)
  }
  async function clear() {
    const next = await action('clear')
    if (next && !next.error) {
      resetView(next)
      setSelected('')
      setOptions(defaultOptions)
    }
  }
  function showRaw(name: string) {
    setRawName(name)
    open('raw')
  }
  function choosePreset(all = false) {
    setRestoreAll(all)
    open('preset')
  }
  function switchMode(enabled: boolean) {
    setBatch(enabled)
    if (enabled) setProject(null)
  }

  return { state, item, loaded, config, draft, dirty, patch, stage, go, navigate, batch, switchMode,
    modal, open, pending, message, setMessage, notice, setNotice, files, preset, project, setProject,
    restoreAll, choosePreset, restoreFile, importFiles, replacement, save, clear, action, commit,
    showRaw, rawName, options, setOptions, sync, disconnected, expiring, setDraft }
}
const StudioContext = createContext<ReturnType<typeof useWorkspace> | null>(null)
export function Studio({children}: {children: ReactNode}) {
  return <StudioContext.Provider value={useWorkspace()}>{children}</StudioContext.Provider>
}
export function useStudio() {
  const value = useContext(StudioContext)
  if (!value) throw new Error('Workspace unavailable')
  return value
}
