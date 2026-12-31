import {$, api, clamp, readJSON, toast} from './ui.js'
import {fit, geometry} from './draw.js'

const editor = $('editor'), canvas = $('geometry')
let source, run, config, tool, drag, url, onComplete, submitting=false
const history = []
const profileDefaults = {detail:false,crowd:false,steady:false,guard:false}
const status = message => { $('editStatus').textContent=message }
const savedKey = ()=>'storeflow-camera-'+run.config.id
const paint = () => geometry(source,config)

function validate(cfg) {
  const {line,zone} = cfg
  for (const key of Object.keys(profileDefaults)) {
    if (key in cfg && typeof cfg[key] !== 'boolean') throw new Error(key+' must be true or false.')
  }
  if (cfg.guard && cfg.steady) throw new Error('Choose either Guard or Steady.')
  if (!Array.isArray(line) || line.length!==2) throw new Error('Select both line endpoints.')
  if (cfg.lane_height!=null) {
    if (!cfg.guard || (cfg.anchor??1)!==1 || !Number.isFinite(cfg.lane_height) || cfg.lane_height<.12 || cfg.lane_height>.60)
      throw new Error('Lane assist needs Guard, a foot anchor and a band height from 12 to 60%.')
    const [[x,y],[u,v]]=line
    if (Math.abs(y-v)>.02 || Math.abs(u-x)<.10 || Math.abs(u-x)>.40 || Math.min(y,v)<cfg.lane_height)
      throw new Error('Use a level gate spanning 10–40% of the frame with room above it.')
  }
  if (!Array.isArray(zone) || zone.length<3 || zone.length>32) throw new Error('Select 3 to 32 zone corners.')
  for (const p of line.concat(zone)) {
    if (!Array.isArray(p) || p.length!==2 || !p.every(v=>Number.isFinite(v) && v>=0 && v<=1))
      throw new Error('Use coordinate pairs between 0 and 1.')
  }
  if (Math.hypot(line[0][0]-line[1][0],line[0][1]-line[1][1]) < .02) throw new Error('Line is too short.')
  const cross = ([x,y],[u,v],[a,b])=>(u-x)*(b-y)-(v-y)*(a-x)
  const edges = zone.map((p,i)=>[p,zone[(i+1)%zone.length]])
  if (new Set(zone.map(String)).size!==zone.length ||
      Math.abs(edges.reduce((n,[a,b])=>n+cross([0,0],a,b),0)) < .0002)
    throw new Error('Zone needs distinct corners and a larger area.')
  for (let i=0;i<edges.length;i++) {
    const [a,b]=edges[i]
    for (let j=i+2;j<edges.length;j++) {
      if (i===0 && j===edges.length-1) continue
      const [c,d]=edges[j]
      if ([0,1].some(k=>Math.max(a[k],b[k])<Math.min(c[k],d[k]) || Math.max(c[k],d[k])<Math.min(a[k],b[k]))) continue
      if (cross(a,b,c)*cross(a,b,d)<=0 && cross(c,d,a)*cross(c,d,b)<=0) throw new Error('Zone edges must not intersect.')
    }
  }
  if (!Number.isInteger(cfg.threshold) || cfg.threshold<1 || cfg.threshold>1000 ||
    !Number.isFinite(cfg.hold) || cfg.hold<0 || cfg.hold>3600 ||
    (cfg.initial!=null && (!Number.isInteger(cfg.initial) || cfg.initial<0))) throw new Error('Check threshold, hold time and starting count.')
  return cfg
}

function sync() {
  $('coordsLine').value = JSON.stringify(config.line)
  $('coordsZone').value = JSON.stringify(config.zone)
  $('drawLine').setAttribute('aria-pressed',String(tool==='line'))
  $('drawZone').setAttribute('aria-pressed',String(tool==='zone'))
  $('undo').disabled = !history.length
  $('flip').disabled = config.line.length!==2
  $('guidance').textContent = tool==='line'?'Tap both ends of the counting line. The arrow marks the positive direction.':
    tool==='zone'?'Tap each corner in order. Select Draw zone again to finish.':
    'Drag a point to adjust it. Mint marks the counting line. Blue marks the zone.'
  status('')
  paint()
}

function load(next) {
  config=structuredClone(next)
  tool = null
  history.length = 0
  for (const key of ['threshold','hold','initial']) $(key).value = config[key] ?? ''
  $('coverage').checked = config.coverage
  $(config.guard?'guard':config.steady?'steady':'standard').checked = true
  $('assist').checked = config.lane_height != null
  $('bandHeight').value = +(100*(config.lane_height??.33)).toFixed(4)
  lanePreview()
  $('crowd').checked = !!(config.detail && config.crowd)
  $('crowd').indeterminate = !!config.detail !== !!config.crowd
  updateProfile()
  $('displayName').value = config.name
  sync()
}

function remember() {
  history.push(structuredClone({line:config.line,zone:config.zone,tool}))
  if (history.length>64) history.shift()
}

function select(next) {
  if (tool===next) {tool=null;sync();return}
  remember()
  tool=next
  config[next]=[]
  sync()
}

function coords(event, bounds=false) {
  const r=canvas.getBoundingClientRect(), f=fit(canvas,source)
  const pos=[(event.clientX-r.left-f.x)/f.width,(event.clientY-r.top-f.y)/f.height]
  if (pos.some(n=>!Number.isFinite(n) || (!bounds && (n<0 || n>1)))) return null
  return pos.map(n=>Number(clamp(n).toFixed(6)))
}

canvas.onpointerdown = e=>{
  const p=coords(e)
  if (!p || drag || !e.isPrimary) return
  if (tool) {
    if (tool==='zone' && config.zone.length>=32) return status('The maximum is 32 corners.')
    remember()
    config[tool].push(p)
    if (tool==='line' && config.line.length===2) tool=null
    sync()
    return
  }
  const {width,height}=fit(canvas,source)
  let min=22
  for (const key of ['line','zone']) config[key].forEach(([x,y],i)=>{
    const distance=Math.hypot((x-p[0])*width,(y-p[1])*height)
    if (distance<min) {min=distance;drag={key,i}}
  })
  if (drag) {remember();canvas.setPointerCapture(e.pointerId)}
}
canvas.onpointermove = e=>{
  if (!drag || !e.isPrimary) return
  config[drag.key][drag.i]=coords(e,true)
  sync()
}
canvas.onpointercancel = canvas.onlostpointercapture = canvas.onpointerup = ()=>{drag=null}
$('drawLine').onclick = ()=>select('line')
$('drawZone').onclick = ()=>select('zone')
$('flip').onclick = ()=>{remember();config.line.reverse();sync()}
$('undo').onclick = ()=>{
  const last=history.pop()
  if (!last) return
  tool=last.tool
  config.line=last.line
  config.zone=last.zone
  sync()
}
function lanePreview() {
  config.guard = $('guard').checked
  config.steady = $('steady').checked
  const enabled = config.guard && $('assist').checked
  $('laneSettings').hidden = !config.guard
  $('laneHelp').hidden = $('bandLabel').hidden = !enabled
  if (enabled) config.lane_height = $('bandHeight').valueAsNumber/100
  else delete config.lane_height
  paint()
}
for (const key of ['standard','steady','guard','assist','bandHeight']) $(key).oninput=lanePreview

function updateProfile() {
  $('customProfile').hidden = !$('crowd').indeterminate
  $('customProfile').textContent = config.detail ?
    'Imported YOLOX-M with standard tracking.' : 'Imported YOLOX-Tiny with motion tracking.'
}
$('crowd').onchange = updateProfile
const defaults = ()=>$('uploadPanel').hidden ? run.config : {
  ...run.config,name:'Local recording',coverage:false,initial:null,synthetic:false,lane_height:null,...profileDefaults
}
$('reset').onclick = ()=>load(defaults())
$('applyCoords').onclick = ()=>{
  try {
    const update={...config,line:JSON.parse($('coordsLine').value),zone:JSON.parse($('coordsZone').value)}
    validate(update)
    remember()
    config=update
    tool=null
    sync()
  } catch(e) {status(e.message)}
}
$('import').onclick = ()=>$('configFile').click()
$('configFile').onchange = async e=>{
  const file=e.target.files[0]
  if (!file) return
  try {
    if (file.size>65536) throw new Error('Choose a JSON file smaller than 64 KiB.')
    const data=JSON.parse(await file.text())
    const base={...defaults(),...profileDefaults}
    const merged=Object.fromEntries(Object.keys(base).map(k=>[k,data[k]??base[k]]))
    if(data.lane_height!=null) merged.lane_height=data.lane_height
    else delete merged.lane_height
    if (data.initial===null) merged.initial=null
    load(validate(merged))
  } catch(e) {status('Cannot load configuration. '+e.message)}
  e.target.value=''
}

async function settings() {
  for (const key of ['threshold','hold','initial']) {
    if (!$(key).checkValidity()) throw new Error('Enter a valid '+key+' value.')
    config[key]=$(key).value==='' ? null : $(key).valueAsNumber
  }
  lanePreview()
  config.steady=$('steady').checked
  config.guard=$('guard').checked
  config.coverage=$('coverage').checked
  if (!$('uploadPanel').hidden && !$('crowd').indeterminate) {
    config.crowd=config.detail=$('crowd').checked
  }
  config.name=$('displayName').value.trim()
  if (!config.name) throw new Error('Enter a camera name.')
  if ($('coordsLine').value!==JSON.stringify(config.line) || $('coordsZone').value!==JSON.stringify(config.zone))
    throw new Error('Apply your edited coordinates before saving.')
  // A reused sample calibration must never mark an uploaded recording as synthetic.
  const data=validate({...config,synthetic:!$("uploadPanel").hidden && $("syntheticInput").checked})
  if (api) return readJSON('/api/v1/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
  return data
}

$('save').onclick = async ()=>{
  try {
    const data=await settings()
    const link=document.createElement('a')
    link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
    link.download='camera.json'
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),1500)
    status('Saved for the next analysis.')
  } catch(e) {status(e.message)}
}
$('remember').onclick = async ()=>{
  try {
    localStorage.setItem(savedKey(),JSON.stringify(await settings()))
    editor.close()
    toast('Calibration saved on this device. Recorded results are unchanged.')
  } catch(e) {status(e.message)}
}

$('clip').onchange = ()=>{
  const file=$('clip').files[0]
  if (!file) return
  $('submit').disabled=true
  if (!/\.mp4$/i.test(file.name) || !file.size || file.size>512*1024*1024) return status('Use a nonempty MP4 up to 512 MiB.')
  if (url) URL.revokeObjectURL(url)
  source=$('source')
  source.onloadeddata = ()=>{
    if (!source.duration || source.duration>600) return status('Select a clip of up to 10 minutes.')
    sync()
    $('submit').disabled=false
  }
  source.onerror = ()=>status('Cannot decode this MP4. Check the recording and video codec.')
  source.src=url=URL.createObjectURL(file)
}

$('submit').onclick = async ()=>{
  if (submitting) return
  submitting=true
  $('submit').disabled = true
  $('clip').disabled = true
  try {
    const body=new FormData()
    body.append('file',$('clip').files[0])
    body.append('config',JSON.stringify(await settings()))
    status('Submitting recording to the local analyzer…')
    const {id}=await readJSON('/api/v1/runs',{method:'POST',body})
    const base='/api/v1/runs/'+encodeURIComponent(id)
    let failures=0
    while (true) {
      let state
      try {
        const options=AbortSignal.timeout ? {signal:AbortSignal.timeout(15000)} : {}
        state=await readJSON(base,options)
        failures=0
      } catch (error) {
        // Retry only status reads. Repeating the multipart upload would duplicate a run.
        if (++failures>3) throw new Error('Lost progress for run '+id+'. Reopen with ?run='+id+' after the service recovers.')
        status('Reconnecting to run '+id+'…')
        await new Promise(resolve=>setTimeout(resolve,1000*failures))
        continue
      }
      if (state.status==='error') throw new Error(state.error || 'Analysis failed.')
      if (state.status==='complete') break
      status('Run '+id+' · '+Math.round(state.progress??0)+'% processed')
      await new Promise(resolve=>setTimeout(resolve,1000))
    }
    const result=await readJSON(base+'/replay')
    if (!editor.open) {toast('Run '+id+' completed. Reopen it with ?run='+id);return}
    editor.close()
    await onComplete(result)
  } catch(e) {if (editor.open) status(e.message);else toast(e.message)}
  finally {submitting=false;$('submit').disabled=false;$('clip').disabled=false}
}

new ResizeObserver(()=>{if (editor.open) paint()}).observe(canvas)
editor.onclose = ()=>{
  if (url) URL.revokeObjectURL(url)
  url=null
  $('source').removeAttribute('src')
  $('clip').value=''
  $('syntheticInput').checked=false
}
export function openEditor(item,upload,done) {
  if (submitting) return toast('A local analysis is already running.')
  source=$('video')
  run=item
  onComplete=done
  $('editorTitle').textContent=upload?'Analyze an MP4':'Calibrate camera'
  $('editIntro').textContent=upload?'Choose a local clip up to ten minutes, then adjust both rules on its first frame.':
    'Preview the next analysis. Saved settings do not change recorded results.'
  $('uploadPanel').hidden=$('submit').hidden=!upload
  $('remember').hidden=upload
  $('submit').disabled=true
  editor.showModal()
  editor.scrollTop=0
  let saved
  try {
    const local=localStorage.getItem(savedKey())
    if (local) saved=validate(JSON.parse(local))
  } catch {}
  load(saved && !upload ? saved : defaults())
  if (saved && !upload) status('Loaded your saved settings. Reset restores the recorded rules.')
}
