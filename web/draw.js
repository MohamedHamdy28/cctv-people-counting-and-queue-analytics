import { $, clock, indexAt, clamp } from './ui.js'

const mint = '#7bebc6', sky = '#8eccff', ink = '#081f27'

// The same fitted viewport drives video, annotation and inverse pointer mapping.
export function fit(canvas, source) {
  const w = canvas.clientWidth, h = canvas.clientHeight
  const scale = Math.min(w / source.videoWidth, h / source.videoHeight)
  const width = source.videoWidth * scale, height = source.videoHeight * scale
  return {width, height, x:(w - width)/2, y:(h - height)/2}
}

function prepare(canvas, source) {
  const d = Math.min(devicePixelRatio || 1, 2)
  const w = Math.round(canvas.clientWidth * d), h = Math.round(canvas.clientHeight * d)
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w
    canvas.height = h
  }
  const c = canvas.getContext('2d')
  c.resetTransform()
  c.clearRect(0, 0, w, h)
  if (!source) {
    c.scale(d,d)
    return {c, width: w/d, height:h/d}
  }
  const {width,height,x,y} = fit(canvas,source)
  c.setTransform(d,0,0,d,x*d,y*d)
  c.lineJoin = c.lineCap = 'round'
  return {c,width,height}
}

function path(c, points, color, stroke=2, fill=null) {
  if (!points.length) return
  c.beginPath()
  points.forEach(([x,y]) => c.lineTo(x,y))
  if (fill) {
    c.closePath()
    c.fillStyle = fill
    c.fill()
  }
  c.lineWidth = stroke
  c.strokeStyle = color
  c.stroke()
}

function dot(c, x, y, color, radius=4) {
  c.beginPath()
  c.arc(x,y,radius,0,Math.PI*2)
  c.fillStyle = color
  c.fill()
  c.lineWidth = 1.5
  c.strokeStyle = ink
  c.stroke()
}

function tag(ctx, x, y, text, color, bg, occupied=[]) {
  const {c, width, height} = ctx
  const size = clamp(width/64,10,15)
  c.font = '800 ' + size + 'px Manrope, sans-serif'
  const w = c.measureText(text).width + 12, h = size + 8
  x = clamp(x,0,width-w)
  y = clamp(y,0,height-h)
  const collides = candidate=>occupied.some(([a,b,l])=>x<a+l+2 && x+w>a-2 && Math.abs(candidate-b)<h+2)
  const preferred = y
  while (y>=h+2 && collides(y)) y-=h+2
  if (collides(y)) {
    y=preferred
    while (y+2*h+2<=height && collides(y)) y+=h+2
  }
  occupied.push([x,y,w])
  c.fillStyle = bg
  c.beginPath()
  c.roundRect(x,y,w,h,4)
  c.fill()
  c.fillStyle = color
  c.fillText(text,x+6,y+h-5)
}

function regions(ctx, config, editing=false) {
  const {c,width,height} = ctx
  const project = ([x,y]) => [x*width, y*height]
  const line = config.line.map(project), zone = config.zone.map(project)
  const w = clamp(width/340,1.5,3.5)
  if (zone.length > 1) {
    path(c,zone,'#09283599',w+2,zone.length>=3 ? '#78c9ff26' : null)
    c.setLineDash([7,5])
    path(c,zone,sky,w,zone.length>=3 ? 'transparent' : null)
    c.setLineDash([])
    const [x,y] = zone.reduce((p,q) => p[1] > q[1] || (p[1] === q[1] && p[0] < q[0]) ? p : q)
    tag(ctx,x+4,y+4,'ZONE',sky,ink)
  }
  if (line.length === 2) {
    const [[x,y],[u,v]] = line
    if (Number.isFinite(config.lane_height)) {
      const depth = height*config.lane_height
      const top = (y+v)*.5-depth
      for (let i=0; i<2; i++) {
        const lo = top+i*depth/3, hi = top+(i+1)*depth/3
        path(c,[[x,lo],[u,lo],[u,hi],[x,hi]],'#ffcb76',1.5,'#ffcb761f')
      }
    }
    const theta = Math.atan2(v-y,u-x) + Math.PI/2
    const a = .88*x+.12*u, b = .88*y+.12*v
    const len = clamp(width/20,24,42)
    const arrow = [[0,0],[len,0],[len*.7,-len*.27],[len,0],[len*.7,len*.27]].map(
      ([p,q]) => [a+p*Math.cos(theta)-q*Math.sin(theta),b+p*Math.sin(theta)+q*Math.cos(theta)])
    for (const pts of [line,arrow]) {
      path(c,pts,ink,w+3)
      path(c,pts,mint,w+.6)
    }
    tag(ctx,a+(len+19)*Math.cos(theta)-12,b+(len+15)*Math.sin(theta)-10,'+',mint,ink)
  }
  line.forEach(([x,y])=>dot(c,x,y,mint,editing ? 7 : 4))
  if (editing) zone.forEach(([x,y])=>dot(c,x,y,sky,7))
}

export function geometry(source, config) {
  if (!source.videoWidth) return
  const ctx = prepare($('geometry'),source)
  ctx.c.drawImage(source,0,0,ctx.width,ctx.height)
  regions(ctx,config,true)
}

export function drawFrame(canvas, video, run, t, copy=false) {
  if (!video.videoWidth || video.readyState < 2) return
  const ctx = prepare(canvas, video)
  const {c,width,height} = ctx
  c.save()
  c.beginPath()
  c.rect(0,0,width,height)
  c.clip()
  if (copy) c.drawImage(video,0,0,width,height)
  if ($('showRegions').checked) regions(ctx,run.config)
  const i = indexAt(run.frames,t)
  const frame = run.frames[i]
  const labels = [], occupied = []
  for (const track of frame?.tracks || []) {
    const [x,y,x2,y2] = track.box.map((v,k) => v*(k%2 ? height : width))
    const color = track.queued ? sky : mint
    const anchor = ([x,y,r,v]) => [(x+r)*width/2,(y+(v-y)*run.config.anchor)*height]
    if ($('showTrails').checked) {
      const trail = []
      for (let j=i; j>=0 && t-run.frames[j].t<=1.5 && run.frames[j].epoch===frame.epoch; j--) {
        const prior = run.frames[j].tracks.find(z=>z.id===track.id)
        if (prior) trail.push(anchor(prior.box))
      }
      path(c,trail,ink+'99',4)
      path(c,trail,color,2)
      dot(c,...anchor(track.box),color)
    }
    if ($('showBoxes').checked) {
      c.lineWidth = 4
      c.strokeStyle = ink+'a6'
      c.strokeRect(x,y,x2-x,y2-y)
      c.lineWidth = 2
      c.strokeStyle = color
      c.strokeRect(x,y,x2-x,y2-y)
      c.fillStyle = color+'0e'
      c.fillRect(x,y,x2-x,y2-y)
    }
    const label = []
    if ($('showIds').checked) label.push('#'+String(track.id).padStart(2,'0'))
    if ($('showScores').checked) label.push(Math.round(track.score*100)+'%')
    if (label.length) labels.push([x,y-clamp(width/64,10,15)-8,label.join('  '),ink,color])
  }
  for (const label of labels) tag(ctx,...label,occupied)
  c.restore()
}

export function chart(run, t) {
  const {c,width,height} = prepare($('trace'))
  const left = 30, right = width-20, top = 10, bottom = height-24
  const max = Math.max(2, run.frames.reduce((m,f)=>Math.max(m,f.visible,f.queue),0))
  const x = t => left + (right-left)*clamp(t/run.duration)
  const y = n => bottom - (bottom-top)*n/max
  c.font = '600 11px Manrope, sans-serif'
  c.fillStyle = '#aac3c7'
  c.textAlign = 'right'
  for (const n of [0, Math.round(max/2), max]) {
    c.fillText(n,left-12,y(n)+4)
    c.setLineDash([3,4])
    path(c,[[left,y(n)],[right,y(n)]],'#39606b',1)
  }
  c.setLineDash([])
  c.textAlign = 'center'
  const ticks = width < 420 ? 4 : 6
  for (let n=0;n<=ticks;n++) {
    let point = n*run.duration/ticks
    c.fillText(clock(point, run.duration<ticks),x(point),height-3)
  }
  for (const [key,color] of [['visible',mint],['queue',sky]]) {
    const points = []
    let last
    for (const f of run.frames) {
      if (f[key] == null || f[key] === last) continue
      if (last != null) points.push([x(f.t),y(last)])
      last = f[key]
      points.push([x(f.t),y(last)])
    }
    if (last == null) continue
    points.push([right,y(last)])
    const gradient = c.createLinearGradient(0,top,0,bottom)
    gradient.addColorStop(0,color+'4d')
    gradient.addColorStop(1,color+'04')
    path(c,[[left,bottom],...points,[right,bottom]],'transparent',1,gradient)
    path(c,points,color,2)
    const current = run.frames[indexAt(run.frames,t)]?.[key]
    if (current != null) dot(c,x(t),y(current),color,4)
  }
  for (const e of run.events) {
    if (e.kind!=='gap') continue
    const end = run.events.find(next=>next.t>=e.t && next.kind==='recovery')?.t ?? run.duration
    c.fillStyle='#79363e'
    c.fillRect(x(e.t),top,x(end)-x(e.t),bottom-top)
  }
  path(c,[[x(t),top-4],[x(t),bottom+4]],'#f0ffff',1.4)
}
