import {$, api, esc, clock, indexAt, clamp, readJSON, toast, icon, initControls, credits, samples} from './ui.js'
import {drawFrame, chart} from './draw.js'
import {openEditor} from './editor.js'
import {openHealth, closeHealth} from './monitor.js'

const video = $('video')
const labels = {
  entry:['Entry','entry',''], exit:['Exit','exit','blue'],
  alert:['Zone alert','alert','warn'], clear:['Alert cleared','check',''],
  review:['Check crossing','alert','warn'], gap:['Signal lost','pulse','fault'],
  recovery:['Restored','pulse',''], correction:['Reconciled','check','']
}
const cameras = new Map()
const initialParams = new URLSearchParams(location.search)
let view, active, run, before, issue, selection, lastFrame, loaded = false
let lastIndex = -1, loadNumber=0, objectURL=null
let visibleEvents = [], discontinuities = []

function exportMenu(title, links) {
  $('exportList').innerHTML = '<strong>'+esc(title)+'</strong>' + links.map(([href,text,symbol]) =>
    '<a download href="'+esc(href)+'">'+icon(symbol)+esc(text)+'</a>').join('')
}

function direction(kind) {
  if (!['entry','exit'].includes(kind)) return labels[kind]?.[0] || 'Review'
  if (Object.hasOwn(samples,run.id)) return kind==='entry' ? 'Along arrow' : 'Against arrow'
  return labels[kind][0]
}

const held = e => e.kind==='review' && ['entry','exit'].includes(e.proposed)
const eventTitle = e => e.source==='lane' ? direction(e.kind)+' · Estimate' : held(e) ? 'Held · '+direction(e.proposed) : direction(e.kind)

function events() {
  const filter = $('filter').value
  visibleEvents = run.events.filter(e=>filter==='all' || filter===e.kind ||
    (filter==='held' && held(e)) ||
    (filter==='zone' && ['alert','clear'].includes(e.kind)))
  $('eventCount').textContent = visibleEvents.length
  $('events').innerHTML = visibleEvents.map((event,i)=>{
    const [,symbol,color] = labels[event.kind] || ['Review','help','warn']
    const simple = ['entry','exit'].includes(event.kind)
    const title = eventTitle(event)
    const reason = held(event) ? event.detail?.replace(/^(Entry|Exit) held for review\. /,'') : event.detail
    const detail = event.source==='lane' ? 'Lane motion · Check video' : [event.track != null && 'Track '+String(event.track).padStart(2,'0'),
      simple && event.line_time!=null ? 'Est. line '+clock(event.line_time,true)+' · Confirmed' : !simple && reason].filter(Boolean).join(' · ')
    return '<div role="listitem"><button class="event" data-index="'+i+'"><span class="symbol '+color+'">'+
      icon(symbol)+'</span><span>'+esc(title)+'<small>'+esc(detail)+'</small></span><time>'+
      clock(event.t,true)+'</time></button></div>'
  }).join('') || '<p>No matching events in this run.</p>'
  $('events').scrollTop = 0
  highlight(video.currentTime)
}

function highlight(t) {
  const i = selection && Math.abs(t-selection.t)<.02 ? visibleEvents.indexOf(selection) : indexAt(visibleEvents,t)
  const focus = $('events').querySelector('[data-index="'+i+'"]')
  const previous = $('events').querySelector('[aria-current="true"]')
  if (previous === focus) return
  previous?.removeAttribute('aria-current')
  if (focus) {
    focus.setAttribute('aria-current','true')
    const el = $('events')
    const top = focus.getBoundingClientRect().top - el.getBoundingClientRect().top
    if (top<0 || top+focus.offsetHeight>el.clientHeight) el.scrollTop += top - el.clientHeight/3
  }
}

function clipSummary() {
  const summary = run.summary
  const guarded = !!run.config.guard
  $('guardSummary').hidden = !guarded
  const hasHeld = guarded && summary.held>0
  $('filter').querySelector('[value=held]').hidden = !hasHeld
  if (guarded) {
    $('predicted').textContent = 'Full clip · '+(summary.entries+summary.exits)+' predicted'+(summary.lane_estimates ? ' · '+summary.lane_estimates+' from motion' : '')
    $('heldCount').textContent = summary.held+' held for review'
    $('heldFilter').disabled = !hasHeld
    $('heldFilter').title = hasHeld ? 'Show crossings held by Guard' : 'Guard held no crossings'
  }
  const score = summary?.comparison
  $('countCheck').hidden = !score || !['entrance','checkout','carts'].includes(run.id)
  if ($('countCheck').hidden) return
  $('checkScope').hidden = guarded
  $('comparisonText').textContent = !samples[run.id].zone
    ? score.tp+' of '+(score.tp+score.missed)+' matched · '+score.missed+' missed · '+(score.false+score.duplicates)+' extra'
    : score.mae.toFixed(2)+' people mean absolute error over '+score.samples+' samples, including startup. Front section only.'
}

function metrics(f) {
  const sample = samples[run.id]
  const items = sample?.zone ? [
    ['people','In zone',f.queue],['chart','Peak',f.peak],
    ['history','Peak time',f.peak ? clock(f.peak_t,true) : '—'],['eye','Visible',f.visible]
  ] : [
    ['entry',sample?'Along arrow':'Entries',f.entries],['exit',sample?'Against arrow':'Exits',f.exits],
    ['eye','Visible',f.visible],['people','In zone',f.queue]
  ]
  const caption = sample?.zone ?
    icon(f.alert?'alert':'history')+' <b>'+f.above.toFixed(1)+' s</b> at '+run.config.threshold+'+ people · '+
    (f.alert?'<b class="gold">Alert active</b>':'Hold '+run.config.hold+' s') :
    sample ?
    icon('flip')+' Total crossings <b>'+(f.entries+f.exits)+'</b> · Net flow <b>'+(f.entries>f.exits?'+':'')+(f.entries-f.exits)+'</b>' :
    icon('shield')+' Net flow <b>'+(f.entries>f.exits?'+':'')+(f.entries-f.exits)+'</b> · Occupancy '+
    (f.occupancy==null?'<b class="gold">Unknown</b>':'<b>'+f.occupancy+' est.</b>')
  $('liveMetrics').innerHTML = '<div class="numbers">'+items.map(([name,title,n])=>
    '<div class="metric"><span>'+icon(name)+title+'</span><strong>'+esc(n??'—')+'</strong></div>').join('')+
    '</div><div class="caption">'+caption+'</div>'
}

function review() {
  const setting = Object.entries(issue.diff).map(([key,values]) =>
    '<tr><th>'+esc(key==='max_missed'?'Missed frames allowed':key==='iou'?'Association IoU':key)+'</th><td>'+esc(values[0])+'</td><td>'+esc(values[1])+'</td></tr>').join('')
  $('review').innerHTML = '<section class="panel"><h2>'+esc(run.name)+' · '+clock(issue.t,true)+
    '</h2><p>'+esc(issue.explanation)+'</p><button id="dispute" class="outline">'+icon('history')+
    'Inspect event</button></section><section class="panel"><table><thead><tr><th>Evidence</th><th>Baseline</th><th>Adjusted</th></tr></thead><tbody>'+
    setting+'<tr><th>Expected in window</th><td>'+esc(issue.expected??'Unscored')+'</td><td>'+esc(issue.expected??'Unscored')+
    '</td></tr><tr><th>Predicted in window</th><td>'+esc(issue.baseline??'—')+'</td><td><strong>'+esc(issue.adjusted??'—')+
    '</strong></td></tr><tr><th>Along / against so far</th><td id="oldTotals"></td><td id="newTotals"></td></tr></tbody></table></section>'+
    '<details class="panel"><summary>View both configurations</summary><div class="feed-row">'+
    [before,run].map((item,n)=>'<section><h2>'+(n?'Adjusted':'Baseline')+'</h2><pre>'+esc(JSON.stringify(item.config,null,2))+'</pre></section>').join('')+
    '</div></details>'
  $('dispute').onclick = () => seek(issue.t)
}

function repaint(force=false) {
  if (view==='health' || !run || !loaded) return
  const t = video.currentTime
  $('time').textContent = clock(t,true)
  $('scrub').value = $('inspect').value = t
  $('scrub').style.setProperty('--progress',100*clamp(t/run.duration)+'%')
  const index = Math.max(0,indexAt(run.frames,t))
  const unavailable=discontinuities[indexAt(discontinuities,t)]?.kind==='gap'
  if (unavailable) {
    $('problem').textContent = 'Missing footage · Crossings unknown'
    $('problem').hidden = false
    $('eventBadge').hidden = true
    $('quality').textContent = 'Gap in recording'
    metrics({...run.frames[index],visible:null,queue:null,occupancy:null})
    highlight(t)
    chart(run,t)
    lastIndex = -1
    return
  }
  if (!$('problem').hidden) {
    $('problem').hidden = true
    $('quality').textContent = 'Recorded · '+run.width+' × '+run.height
  }
  if (index===lastIndex && !force) return
  lastIndex = index
  lastFrame = run.frames[index]
  drawFrame($('overlay'),video,run,t)
  if (view==='compare') {
    drawFrame($('baseline'),video,before,t,true)
    const totals = f => f ? f.entries+' / '+f.exits : '—'
    $('oldTotals').textContent = totals(before.frames[indexAt(before.frames,t)])
    $('newTotals').textContent = totals(lastFrame)
    return
  }
  metrics(lastFrame)
  chart(run,t)
  highlight(t)
  const event = run.events[indexAt(run.events,t)]
  const show = event && t-event.t < 1.1
  $('eventBadge').hidden = !show
  if (show) {
    const simultaneous = selection?.t===event.t && Math.abs(t-event.t)<.02 ?
      [selection] : run.events.filter(e=>e.t===event.t)
    $('eventBadge').textContent = [...new Set(simultaneous.map(eventTitle))].join(' + ')
    $('eventBadge').className = simultaneous.some(e=>['review','alert'].includes(e.kind)) ? 'gold' : ''
  }
}

function seek(t, event=null) {
  if (!run || !loaded) return
  video.pause()
  selection = event
  video.currentTime = clamp(t,0,run.duration)
  repaint(true)
}

function initialPosition(item) {
  if (view==='compare') return issue.t
  if (samples[item.id]?.zone) {
    const {peak,peak_t} = item.frames.at(-1)
    return item.frames.find(f=>f.queue===peak && f.alert)?.t ?? peak_t ?? 0
  }
  // Open on observed evidence, never on a hand-authored count.
  const crossings = item.events.filter(e=>['entry','exit'].includes(e.kind))
  const first = crossings.sort((a,b)=>{
    function score(e) {
      const f = item.frames[indexAt(item.frames,e.t+.7)]
      // Prefer a legible crossing with context over the most crowded frame.
      const track = f.tracks.find(person=>person.id===e.track)
      const space = e.t/item.duration
      return (track?5:0) + (f.entries>0 && f.exits>0 ? 3 : 0) +
        Math.min(f.visible,4) - Math.max(f.visible-6,0)*.6 - Math.abs(space-.45)*3
    }
    return score(b)-score(a)
  })[0]
  return first ? Math.min(first.t+.7,item.frames.at(-1).t) : item.frames.find(f=>f.visible)?.t ?? 0
}

async function loadVideo(initial) {
  const request = ++loadNumber
  if (objectURL) URL.revokeObjectURL(objectURL)
  objectURL=null
  video.pause()
  loaded = false
  lastIndex = -1
  selection = null
  $('problem').hidden = true
  $('play').disabled = true
  $('edit').disabled = true
  $('scrub').max = $('inspect').max = run.duration
  $('duration').textContent = ' / '+clock(run.duration)
  video.onloadeddata = () => {
    loaded = true
    $('play').disabled = $('edit').disabled = false
    video.playbackRate = Number($('speed').value)
    seek(initial ?? initialPosition(run))
  }
  video.onerror = () => {
    $('problem').hidden = false
    $('problem').textContent = 'Video unavailable. Check the MP4 file and browser codec support.'
  }
  // The bundled demo also works on simple HTTP servers without Range support.
  if (Object.hasOwn(samples,run.id)) {
    try {
      const reply = await fetch(run.video)
      if (!reply.ok) throw new Error()
      const media = await reply.blob()
      if (request!==loadNumber) return
      objectURL = URL.createObjectURL(media)
    } catch {
      if (request===loadNumber) video.onerror()
      return
    }
  }
  video.src = objectURL || run.video
  video.load()
}

function show(mode, key=active, initial) {
  closeHealth()
  view = mode
  video.pause()
  $('workspace').hidden = true
  $('loading').hidden = true
  $('context').hidden = mode==='replay'
  $('context').innerHTML = '<h1>'+(mode==='compare'?'Tracking comparison':'Stream health')+'</h1>'
  $('analysis').classList.toggle('comparison',mode==='compare')
  $('cameras').hidden = $('edit').hidden = mode!=='replay'
  $('analysis').hidden = $('overlays').hidden = mode==='health'
  $('monitor').hidden = mode!=='health'
  $('overlayList').hidden = $('exportList').hidden = true
  $('overlays').setAttribute('aria-expanded','false')
  $('export').setAttribute('aria-expanded','false')
  $('before').hidden = mode!=='compare'
  $('review').hidden = mode!=='compare'
  $('eventBadge').hidden = true
  $('watch').hidden = $('snapshot').hidden = true
  for (const tab of document.querySelectorAll('nav button')) tab.setAttribute('aria-pressed',String(tab.id===mode))
  $('workspace').hidden = false
  if (mode==='health') {loadNumber++;return openHealth(exportMenu)}
  if (mode==='replay') active = key
  const comparisonCamera = mode==='compare' ? issue.camera || before.config.id : null
  run = cameras.get(mode==='compare' ? comparisonCamera : active)
  if (!run && mode==='compare') run = cameras.get('door')
  discontinuities = run.events.filter(e=>['gap','recovery'].includes(e.kind))
  const sample = Object.hasOwn(samples,run.id)
  credits(sample && !run.synthetic ? run.id : null)
  $('mode').textContent = run.synthetic ? 'Synthetic replay' : sample ? 'Recorded replay' : 'Local recording'
  $('after').dataset.feed = mode==='compare'?'comparison':run.id
  $('quality').textContent = mode==='compare'?'Adjusted':'Recorded · '+run.width+' × '+run.height
  $('run').textContent = (run.synthetic?'Synthetic footage':sample?'Masked recording':'Local recording')+'  ·  Run '+run.id+
    '  ·  00:00 – '+clock(run.duration,true)+'  ·  '+Number(run.fps.toFixed(2))+' fps'
  const prefix = sample ? 'sample/'+run.id+'-' : '/api/v1/runs/'+encodeURIComponent(run.id)+'/files/'
  const links = [
    [prefix+'report.html','Operator report','document'],
    [prefix+'events.csv','Events CSV','history'],
    [prefix+'counts.csv','Counts CSV','chart'],
    [prefix+'summary.json','Summary JSON','layers']
  ]
  if (!sample) links.push([prefix+'annotated.mp4','Annotated MP4','camera'])
  if (mode==='compare') {
    links.unshift(['sample/comparison.json','Comparison JSON','split'])
    review()
  } else {
    $('cameras').innerHTML = Array.from(cameras,([id,item])=>
      '<button title="'+esc(item.name)+'" data-id="'+esc(id)+'" aria-pressed="'+(id===key)+'">'+
      icon(samples[id]?.icon || 'camera')+'<span>'+esc(item.name)+'</span></button>').join('')
    $('filter').querySelector('[value=entry]').textContent = sample?'Along arrow':'Entries'
    $('filter').querySelector('[value=exit]').textContent = sample?'Against arrow':'Exits'
    $('filter').value = 'all'
    clipSummary()
    events()
  }
  exportMenu(run.name,links)
  loadVideo(initial)
}

async function changeView(mode,key,initial) {
  try {
    if (mode==='compare' && !before) {
      ;[before,issue] = await Promise.all(['baseline','comparison'].map(k=>readJSON('sample/'+k+'.json')))
    }
    show(mode,key,initial)
  } catch (e) {
    toast('Unable to open this view. '+e.message)
  }
}

function toggle() {
  if (!loaded) return
  if (video.paused) video.play().catch(()=>toast('Playback unavailable. Try seeking to a different time.'))
  else video.pause()
}

function playback() {
  $('play').innerHTML = icon(video.paused?'play':'pause')
  $('play').setAttribute('aria-label',video.paused?'Play':'Pause')
}

function init() {
  initControls()
  const narrow = matchMedia('(max-width:540px)')
  function positionMode() {
    if (narrow.matches) document.querySelector('.tools').before($('mode'))
    else $('upload').before($('mode'))
  }
  positionMode()
  narrow.addEventListener('change',positionMode)
  $('upload').hidden = !api
  $('upload').onclick = () => {
    video.pause()
    openEditor(cameras.get(active),true,async result=>{
      for (const key of cameras.keys()) if (!Object.hasOwn(samples,key)) cameras.delete(key)
      cameras.set(result.id,result)
      show('replay',result.id)
    })
  }
  $('edit').onclick = () => {video.pause();openEditor(run,false)}
  document.querySelectorAll('nav button').forEach(button=>{button.onclick=()=>changeView(button.id)})
  $('cameras').onclick = e => {
    const id = e.target.closest('[data-id]')?.dataset.id
    if (id && id!==active) changeView('replay',id)
  }
  $('events').onclick = e => {
    const selected = visibleEvents[e.target.closest('button')?.dataset.index]
    if (!selected) return
    seek(selected.t,selected)
    if ($('player').getBoundingClientRect().bottom < 40) $('player').scrollIntoView({block:'start'})
  }
  $('filter').onchange = events
  $('heldFilter').onclick = () => {
    $('filter').value = 'held'
    events()
    $('events').querySelector('button')?.focus()
  }
  $('screens').onclick = $('play').onclick = toggle
  $('scrub').oninput = $('inspect').oninput = e => seek(+e.target.value)
  $('inspect').onpointermove = e => {
    const r = e.target.getBoundingClientRect()
    const pct = clamp((e.clientX-r.left)/r.width)
    const t = run.duration*pct
    const f = run.frames[Math.max(0,indexAt(run.frames,t))]
    $('tooltip').hidden = false
    $('tooltip').textContent = clock(t,true)+(discontinuities[indexAt(discontinuities,t)]?.kind==='gap'?' · Missing footage':' · '+f.visible+' visible · '+f.queue+' in zone')
    $('tooltip').style.left = clamp(pct*r.width-70,0,r.width-$('tooltip').offsetWidth+20)+'px'
  }
  $('inspect').onpointerleave = () => { $('tooltip').hidden=true }
  $('speed').onchange = () => {video.playbackRate = +$('speed').value}
  $('fullscreen').onclick = async () => {
    if (document.fullscreenElement) return document.exitFullscreen()
    if (document.fullscreenEnabled) {
      try {await $('player').requestFullscreen();return} catch {}
    }
    $('player').classList.toggle('fallback')
  }
  const toggles = document.querySelectorAll('#overlayList input')
  function overlays() {
    $('clean').innerHTML = icon('eye')+(Array.from(toggles).some(el=>el.checked)?'Hide all':'Show diagnostics')
    repaint(true)
  }
  $('overlayList').onchange = overlays
  $('clean').onclick = () => {
    const next = !Array.from(toggles).some(el=>el.checked)
    toggles.forEach(el=>{el.checked=next})
    overlays()
  }
  document.addEventListener('keydown',e=>{
    if (e.key==='Escape') $('player').classList.remove('fallback')
    if (e.target.closest('input,select,button,dialog,summary,a') || view==='health' || !loaded) return
    if (e.code==='Space') {e.preventDefault();toggle()}
    if (['ArrowLeft','ArrowRight'].includes(e.key)) seek(video.currentTime+(e.key==='ArrowLeft'?-1:1))
  })
  video.onplay = () => {
    playback()
    function tick() {
      if (video.paused) return
      repaint()
      requestAnimationFrame(tick)
    }
    tick()
  }
  video.onpause = () => {playback();repaint(true)}
  video.onseeked = () => repaint(true)
  video.ontimeupdate = () => repaint()
  new ResizeObserver(()=>repaint(true)).observe($('screens'))
  document.fonts.ready.then(()=>repaint(true))
}

async function start() {
  init()
  const keys = Object.keys(samples)
  const items = await Promise.all(keys.map(k=>readJSON('sample/'+k+'.json')))
  items.forEach((item,i)=>cameras.set(keys[i],item))
  const requested = initialParams.get('camera')
  active = cameras.has(requested) ? requested : 'door'
  const id = initialParams.get('run')
  if (api && id && /^[\w-]+$/.test(id)) {
    try {
      cameras.set(id,await readJSON('/api/v1/runs/'+id+'/replay'))
      active=id
    } catch(e) {toast('Recording unavailable. Showing sample replay.')}
  }
  const mode = initialParams.get('view')
  const time = initialParams.has('t') ? Number(initialParams.get('t')) : null
  await changeView(['compare','health'].includes(mode)?mode:'replay', active, Number.isFinite(time)?time:null)
}
start().catch(e=>{$('loading').textContent='Could not load camera records. Check the sample files and local server. '+e.message})
