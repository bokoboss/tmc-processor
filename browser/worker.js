importScripts('/pyodide.js')

async function boot() {
  const [{Resvg, initWasm}, py, archive] = await Promise.all([
    import('/index.mjs'), loadPyodide({indexURL: new URL('/', location.href).href}),
    fetch('/studio.zip').then(r => r.arrayBuffer())
  ])
  await Promise.all([initWasm(fetch('/index_bg.wasm')), py.loadPackage(['pandas','matplotlib'])])
  py.unpackArchive(archive, 'zip', {extractDir:'/app'})
  const fontBuffers = ['Regular','Bold'].map(style =>
    py.FS.readFile('/app/src/tmc_processor/fonts/Sarabun-' + style + '.ttf'))
  self.raster = (svg, width, background) => {
    // RC4 rounds the output canvas up. resvg-js otherwise truncates its height.
    const sized = svg.replace(/width="(\d+)" height="(\d+)"/, (_, w, h) =>
      `width="${width}" height="${Math.ceil(width * h / w)}"`)
    const tree = new Resvg(sized, {background,
      font:{fontBuffers, defaultFontFamily:'Sarabun'}})
    try {
      const image = tree.render()
      try { return image.asPng() } finally { image.free() }
    } finally { tree.free() }
  }
  py.runPython("import sys, os\nos.environ['MPLBACKEND']='Agg'\nsys.path.insert(0,'/app/src')\nexec(open('/app/browser/bridge.py').read())")
  const dispatch = py.globals.get('dispatch')
  const artifact = py.globals.get('artifact')
  return async ({command, files, known}) => {
    const buffers = await Promise.all(files.map(async f => new Uint8Array(await f.arrayBuffer())))
    const result = JSON.parse(dispatch(JSON.stringify(command), buffers))
    const parts = {}
    self.attach = (key, name, data) => { parts[key] = {name, bytes:data.toJs()} }
    if (result.items) {
      const urls = [result.zip, ...result.items.flatMap(i => Object.values(i.downloads))]
      for (const url of urls) {
        const key = url?.split('/').pop()
        if (key && !known.includes(key)) artifact(key)
      }
    }
    self.attach = undefined
    return {result, parts}
  }
}

let ready
let queue = Promise.resolve()
onmessage = ({data}) => {
  queue = queue.then(async () => {
    ready ??= boot()
    const handle = await ready
    const reply = await handle(data)
    postMessage({id:data.id,...reply}, Object.values(reply.parts).map(p => p.bytes.buffer))
  }).catch(() => {
    postMessage({id:data.id, failed:true})
  })
}
