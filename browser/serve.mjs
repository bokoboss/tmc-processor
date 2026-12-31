// Loopback only. Serve the built assets with the Pages response headers.
import {createServer} from 'node:http'
import {readFileSync} from 'node:fs'
import {extname} from 'node:path'
const root = new URL('../dist/browser/', import.meta.url)
const types = {'.wasm':'application/wasm','.css':'text/css','.html':'text/html; charset=utf-8',
  '.js':'text/javascript','.mjs':'text/javascript','.svg':'image/svg+xml','.png':'image/png',
  '.ttf':'font/ttf','.json':'application/json'}
const headers = Object.fromEntries(readFileSync(new URL('_headers',root),'utf8').trim().split(/\r?\n/).slice(1)
  .map(line=>line.trim().split(/: (.*)/).slice(0,2)))
createServer((req,res)=>{
  const path = req.url==='/'?'index.html':req.url.slice(1)
  if (!['GET','HEAD'].includes(req.method) || !/^(assets\/)?[\w.-]+$/.test(path) || path.includes('..')) {
    res.writeHead(400).end()
    return
  }
  try {
    const body = readFileSync(new URL(path,root))
    res.writeHead(200,{...headers,'Content-Type':types[extname(path)] || 'application/octet-stream'})
    res.end(body)
  } catch { res.writeHead(404).end() }
}).listen(8795,'127.0.0.1',()=>console.log('http://127.0.0.1:8795/'))
