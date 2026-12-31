import {$,api,esc,clock,credits,readJSON,indexAt,clamp} from './ui.js'

let timer, session=0, current, lastImages={}, t=0
const names={stopped:'Publisher stopped', gap:'Gap detected', restored:'Source restored', recovery:'First frame back'}
const missing=['offline','reconnecting','stale']
const stateClass=s=>missing.includes(s)?'red':s==='online'?'mint':'gold'
const seconds=n=>Number.isFinite(n)?n.toFixed(2)+' s':'—'

function feed(id, camera) {
  return '<section class="panel"><div class="row"><h2>'+esc(camera.name)+'</h2><b id="'+id+'State"></b></div>'+
    '<div class="feed"><img alt="Latest camera frame" hidden id="'+id+'Img"><canvas id="'+id+'Sprite" width="480" height="270"></canvas>'+
    '<div class="empty" id="'+id+'Missing">Waiting for a frame</div><span class="hud" id="'+id+'Time" hidden></span></div>'+
    '<div class="caption" id="'+id+'Caption"></div><div class="caption" id="'+id+'Stats"></div></section>'
}

function updateCamera(id, camera, live) {
  const f=camera.frames[indexAt(camera.frames,t)]
  const stale=live && Date.now()-Date.parse(current.updated_utc)>7500
  const state=stale ? 'stale' : live ? camera.state : f?.state || 'starting'
  const known=state==='online' && f
  $(id+'State').className=stateClass(state)
  $(id+'State').textContent=state[0].toUpperCase()+state.slice(1)
  const passage=current.source==='loopback-recordings' || current.mode==='recorded'
  $(id+'Caption').innerHTML = id==='door' && passage ?
    '<span>Along arrow <b>'+esc(f?.entries??'—')+'</b></span><span>Against arrow <b>'+esc(f?.exits??'—')+'</b></span>'+
    '<span>Visible <b>'+esc(known?f.visible:'—')+'</b></span>' :
    id==='door'?
    '<span>Confirmed in <b>'+esc(f?.entries??'—')+'</b></span><span>Out <b>'+esc(f?.exits??'—')+'</b></span>'+
    '<span>Occupancy '+(!known || f.occupancy==null ? '<b class="gold">Unknown</b>' : '<b>'+f.occupancy+' est.</b>')+'</span>':
    '<span>In zone <b>'+esc(known?f.queue:'—')+'</b></span><span>Peak <b>'+esc(f?.peak??'—')+'</b></span>'+
    '<span>Visible <b>'+esc(known?f.visible:'—')+'</b></span>'
  $(id+'Stats').textContent=(f?.processed??0)+' frames · '+(f?.dropped??0)+' dropped · Epoch '+(f?.epoch??'—')
  const empty=$(id+'Missing'), image=$(id+'Img'), canvas=$(id+'Sprite'), time=$(id+'Time')
  time.hidden=image.hidden=canvas.hidden=true
  empty.hidden=false
  if (!known) {
    empty.textContent=missing.includes(state)?'Signal lost · No frame available':'No current frame'
    return
  }
  if (live) {
    const node=new Image()
    const checkpoint=session
    empty.textContent='Fetching latest image…'
    node.onload=()=>{
      if (session!==checkpoint || t!==f.t && current.cameras[id].frames.at(-1)?.t!==f.t) return
      if (!image.isConnected || current.cameras[id].state!=='online') return
      image.src=node.src
      time.textContent='Latest image · '+new Date(f.utc).toISOString().slice(11,19)+' UTC'
      time.hidden=image.hidden=false
      empty.hidden=true
    }
    node.onerror=()=>{empty.textContent='Image unavailable'}
    node.src='/api/v1/live/'+id+'.jpg?t='+encodeURIComponent(f.t)
    return
  }
  const sprite=camera.sprites?.[indexAt(camera.sprites||[],t)]
  if (!sprite || t-sprite.t>1.3 || !lastImages[id]) {
    empty.textContent='No saved frame at this time · Metrics only'
    return
  }
  const ctx=canvas.getContext('2d')
  ctx.drawImage(lastImages[id],(sprite.cell%5)*480,Math.floor(sprite.cell/5)*270,480,270,0,0,480,270)
  time.textContent='Frame · '+clock(sprite.t,true)
  time.hidden=canvas.hidden=false
  empty.hidden=true
}

function at(value) {
  t=clamp(value,0,current.duration)
  const live=current.mode==='live'
  for (const id of ['door','queue']) {
    if (current.cameras[id]) updateCamera(id,current.cameras[id],live)
  }
  $('healthTime').value=t
  $('healthTime').style.setProperty('--progress',(100*t/current.duration)+'%')
  $('healthClock').textContent=clock(t,true)+' / '+clock(current.duration,true)
  const i=indexAt(current.timeline,t), last=current.timeline[i]
  for (const b of $('timeline').querySelectorAll('button')) {
    b.setAttribute('aria-current',String(+b.dataset.index===i))
  }
  $('drillNote').textContent=last ? last.detail : 'No signal loss observed yet.'
}

function display(data, watching, exportMenu) {
  current=data
  const {summary:s,cameras,timeline}=data
  const loopback=data.source==='loopback-recordings' || data.mode==='recorded'
  credits(...(loopback && !data.synthetic ? Object.keys(cameras) : []))
  $('mode').textContent=data.mode==='recorded'?'RTSP loopback replay':
    (loopback?'RTSP loopback · ':'')+(data.mode==='live'?'Live monitor':'Ended run')
  $('run').textContent='Run '+data.id+' · '+data.started_utc+' · '+(data.mode==='live'?'Last update '+data.updated_utc:'Recorded evidence')
  $('monitor').innerHTML='<div class="feed-row">'+['door','queue'].filter(k=>cameras[k]).map(k=>feed(k,cameras[k])).join('')+'</div>'+
    '<section class="panel" id="drill"><div class="row"><h2>RTSP continuity</h2><small>'+
    (watching?'Latest frames only':'Sampled frames near interruption')+'</small></div>'+
    '<div id="timeline">'+timeline.map((e,i)=>'<button data-index="'+i+'" title="'+esc(e.detail)+'"'+(data.mode==='live'?' disabled':'')+'><time>'+
      clock(e.t,true)+'</time>'+esc(names[e.kind]||e.kind)+'</button>').join('')+'</div>'+
    '<div class="controls"><span id="healthClock" class="mono"></span><input id="healthTime" type="range" min="0" step="0.01" max="'+data.duration+
      '" aria-label="Inspect stream health"'+(data.mode==='live'?' disabled':'')+'></div><p id="drillNote"></p>'+
    '<div id="drillSummary" class="caption"><span>Source down <b>'+seconds(s.source_down_s)+'</b></span> · <span>Observed outage <b>'+
      seconds(s.offline_s)+'</b></span> · <span>Reconnect <b>'+seconds(s.reconnect_s)+'</b></span> · <span>Other feed <b>'+
      esc(s.other_frames??'—')+' frames</b> while down</span></div></section>'
  $('timeline').onclick=e=>{
    const selected=timeline[e.target.closest('button')?.dataset.index]
    if (selected) at(selected.t)
  }
  $('healthTime').oninput=e=>at(+e.target.value)
  $('watch').hidden=!api || (watching && data.mode==='live')
  $('snapshot').hidden=!watching
  exportMenu('Stream health',[[watching?'/api/v1/live.json':'sample/live.json','Trace JSON','pulse']])
  const gap=timeline.find(e=>e.kind==='gap')
  at(watching ? data.duration : gap?.t??0)
}

export function closeHealth() {
  session++
  clearTimeout(timer)
  lastImages={}
}

export async function openHealth(exportMenu,watching=false) {
  closeHealth()
  const checkpoint=session
  credits()
  $('monitor').textContent='Loading measurements…'
  $('watch').onclick=()=>openHealth(exportMenu,true)
  $('snapshot').onclick=()=>openHealth(exportMenu,false)
  async function getData() {
    try {
      const data=await readJSON(watching?'/api/v1/live.json':'sample/live.json')
      if (session!==checkpoint) return
      if (!watching) {
        for (const id of ['door','queue']) {
          const camera=data.cameras[id]
          if (!camera?.sprite) continue
          const img=new Image()
          img.src=camera.sprite
          try {await img.decode()} catch {continue}
          if (session!==checkpoint) return
          lastImages[id]=img
        }
      }
      if (session!==checkpoint) return
      display(data,watching,exportMenu)
      if (watching && data.mode==='live') timer=setTimeout(getData,1500)
    } catch (e) {
      if (session!==checkpoint) return
      $('mode').textContent='Unavailable'
      $('run').textContent=''
      $('snapshot').hidden=!watching
      $('watch').hidden=!api
      $('monitor').textContent=watching?'No active local trace. Start a configured stream and select Monitor now.':'Stream measurements unavailable. '+e.message
      exportMenu('No trace available',[])
    }
  }
  await getData()
}
