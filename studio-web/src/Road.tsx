import { useId } from 'react'
import type { Config, Leg, Route, Scheme, Site, Turn } from './model.ts'
import { place } from './model.ts'
import { bearing, directionPad, hasFrontage, physical, roadRows, routeKey, routeText, shortCode } from './traffic.ts'

const rad = (a:number) => a * Math.PI / 180
const round = (n:number) => Math.round(n * 100) / 100
const unit = (degrees:number) => [Math.cos(rad(degrees)), Math.sin(rad(degrees))]
const ink = (r: Route) => r.from_stream === 'F' ? '#ab4c14' : r.from_stream === 'M' ? '#07679b' : '#283e58'

/** The west-facing base is rotated clockwise. Tail and arrowhead track independent road bearings. */
export function TurnIcon({r,scheme,site}: {r: Route; scheme:Scheme;site:Site}) {
  const d = physical(r.movement_code,scheme)
  if (!d) return null
  const a = bearing(d.from,site), b = bearing(d.to,site)
  const offset = d.turn === 'L' ? 4 : d.turn === 'R' ? -4 : 0
  const angle = b - a - 180
  const [x,y] = unit(angle)
  const path = d.turn === 'U' ? 'M4 5H14A6.5 6.5 0 0 1 14 18H3M7 14L3 18L7 22' :
    'M2 ' + (12+offset) + 'H8Q12 ' + (12+offset) + ' ' + (12+x*3) + ' ' + (12+y*3) +
    'L' + (12+x*10) + ' ' + (12+y*10)
  return <svg aria-hidden="true" className="turn" viewBox="0 0 24 24" fill="none" stroke={ink(r)}
    strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <g transform={'rotate(' + (a+90) + ' 12 12)'}>
      <path d={path}/>
      {d.turn !== 'U' && <path transform={'rotate(' + angle + ' 12 12)'} d="M17 7L22 12L17 17"/>}
    </g>
  </svg>
}

// Distances from the centreline in an incoming arm's frame. Keep arrow paths
// and painted bands together so a split road never puts a turn on the divider.
const splitJunction = {
  edge:75, median:45, medianWidth:6, mainThrough:29, mainLeft:41, frontThrough:57, frontLeft:70,
}

function roadArrow(r:Route,turn:Turn,arm:{length:number;frontage:boolean;split:boolean},
  angle:number,dual:boolean,exitFrontage:boolean) {
  const {length:len,frontage,split} = arm
  const lanes = splitJunction
  const y = frontage && r.from_stream === 'F' ? (split ? -lanes.frontThrough : -52)
    : (split ? -lanes.mainThrough : -31)
  if (turn === 'L' && (frontage || exitFrontage)) {
    // Like A1, an unclassified left uses the outside slot and keeps its neutral code.
    const start = !frontage || r.from_stream === 'M' ? lanes.mainLeft : lanes.frontLeft
    const exit = !exitFrontage || r.to_stream === 'M' ? lanes.mainLeft : lanes.frontLeft
    const [dx,dy] = unit(angle)
    // On an acute corner the offset lane axes meet farther out. Leave room
    // for both tangents and keep the curve inside the shortest drawn arm.
    const corner = (Math.max(start,exit)-dx*Math.min(start,exit)) / Math.max(.01,-dy)
    const reach = Math.min(140, Math.max(lanes.edge, Math.ceil(corner)) + 34)
    const x = round(dx*reach + dy*exit), target = round(dy*reach - dx*exit)
    const bend = Math.min(26, round(Math.hypot(x+reach,target+start)*.48))
    return {
      path:`M${-len+9} ${-start} H${-reach} C${-reach+bend} ${-start} ${round(x-dx*bend)} ${round(target-dy*bend)} ${x} ${target}`,
      head:[x,target,angle],
    }
  }
  if (turn === 'U') {
    const entryF = r.from_stream === 'F', exitF = r.to_stream === 'F'
    const top = dual ? -(entryF ? 47 : 19) - (exitF ? 7 : 0) : entryF ? -13 : -7
    const bottom = dual ? (exitF ? 47 : 19) + (entryF ? 7 : 0) : exitF ? 13 : 7
    const bend = (dual ? -54 : -91) + (entryF ? 12 : 0) + (exitF ? 6 : 0)
    return {
      path:'M' + (-len+12) + ' ' + top + ' H' + bend + ' C' + (bend+38) + ' ' + top +
        ' ' + (bend+38) + ' ' + bottom + ' ' + bend + ' ' + bottom + ' H' + (-len+28),
      head:[-len+28,bottom,180],
    }
  }
  const vertical = turn === 'L' ? -41 : turn === 'R' ? (split ? -16 : -18) : dual ? y - 7 : y
  const end = turn === 'L' ? -62 : turn === 'R' ? -17 : dual ? -56 : -38
  const spread = turn === 'T' ? 15 : 35
  const [dx,dy] = unit(angle)
  const x2 = round(end+dx*spread), y2 = round(vertical+dy*spread)
  return {
    path:'M' + (-len+9) + ' ' + vertical + ' H' + (end-22) + ' Q' + end + ' ' + vertical +
      ' ' + x2 + ' ' + y2,
    head:[x2,y2,angle],
  }
}
type Cell = ReturnType<typeof directionPad>['rows'][number]
type RoadProps = {
  config: Config
  rows?: Cell[]
  explicitPair?: boolean
  active?: Route
  onAssign?: (r: Route) => void
  hover?: (r?: Route) => void
  compact?: boolean
}

function arm(leg: Leg, site: Site) {
  const b = bearing(leg,site)
  const [x,y] = unit(b-90)
  const length = 160 + Math.round(x*x*109)
  // Keep Thai vowels and tone marks clear of the compass markers after rotation.
  const horizontal = Math.abs(x) > .4
  const nameX = (length + 12)*x + (horizontal ? 24*Math.sign(x) : 20*x)
  const nameY = (length + 12)*y + (horizontal ? 25*y : 39*Math.sign(y))
  const align = horizontal ? (x > 0 ? 'start' : 'end') : 'middle'
  return {
    length, x, y, b, align, nameX, nameY, leg,
    extent: Math.abs(nameY) + 30,
  } as const
}

export default function Road({config,rows,explicitPair,active,onAssign,hover,compact}: RoadProps) {
  const { site, scheme, setup } = config
  const choices = rows || directionPad(config).rows
  const groups = explicitPair ? choices : roadRows(config,choices,active)
  const island = useId()
  const arms = groups.map(row => {
    const frontage = hasFrontage(site,row.leg)
    const split = frontage && (site.type==='four_leg' || site.type==='three_leg')
    const half = split ? splitJunction.edge : frontage ? 62 : 47
    const median = split ? splitJunction.median : 37
    const divider = split ? splitJunction.medianWidth : 8
    return { ...arm(row.leg,site), cells:row.cells,frontage,split,half,median,divider,outer:median+divider+1 }
  })
  const stop = arms.some(a=>a.split) ? splitJunction.edge : 57
  const height = Math.max(125,...arms.map(a => a.extent))
  const width = Math.max(303,...arms.map(a => Math.abs(a.nameX)+Math.min(276,place(setup,a.leg).length*16+32)))
  const dual = site.type === 'uturn'
  const through = site.type === 'segment'
  const key = active && routeKey(active)
  return <svg className={'road' + (compact ? ' compact' : '')} viewBox={[-width,-height,width*2,height*2].join(' ')}
    aria-label="ผังปริมาณจราจร A1" role={onAssign ? 'group' : 'img'}>
    <defs><pattern id={island} patternUnits="userSpaceOnUse" width="6" height="6">
      <path d="M-2 2L2 -2M0 6L6 0M4 8L8 4" fill="none" stroke="#b5bfcd" strokeWidth="1.1"/>
    </pattern></defs>
    {arms.map(a => {
      const {half,median,divider,outer} = a
      return <g key={a.leg} data-arm={a.leg} transform={'rotate('+(a.b+90)+')'}>
      <rect x={-a.length} y={-half} width={a.length} height={half*2} fill="#edf1f6"/>
      {[-1,1].map(s => <g key={s}>
        <path d={'M'+(-a.length)+' '+(s*half)+' H'+(-stop)} stroke="#bfc9d6" strokeWidth="1.5"/>
        <rect x={-a.length} y={s < 0 ? 1-median : 21} width={a.length-stop-1} height={median-22} rx="2" fill="#d8edf8"/>
        {a.frontage && <>
          <rect x={-a.length} y={s<0?2-half:outer} width={a.length-stop} height={half-outer-2} fill="#ffead1"/>
          <rect x={-a.length} y={s<0?-median-divider:median} width={a.length-stop} height={divider} fill={'url(#'+island+')'}/>
        </>}
      </g>)}
      <path d={'M'+(-a.length)+' 0 H'+(-stop-4)} stroke="#ced5de" strokeWidth="3"/>
    </g>})}
    {through && <path d="M0 -63V63" stroke="#8294a9" strokeWidth="2.4" strokeDasharray="7 5"
      transform={'rotate(' + ((arms[0]?.b ?? 270)+90) + ')'}/>}
    {arms.map(a => <g key={a.leg}>
      <circle cx={(a.length+12)*a.x} cy={(a.length+12)*a.y} r="11.5" fill="#233955"/>
      <text x={(a.length+12)*a.x} y={(a.length+12)*a.y+5} textAnchor="middle" fontSize="15" fontWeight="700" fill="#fff">{a.leg}</text>
      <text x={a.nameX} y={a.nameY+8} textAnchor={a.align} fontSize="25" fontWeight="700" fill="#203651">
        <title>{place(setup,a.leg)}</title>
        {place(setup,a.leg).length>16 ? place(setup,a.leg).slice(0,15)+'…' : place(setup,a.leg)}
      </text>
      <g transform={'rotate('+(a.b+90)+')'}>
        {a.cells.map((r,index)=>({r,index})).sort((a,b) =>
          Number(!!a.r && routeKey(a.r)===key) - Number(!!b.r && routeKey(b.r)===key)
        ).map(({r,index}) => {
          if (!r) return null
          const d = physical(r.movement_code,scheme)!
          const angle = bearing(d.to,site)-a.b-180
          const {path,head:[x,y,t]} = roadArrow(r,d.turn,a,angle,dual,hasFrontage(site,d.to))
          const selected = routeKey(r) === key
          const stroke = ink(r)
          const end = r.to_stream === 'F' ? '#ab4c14' : r.to_stream === 'M' ? '#07679b' : stroke
          const a11y = shortCode(r)+' · '+routeText(r,setup,scheme)
          const mark = a.frontage && d.turn === 'T' && ['M','F'].includes(r.from_stream)
          return <g key={index} className={'path' + (selected ? ' focus' : '')}
            role={onAssign ? 'button' : undefined} tabIndex={onAssign ? 0 : undefined}
            aria-label={onAssign ? 'ลูกศร '+a11y : undefined}
            data-key={shortCode(r)} opacity={active && !selected ? .33 : 1}
            onClick={onAssign && (()=>onAssign(r))}
            onKeyDown={ev => { if (onAssign && ['Enter',' '].includes(ev.key)) {ev.preventDefault(); onAssign(r)} }}
            onPointerEnter={()=>hover?.(r)} onPointerLeave={()=>hover?.()}
            onFocus={()=>hover?.(r)} onBlur={()=>hover?.()}>
            <title>{a11y}</title>
            <path d={path} fill="none" stroke="transparent" strokeWidth="13"/>
            <path d={path} fill="none" stroke="white" strokeWidth={selected ? 10 : 7}/>
            <path d={path} fill="none" stroke={stroke} strokeWidth={selected ? 5.5 : r.from_stream ? 4.5 : 2.6} strokeLinecap="round"/>
            <path d="M7 0L-7 -6L-5 0L-7 6Z" transform={'translate('+x+' '+y+') rotate('+t+')'} fill={end}/>
            {mark && <g transform={'translate('+(-a.length+28)+' '+y+') rotate('+(-a.b-90)+')'}>
              <rect x="-9" y="-9" width="18" height="18" rx={r.from_stream==='M'?9:3} fill={stroke}/>
              <text x="0" y="5" textAnchor="middle" fill="#fff" fontSize="14" fontWeight="700">{r.from_stream}</text>
            </g>}
          </g>
        })}
      </g>
    </g>)}
  </svg>
}
