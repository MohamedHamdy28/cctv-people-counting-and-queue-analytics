export const $ = id => document.getElementById(id)
export const api = !!document.querySelector('meta[name="storeflow-api"][content="1"]')
export const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => (
  {'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[ch]))
export const clamp = (n, min=0, max=1) => Math.max(min, Math.min(n, max))

export const samples = {
  door: {icon:'camera', cc4:true, source:'Elekes Andor · Art Market Budapest 2024 (5)'},
  queue: {icon:'queue', zone:true, cc4:true, source:'Kónya, Boomers & Sieben · Bochum 2020'},
  entrance: {icon:'entry', dow:true, source:'McChord Commissary Club Store · Sidney Lee via DVIDS'},
  checkout: {icon:'cart', zone:true, dow:true, source:'Kirtland AFB Commissary · Kiana Pearson and Austin J. Prisbrey via DVIDS'},
  carts: {icon:'gate', source:'Barbara Rezar Grilc · Shopping carts · Ljubljana · CC BY 3.0 · Masked excerpt'}
}

// Only attribute the bundled sources. Local site recordings retain their own provenance.
export function credits(...ids) {
  const items = ids.filter(id=>Object.hasOwn(samples,id)).map(id=>samples[id])
  const dow = items.some(item=>item.dow)
  $('credits').hidden = !items.length
  $('authors').textContent = items.map(item=>item.source).join('  /  ')
  $('creditLink').textContent = items.every(item=>item.cc4) ? 'CC BY 4.0 credits' : 'Source credits'
  $('changes').textContent = ids.length===1 && ids[0]==='carts' ? 'Muted' : 'Clipped, masked and muted'
  $('endorsement').hidden = !dow
}

export function clock(t, fraction=false) {
  if (t == null || !Number.isFinite(t)) return '—'
  const tenths = Math.floor(t * 10 + 1e-5)
  return [Math.floor(tenths/600), Math.floor(tenths/10)%60].map(n => String(n).padStart(2,'0')).join(':') +
    (fraction ? '.' + tenths%10 : '')
}

// Latest observation at or before the requested time, including after backward seeks.
export function indexAt(samples, t) {
  let low = 0, high = samples.length
  while (low < high) {
    const mid = (low + high) >>> 1
    if (samples[mid].t <= t + 1e-5) low = mid + 1
    else high = mid
  }
  return low - 1
}

export async function readJSON(url, options={}) {
  const response = await fetch(url, {cache: 'no-store', ...options})
  const data = await response.json().catch(() => null)
  if (!response.ok || !data) {
    const reason = data?.error?.message || data?.detail || data?.error
    throw new Error(typeof reason === 'string' ? reason : 'Data unavailable (' + response.status + ')')
  }
  return data
}

let timer
export function toast(message) {
  $('message').textContent = message
  $('message').hidden = false
  clearTimeout(timer)
  timer = setTimeout(() => { $('message').hidden = true }, 4800)
}

const paths = {
  camera:'M5 6H14Q16 6 16 8V16Q16 18 14 18H5Q3 18 3 16V8Q3 6 5 6Z M16 10L21 7V17L16 14',
  split:'M12 3V21 M8 5H5Q3 5 3 7V17Q3 19 5 19H8 M16 5H19Q21 5 21 7V17Q21 19 19 19H16 M6 12H9 M15 12H18',
  pulse:'M2 12H7L10 4L14 20L17 12H22',
  download:'M12 3V15M7 10L12 15L17 10 M4 16V19Q4 21 6 21H18Q20 21 20 19V16',
  upload:'M12 15V3M7 8L12 3L17 8 M4 16V19Q4 21 6 21H18Q20 21 20 19V16',
  layers:'M2 8L12 3L22 8L12 13Z M2 12L12 17L22 12 M2 16L12 21L22 16',
  draw:'M3 3H7V7H3Z M17 5H21V9H17Z M4 17H8V21H4Z M15 15H19V19H15Z M7 5L17 7 M19 9L17 15 M15 17L8 19 M6 17L5 7',
  line:'M3 17H7V21H3Z M17 3H21V7H17Z M7 17L17 7',
  eye:'M2 12Q12 -3 22 12Q12 27 2 12Z M15 12A3 3 0 1 1 9 12A3 3 0 1 1 15 12Z',
  history:'M3 4V10H9 M3 10A9 9 0 1 1 5 18 M12 7V12L16 14',
  play:'M7 4L20 12L7 20Z',
  pause:'M6 5H9V19H6Z M15 5H18V19H15Z',
  expand:'M9 4H4V9 M15 4H20V9 M4 15V20H9 M20 15V20H15',
  close:'M5 5L19 19M5 19L19 5',
  flip:'M3 8H21L16 3 M21 16H3L8 21',
  undo:'M4 10H13Q21 10 21 18 M9 5L4 10L9 15',
  help:'M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12Z M9 9C9 5 15 5 15 9C15 12 12 11 12 14 M12 17V17.2',
  entry:'M9 7V4Q9 3 10 3H19Q20 3 20 4V20Q20 21 19 21H10Q9 21 9 20V17 M2 12H15 M11 8L15 12L11 16',
  exit:'M15 7V4Q15 3 14 3H5Q4 3 4 4V20Q4 21 5 21H14Q15 21 15 20V17 M9 12H22 M18 8L22 12L18 16',
  people:'M13 8A4 4 0 1 1 5 8A4 4 0 1 1 13 8 M2 21Q2 15 9 15Q16 15 16 21 M17 5C21 6 21 11 17 12 M18 16Q22 16 22 21',
  alert:'M10.5 4Q12 1 13.5 4L22 18Q23 21 20 21H4Q1 21 2 18Z M12 9V13 M12 17V17.1',
  check:'M4 12L9 17L20 6',
  chart:'M5 20V12M12 20V4M19 20V8',
  document:'M5 3H14L19 8V21H5Z M14 3V8H19 M9 12H15 M9 16H15',
  queue:'M3 6H21 M3 12H17 M3 18H12',
  cart:'M2 4H5L8 16H19L22 7H6 M10 20A1 1 0 1 1 8 20A1 1 0 1 1 10 20 M19 20A1 1 0 1 1 17 20A1 1 0 1 1 19 20',
  gate:'M3 21V5H7V21 M17 21V5H21V21 M7 13H17 M12 10V2 M9 5L12 2L15 5',
  shield:'M4 6L12 3L20 6V11Q20 17 12 21Q4 17 4 11Z M9 12L11 14L15 10',
  forward:'M4 12H20 M14 6L20 12L14 18'
}
export function icon(name) {
  const fill = ['play','pause'].includes(name) ? 'currentColor' : 'none'
  return '<svg viewBox="0 0 24 24" fill="' + fill + '" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + (paths[name] || paths.help) + '"/></svg>'
}

export function initControls() {
  document.querySelectorAll('[data-icon]').forEach(el => el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)))
  document.querySelectorAll('[data-close]').forEach(el => { el.onclick = () => el.closest('dialog').close() })
  $('definitions').onclick = () => $('help').showModal()
  const buttons = Array.from(document.querySelectorAll('button[aria-controls]'))
  function close(except) {
    for (const button of buttons) {
      if (button === except) continue
      button.setAttribute('aria-expanded','false')
      $(button.getAttribute('aria-controls')).hidden = true
    }
  }
  for (const button of buttons) {
    const menu = $(button.getAttribute('aria-controls'))
    button.onclick = () => {
      close(button)
      button.setAttribute('aria-expanded', String(menu.hidden))
      menu.hidden = !menu.hidden
    }
  }
  document.addEventListener('click', e => {
    if (!e.target.closest('.dropdown') || e.target.closest('a')) close()
  })
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      buttons.find(b => b.getAttribute('aria-expanded') === 'true')?.focus()
      close()
    }
  })
  document.addEventListener('focusin', e => {
    if (!e.target.closest('.dropdown')) close()
  })
}
