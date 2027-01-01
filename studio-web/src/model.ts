export const legs = ['N', 'E', 'S', 'W'] as const
export type Leg = typeof legs[number]
export type Turn = 'L' | 'T' | 'R' | 'U'
export type Stream = '' | 'M' | 'F' | 'combined'
export type Scheme = 'from_to' | 'approach_movement'
export type Site = {
  type: 'four_leg' | 'three_leg' | 'segment' | 'uturn'
  legs: Leg[]
  frontage: boolean
  frontageLegs?: Leg[]
  uturns: Leg[]
  angles: Record<Leg, number>
  rotation: number
}
export type Setup = Record<string, string | boolean | undefined>
export type Route = {
  movement_code: string
  from_stream: Stream
  to_stream: Stream
}
export type Mapping = Route & {
  raw_sheet: string
  include_in_report: boolean
  include_in_peak: boolean
  opening_id?: string
}
export type Peak = 'AM' | 'PM'
export type Range = [string, string]
export type Periods = Record<Peak, Range>
export const vehicleTypes = ['Bicy','MC','PC<7','PC>7','LB','MB','HB','LT','MT','HT','TR','STR']
export type Config = {
  vehicleClasses?: string[]
  setup: Setup
  scheme: Scheme
  site: Site
  mapping: Mapping[]
  pce: Record<string, number>
  windows: Periods
  reviewed: boolean
}
export type Sheet = {
  name: string
  total: number | null
  rows: number
  start: string
  end: string
  warning?: string
  aggregate?: boolean
  date?: string
  vehicles?: string[]
  blank_values?: number
  invalid_values?: number
}
export type Hour = { hour: string; count: number; pcu?: number }
export type Options = { hideZero?: boolean; splitDiagram: boolean; splitTable: boolean; period: 'all' | Peak }
export type Item = Config & {
  id: string
  filename: string
  error: string
  exportError?: string
  excluded: string
  downloads: Record<string, string>
  sheets: Sheet[]
  issues: string[]
  warnings: string[]
  legacyMode?: string
  legacyNotice?: string
  reportOptions?: Options
  analyzed: boolean
  confirmed: boolean
  preview: Hour[]
  previewSheets: string[]
  overlaps: { aggregate: string; children: string[]; matched: boolean; shared?: string[] }[]
  defaults?: { windows: Periods; pce: Record<string, number> }
  suggested: Partial<Periods>
  periods: Partial<Periods>
  peakCandidates: Record<Peak, Range[]>
  qc: { severity: string; message: string; raw_sheet?: string; code?: string }[]
  hourly: Hour[]
  vehicles: { vehicle_class: string; count: number; pcu: number }[]
  peaks: { period: Peak; start: string; end: string; pcu: number; phf: number | null }[]
  total: { count: number; pcu: number }
}
export type Workspace = {
  mode: 'local' | 'online'
  expiresAt?: number
  idleSeconds?: number
  revision: number
  batch: boolean
  busy: boolean
  progress: string
  error: string
  items: Item[]
  zip: string | null
  zipOptions?: Options
  zipMode?: ZipMode | null
}
export type ZipMode = 'studio' | 'standard' | 'safe'
export type Detail = { columns: string[]; rows: (number | string | null)[][] }
export type Stage = 'data' | 'mapping' | 'analysis' | 'review' | 'export' | 'batch'
export type SaveKind = 'project' | 'preset' | 'mapping'
export const defaultOptions: Options = { splitDiagram: true, splitTable: true, period: 'all' }
export const defaultWindows: Periods = { AM: ['07:00','12:00'], PM: ['15:00','19:00'] }
export const defaultAngles = { N: 0, E: 90, S: 180, W: 270 }
export const defaultSite: Site = {
  type:'four_leg', legs:[...legs], frontage:false, uturns:[...legs], angles:defaultAngles, rotation:0,
}
export const initialConfig: Config = {
  setup:{}, scheme:'from_to', site:defaultSite, mapping:[], pce:{}, windows:defaultWindows, reviewed:false,
}
export const blankWorkspace: Workspace = {
  mode:'local', revision:0, batch:false, busy:false, progress:'', error:'', items:[], zip:null,
}
export const cardinals = { N:'เหนือ', E:'ตะวันออก', S:'ใต้', W:'ตะวันตก' }
export const names = { N:'north', E:'east', S:'south', W:'west' }
export const siteNames = { four_leg:'สี่แยก', three_leg:'สามแยก', segment:'ช่วงถนน', uturn:'จุดกลับรถ' }
export const streamNames = { M:'ทางหลัก', F:'ทางขนาน', combined:'ยอดรวม M+F', '':'ไม่ระบุ' }
export const periodNames = { AM:'เช้า', PM:'เย็น' }
export const codes = ['AM','PM'] as const
export const number = (n: number | null | undefined, decimals = 0) =>
  n === null || n === undefined || !Number.isFinite(n)
    ? '—' : n.toLocaleString('en-US', { maximumFractionDigits: decimals })
export const timeRange = (r?: Range) => r?.join('–') || '—'
export const textValue = (value: Setup[string]) => typeof value === 'string' ? value : ''
export const place = (setup: Setup, leg: Leg) => textValue(setup[names[leg]+'_label'])
  || textValue(setup[names[leg]+'_road']) || cardinals[leg]
export const readable = (item?: Item): item is Item => !!item?.sheets?.length
export function configFrom(item?: Item): Config {
  if (!readable(item)) return initialConfig
  const { setup, scheme, site, mapping, pce, windows, reviewed } = item
  return { setup, scheme, site, mapping, pce, windows, reviewed, vehicleClasses:item.vehicleClasses }
}
export const attention = (item: Item) =>
  Boolean(item.warnings?.length || item.qc?.some(q => q.severity && q.severity.toLowerCase() !== 'info'))
export const validItem = (item: Item) => !item.excluded && readable(item)
export const clean = (item: Item) => validItem(item) && item.analyzed &&
  !item.confirmed && !item.error && !attention(item) && !item.issues?.length
export const normalizedOptions = (opt?: Partial<Options>) => ({
  hideZero: opt?.hideZero ?? false,
  splitDiagram: opt?.splitDiagram ?? true,
  splitTable: opt?.splitTable ?? true,
  period: opt?.period ?? 'all',
})
export const optionsMatch = (a: Options, b?: Options) =>
  !!b && !!a.hideZero === !!b.hideZero && a.splitDiagram === b.splitDiagram && a.splitTable === b.splitTable && a.period === b.period
export const zipMatches = (state: Workspace, options: Options, mode: ZipMode) =>
  !!state.zip && state.zipMode===mode && optionsMatch(options,state.zipOptions)
export function packageStatus(items: Item[]) {
  const active = items.filter(validItem)
  const eligible = active.filter(i=>i.confirmed && (!i.error || i.exportError))
  const successful = eligible.filter(i=>!i.error)
  const waiting = active.filter(i=>!i.confirmed && !i.error)
  const omitted = items.filter(i=>!successful.includes(i))
  return {eligible, successful, waiting, omitted}
}
