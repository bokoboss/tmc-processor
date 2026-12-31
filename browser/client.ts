import type { Workspace, Detail } from '../studio-web/src/model.ts'

export class RequestError extends Error {
  constructor(message: string, public status: number) { super(message) }
}
export const errorText = (err: unknown) => err instanceof RequestError
  ? err.message : 'เปิดระบบในเบราว์เซอร์ไม่สำเร็จ โปรดโหลดหน้าใหม่'

const worker = new Worker('/worker.js')
const links = new Map<string, FileLink>()
type FileLink = {url:string, name:string}
type Reply = {result: Workspace & {conflict?:boolean}, id:number, failed?:boolean,
  parts: Record<string,{name:string,bytes:Uint8Array<ArrayBuffer>}>}
const pending = new Map<number,{resolve:(v:Workspace)=>void, reject:(err:Error)=>void}>()
let seq = 0
let stopped = false

worker.onerror = () => {
  stopped = true
  for (const job of pending.values()) job.reject(new Error())
  pending.clear()
}
worker.onmessage = ({data:{id,result,parts,failed}}:MessageEvent<Reply>) => {
  const job = pending.get(id)!
  pending.delete(id)
  if (failed) return job.reject(new Error())
  if (result.conflict) return job.reject(new RequestError('ข้อมูลเปลี่ยนแล้ว',409))
  if (result.items) {
    const used = new Set<string>()
    function local(path:string) {
      const key = path.split('/').pop()!
      used.add(key)
      if (!links.has(key)) {
        const {name,bytes} = parts[key]
        const type = name.endsWith('.png') ? 'image/png' : 'application/octet-stream'
        links.set(key,{name,url:URL.createObjectURL(new Blob([bytes],{type}))})
      }
      return links.get(key)!.url
    }
    if (result.zip) result.zip = local(result.zip)
    for (const item of result.items) {
      for (const [key,path] of Object.entries(item.downloads)) item.downloads[key] = local(path)
    }
    for (const [key,link] of links) if (!used.has(key)) {
      URL.revokeObjectURL(link.url)
      links.delete(key)
    }
  }
  job.resolve(result)
}

function request(command:object, files:File[] = []) {
  return new Promise<Workspace>((resolve,reject) => {
    if (stopped) return reject(new Error())
    const id = ++seq
    pending.set(id,{resolve,reject})
    worker.postMessage({id,command,files,known:[...links.keys()]})
  })
}
export const readState = () => request({op:'state'})
export const readSheet = (id:string,name:string) =>
  request({op:'detail',id,name}) as unknown as Promise<Detail>
export function write(path:string, revision:number, data:FormData | object) {
  if (!(data instanceof FormData)) return request({...data,revision})
  const files = data.getAll(path==='import'?'files':'file') as File[]
  if (files.length>24 || files.some(f=>f.size>24*1024**2) ||
      files.reduce((n,f)=>n+f.size,0)>96*1024**2)
    return Promise.reject(new RequestError('ขนาดหรือจำนวนไฟล์เกินกำหนด',413))
  return request({op:path,revision,names:files.map(f=>f.name),
    batch:data.get('batch')==='true',id:data.get('id')},files)
}
document.addEventListener('click', event => {
  const a = event.target instanceof Element && event.target.closest('a[download]')
  if (a instanceof HTMLAnchorElement) {
    for (const link of links.values()) if (link.url===a.href) a.download = link.name
  }
},true)
export function download(url:string) {
  const a = document.createElement('a')
  a.href = url
  a.download = ''
  document.body.appendChild(a)
  a.click()
  a.remove()
}
