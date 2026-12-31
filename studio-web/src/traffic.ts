import { cardinals, defaultAngles, legs, place, streamNames } from './model.ts'
import type { Config, Item, Leg, Mapping, Route, Scheme, Setup, Site, Stream, Turn } from './model.ts'

const turns: Turn[] = ['U','L','T','R']
const clockwise = (leg: Leg, steps: number) => legs[(legs.indexOf(leg) + steps + 4) % 4]
export const bearing = (leg: Leg, site: Site) =>
  ((site.angles?.[leg] ?? defaultAngles[leg]) + (site.rotation || 0) + 360) % 360

/** V2 starts with a heading. All visual geometry uses the arm cars are coming from. */
export function physical(code: string, scheme: Scheme) {
  const [a, b] = code
  if (code.length !== 2 || !legs.includes(a as Leg)) return null
  if (scheme === 'approach_movement') {
    const from = clockwise(a as Leg, 2)
    const turn = b as Turn
    if (!turns.includes(turn)) return null
    return { from, to: clockwise(from, turns.indexOf(turn)), turn }
  }
  const from = a as Leg
  if (b === 'U') return { from, to: from, turn: 'U' as Turn }
  const to = b as Leg
  if (!legs.includes(to) || from === to) return null
  return { from, to, turn: turns[(legs.indexOf(to) - legs.indexOf(from) + 4) % 4] }
}

export const movementCode = (from: Leg, turn: Turn, scheme: Scheme) =>
  scheme === 'approach_movement' ? clockwise(from, 2) + turn :
    from + (turn === 'U' ? 'U' : clockwise(from, turns.indexOf(turn)))

export const routeKey = (r: Route) => [r.movement_code, r.from_stream, r.to_stream].join('|')
export const route = (movement_code: string, from_stream: Stream = '', to_stream: Stream = from_stream): Route =>
  ({ movement_code, from_stream, to_stream })
export const inUse = (m: Mapping) => !!m.include_in_report

// Legacy sites have only the all-or-none switch. Directions are physical arms,
// including in V2 where the first letter of a code is a travel heading.
export const hasFrontage = (site:Site, leg:Leg) =>
  site.frontage && (site.frontageLegs ?? site.legs).includes(leg)

export function withFrontage(site:Site, selected:readonly Leg[]):Site {
  const enabled = legs.filter(l=>site.legs.includes(l) && selected.includes(l))
  const result = {...site,frontage:enabled.length>0}
  if (enabled.length && enabled.length < site.legs.length) result.frontageLegs=enabled
  else delete result.frontageLegs
  return result
}

/** Only server-verified component totals can be parked in a single action. */
export function overlapsFor(rows: Mapping[], overlaps: Item['overlaps']) {
  const used = new Set(rows.filter(inUse).map(r=>r.raw_sheet))
  const conflicts = overlaps.filter(group =>
    used.has(group.aggregate) && group.children.some(v=>used.has(v)))
  const shared = new Set(conflicts.filter(g=>g.shared?.length).flatMap(g=>[g.aggregate,...g.children]))
  const safeTotals = new Set(conflicts.filter(g=>g.matched && !shared.has(g.aggregate) &&
    g.children.every(c=>used.has(c))).map(g=>g.aggregate))
  return {conflicts,safeTotals}
}

export function shortCode(r: Route) {
  const { movement_code: c, from_stream: f, to_stream: t } = r
  if (!c) return '–'
  if (f === 'combined' || t === 'combined') return c + ' M+F'
  if (c.endsWith('U') && f && !t) return c + ' ' + f + '→?'
  if (f !== t && t) return c + ' ' + (f || '?') + '→' + t
  return c + (f || '')
}

export function routeText(r: Route, setup: Setup, scheme: Scheme) {
  const dirs = physical(r.movement_code, scheme)
  if (!dirs) return ''
  const { from, to } = dirs
  return [place(setup, from), r.from_stream && streamNames[r.from_stream], '→', place(setup, to),
    r.to_stream ? streamNames[r.to_stream] : r.from_stream ? 'ทางออกไม่ระบุ' : ''].filter(Boolean).join(' ')
}

export function routeProblem(r: Route, scheme: Scheme, site: Site) {
  const dirs = physical(r.movement_code, scheme)
  if (!dirs) return r.movement_code ? 'รหัสไม่ตรงระบบ' : 'รอจับคู่'
  if (!site.legs.includes(dirs.from) || !site.legs.includes(dirs.to)) return 'ไม่มีขานี้ในผัง'
  if (dirs.turn === 'U') {
    if (!site.uturns.includes(dirs.from) || site.type === 'segment') return 'ปิดทางกลับรถฝั่ง' + cardinals[dirs.from]
    if (hasFrontage(site,dirs.from) && !(r.from_stream && r.to_stream)) return 'เลือกคู่ทางเข้าและออก'
  }
  if (r.from_stream === 'F' && !hasFrontage(site,dirs.from)) return 'ไม่มีทางขนานขาเข้า '+dirs.from
  if (r.to_stream === 'F' && !hasFrontage(site,dirs.to)) return 'ไม่มีทางขนานขาออก '+dirs.to
  if (['uturn','segment'].includes(site.type) && !['T','U'].includes(dirs.turn)) return 'ไม่มีทางเลี้ยวในช่วงถนน'
  return ''
}

function defaultRoute(code:string, stream:Stream, scheme:Scheme, site:Site) {
  const d=physical(code,scheme)
  // A single-ended frontage has no implied exit onto a second frontage.
  if (d?.turn==='T' && !hasFrontage(site,d.to) && hasFrontage(site,d.from))
    return route(code,stream,'')
  return route(code,stream)
}

export function directionPad(config: Pick<Config, 'scheme' | 'site'>, streams?: [Stream,Stream]) {
  const { scheme, site } = config
  const columns: [Turn, Stream][] = []
  const junction = site.type === 'three_leg' || site.type === 'four_leg'
  if (junction) columns.push(['L',''])
  if (site.frontage && !streams) columns.push(['T','F'])
  columns.push(['T',site.frontage ? 'M' : ''])
  if (junction) columns.push(['R',''])
  if (site.uturns.length && site.type !== 'segment') columns.push(['U',site.frontage ? 'M' : ''])
  const rows = legs.filter(leg => site.legs.includes(leg)).map(leg => ({
    leg,
    cells: columns.map(([turn,stream]) => {
      const code = movementCode(leg, turn, scheme)
      const split = hasFrontage(site,leg)
      if (!streams && !split && stream==='F') return null
      const r = streams && site.frontage ? route(code, ...streams) :
        defaultRoute(code,split ? stream : '',scheme,site)
      return routeProblem(r, scheme, site) ? null : r
    }),
  }))
  return { columns, rows }
}

/** Show recorded road pairs on the diagram without changing the one-click shortcuts. */
export function roadRows(config: Pick<Config,'scheme'|'site'|'mapping'>,
  rows: ReturnType<typeof directionPad>['rows'], active?:Route) {
  if (!config.site.frontage) return rows
  const pairs = new Map<string,Map<string,Route>>()
  for (const r of config.mapping) {
    const turn = physical(r.movement_code,config.scheme)?.turn
    if (!inUse(r) || (turn!=='U' && turn!=='L') || routeProblem(r,config.scheme,config.site)) continue
    const routes = pairs.get(r.movement_code) ?? new Map<string,Route>()
    routes.set(routeKey(r),route(r.movement_code,r.from_stream,r.to_stream))
    pairs.set(r.movement_code,routes)
  }
  return rows.map(row=>({...row,cells:row.cells.flatMap(cell=>{
    const mapped = cell && pairs.get(cell.movement_code)
    if (!cell || !mapped) return [cell]
    if (active?.movement_code===cell.movement_code && !routeProblem(active,config.scheme,config.site)) {
      // Preview the neutral left-turn key alone. Its path may coincide with an F turn.
      if (!active.from_stream && physical(active.movement_code,config.scheme)?.turn==='L') return [active]
      mapped.set(routeKey(active),active)
    }
    return [...mapped.values()]
  })}))
}

/** Paste is an explicit operation. Unknown exits are not inferred from a legacy entry suffix. */
export function parseCode(value: string, config: Pick<Config,'scheme'|'site'>): Route | null {
  const token = value.toUpperCase().trim().replace(/\s+/g, '').replace(/->/g, '→')
  const m = token.match(/^([NEWS][NEWSULTR])(M\+F|[MF](?:→?[MF])?)?$/)
  if (!m || !physical(m[1],config.scheme)) return null
  const s = (m[2] || '').replace('→','')
  const match = s === 'M+F' ? route(m[1],'combined') : s.length===2 ?
    route(m[1],s[0] as Stream,s[1] as Stream) : defaultRoute(m[1],(s[0]||'') as Stream,config.scheme,config.site)
  return routeProblem(match, config.scheme, config.site) ? null : match
}

export function duplicateGroups(mapping: Mapping[]): number[][] {
  const groups = new Map<string, number[]>()
  mapping.forEach((m,i) => {
    if (!m.movement_code || !inUse(m)) return
    const k = routeKey(m) + '|' + (m.opening_id || '')
    if (!groups.has(k)) groups.set(k, [])
    groups.get(k)!.push(i)
  })
  return [...groups.values()].filter(rows => rows.length > 1)
}

export function nextBlank(mapping: Mapping[], index: number) {
  for (let step = 1; step < mapping.length; step++) {
    const i = (index + step) % mapping.length
    if (inUse(mapping[i]) && !mapping[i].movement_code) return i
  }
  return index
}

export function assign(mapping: Mapping[], index: number, r: Route) {
  return mapping.map((row,i) => i === index ? {
    ...row, ...r, opening_id:r.movement_code.endsWith('U') ? row.opening_id : undefined,
  } : row)
}

export function convertScheme(mapping: Mapping[], before: Scheme, after: Scheme) {
  return mapping.map(m => {
    const d = physical(m.movement_code, before)
    return d ? { ...m, movement_code: movementCode(d.from, d.turn, after) } : m
  })
}
