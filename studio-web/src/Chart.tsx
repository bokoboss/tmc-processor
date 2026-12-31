import { useId } from 'react'
import type { Hour, Periods } from './model.ts'
import { number } from './model.ts'

const times = (s:string) => Number.parseInt(s,10)
const label = (value:string) => {
  const h = times(value)
  const digit = (a:number) => String(a).padStart(2,'0')
  return Number.isFinite(h) ? digit(h)+'–'+digit((h+1)%24) : value
}

export function Hourly({data,unit='count',windows,selection,line=false}: {
  data: Hour[]; unit?:'count'|'pcu'; windows?:Periods; selection?:Partial<Periods>; line?:boolean
}) {
  const id = useId()
  const count = data.length
  if (!count) return <div className="empty">ไม่มีข้อมูลรายชั่วโมง</div>
  const highest = Math.max(1,...data.map(row=>row[unit] ?? 0))
  const scale = Math.pow(10,Math.floor(Math.log10(highest/4)))
  const step = Math.max(1,Math.ceil(highest/4/scale)*scale)
  const w = Math.max(line?610:750,55*count+56), h = line ? 164 : 285
  const dx = (w-67) / count
  const bottom = h-32
  const y = (n:number) => bottom - n/(step*4)*(bottom-29)
  const x = (i:number) => 57+(i+.5)*dx
  const points = data.map((r,i)=>x(i)+','+y(r[unit]??0))
  function range(value:string) {
    const hour = times(value)
    if (windows) for (const k of ['AM','PM'] as const) {
      if (hour >= times(windows[k][0]) && hour < times(windows[k][1])) return k
    }
  }
  return <div className={'chart scroll-x ' + (line?'line-chart':'')}>
    <svg role="img" aria-label={'กราฟรายชั่วโมง หน่วย'+(unit === 'count'?'คัน':'PCU')} viewBox={'0 0 '+w+' '+h}
      style={{minWidth: Math.max(350,count*39)}}>
      <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor="#466daa" stopOpacity=".25"/>
        <stop offset="1" stopColor="#466daa" stopOpacity=".025"/>
      </linearGradient></defs>
      {!line && data.map((r,i) => {
        const k = range(r.hour)
        return k && <rect key={i} x={x(i)-dx/2} y="8" width={dx+0.4} height={bottom-8} fill={k==='AM'?'#edf3fa':'#fbf5eb'}/>
      })}
      {[0,1,2,3,4].map(n=><g key={n}>
        <path d={'M54 '+y(n*step)+' H'+(w-6)} stroke={n?'#cfd8e5':'#b5c2d3'} strokeDasharray={n?'3 4':''}/>
        <text x="48" y={y(n*step)+4} textAnchor="end" fill="#5e6d81">{number(n*step)}</text>
      </g>)}
      {line && <>
        <polygon points={points.join(' ')+' '+x(count-1)+','+bottom+' '+x(0)+','+bottom} fill={'url(#'+id+')'}/>
        <polyline points={points.join(' ')} fill="none" stroke="#355784" strokeWidth="2.5"/>
      </>}
      {data.map((r,i) => {
        const k = range(r.hour)
        const active = k && selection?.[k] && times(selection[k][0])===times(r.hour)
        const color = k === 'AM' ? active ? '#233f6c' : '#6486b6' : k === 'PM' ? active ? '#9a6723' : '#cfa969' : '#bbc7d8'
        const v = r[unit]??0
        return <g key={i}>
          <title>{label(r.hour)} น. · {number(v,3)} {unit==='count'?'คัน':'PCU'}</title>
          {line ? <circle cx={x(i)} cy={y(v)} r="4" fill="#fff" stroke="#355784" strokeWidth="2.2"/> :
            <rect x={x(i)-dx*.30} y={y(v)} rx="4" width={dx*.60} height={bottom-y(v)} fill={color}/>}
          <text x={x(i)} y={y(v)-10} textAnchor="middle" fill={active?color:'#233b5f'}
            fontWeight={line || active ? 700 : 400}>{number(v)}</text>
          <text x={x(i)} y={bottom+21} textAnchor="middle" fontWeight={active?700:400}
            fill={active?'#18365e':'#586b85'}>{label(r.hour)}</text>
        </g>
      })}
    </svg>
  </div>
}
