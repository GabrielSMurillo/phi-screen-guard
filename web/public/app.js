import { bestLabel, runs } from './lines.js'

const W = 1280, H = 800, LABELS = ['NAME', 'DATE', 'CONTACT', 'ADDRESS', 'ID']
const COLORS = ['#7c3aed', '#b45309', '#0f766e', '#1d4ed8', '#be123c']
const $ = id => document.getElementById(id)
const before = $('before').getContext('2d', { willReadFrequently: true }), after = $('after').getContext('2d')
const worker = new Worker('worker.js', { type: 'module' })
const [samples, config] = await Promise.all(['samples/samples.json', 'model/guard.json'].map(u => fetch(u).then(r => r.json())))
let current = 0, seen = null, truth = null, elapsed = 0

// The slider goes from "hide less" to "hide more". The middle is the calibrated threshold.
const top = Math.log(0.95), low = Math.log(config.threshold / 20), mid = Math.log(config.threshold)
const threshold = () => { const v = $('strict').value / 50; return Math.exp(v < 1 ? top + (mid - top) * v : mid + (low - mid) * (v - 1)) }
$('strict').value = 50

function draw() {
  if (!seen) return
  const t = threshold(), found = runs(seen.read, t).sort((a, b) => a.score - b.score)
    .map(f => ({ ...f, k: bestLabel(f.box, seen.queries, config.propose, LABELS.length), box: f.box.map(v => v / seen.scale) }))
  $('strictOut').textContent = Math.round($('strict').value) === 50 ? '(calibrated)' : ''
  after.canvas.width = before.canvas.width
  after.canvas.height = before.canvas.height
  after.drawImage(before.canvas, 0, 0)
  for (const { k, box: [x0, y0, x1, y1] } of found) {
    after.fillStyle = COLORS[k]
    after.fillRect(x0 - 4, y0 - 2, x1 - x0 + 8, y1 - y0 + 4)
  }
  after.textBaseline = 'middle'
  after.fillStyle = '#fff'
  const written = [] // Where masks overlap, only the surest one gets its label.
  for (const { k, box } of found.toReversed()) {
    const [x0, y0, x1, y1] = box
    if (written.some(b => x0 < b[2] && b[0] < x1 && y0 < b[3] && b[1] < y1)) continue
    written.push(box)
    after.font = `${Math.max(9, Math.min(14, (y1 - y0) * .7))}px sans-serif`
    if (x1 - x0 > 8 * LABELS[k].length) after.fillText(LABELS[k], x0, (y0 + y1) / 2)
  }
  const time = `${(elapsed / 1000).toFixed(1)} s in this tab.`
  $('status').classList.remove('bad')
  if (!truth) return $('status').textContent = `${found.length} identifiers masked. ${time} Check the result yourself.`
  const missed = truth.filter(b => !hidden(b, found))
  after.strokeStyle = '#ff2d1a'
  after.lineWidth = 3
  for (const [x0, y0, x1, y1] of missed) after.strokeRect(x0 - 4, y0 - 3, x1 - x0 + 8, y1 - y0 + 6)
  $('status').textContent = `${truth.length - missed.length} of ${truth.length} identifiers hidden. ${time}` +
    (missed.length ? ` ${missed.length} still readable, outlined in red.` : '')
  $('status').classList.toggle('bad', missed.length > 0)
}

// Same rule as metrics.py: at least 90% of the width is masked, over the middle band of the line.
function hidden([x0, y0, x1, y1], found) {
  const a = y0 + (y1 - y0) * .3, b = y0 + (y1 - y0) * .7
  const near = found.map(f => f.box).filter(m => m[1] - 2 <= a && m[3] + 2 >= b)
  let hit = 0, n = 0
  for (let x = x0; x < x1; x++, n++) if (near.some(m => x >= m[0] - 4 && x <= m[2] + 4)) hit++
  return hit / n >= .9
}

function check(image, width, height, boxes) {
  const id = ++current, scale = Math.min(W / width, H / height), fit = new OffscreenCanvas(W, H).getContext('2d')
  seen = null
  truth = boxes
  $('save').disabled = true
  before.canvas.width = after.canvas.width = width
  before.canvas.height = after.canvas.height = height // An empty "agent" side until the check ends.
  before.drawImage(image, 0, 0)
  fit.fillRect(0, 0, W, H)
  fit.drawImage(image, 0, 0, Math.round(width * scale), Math.round(height * scale))
  const rgba = fit.getImageData(0, 0, W, H).data, pixels = new Float32Array(3 * W * H)
  for (let i = 0; i < W * H; i++) for (let c = 0; c < 3; c++) pixels[c * W * H + i] = rgba[4 * i + c] / 255
  $('status').textContent = 'Checking…'
  const started = performance.now()
  worker.onmessage = ({ data }) => {
    if (data.error) return fail(data.error)
    if (data.id !== current) return
    elapsed = performance.now() - started
    seen = { ...data, scale }
    $('save').disabled = false
    draw()
  }
  worker.postMessage({ id, pixels, propose: config.propose, labels: LABELS.length }, [pixels.buffer])
}

function fail(message) {
  console.error(message)
  $('status').textContent = 'The image could not be checked, so there is no masked copy.'
  $('status').classList.add('bad')
}

async function show(sample) {
  for (const b of $('samples').children) b.setAttribute('aria-pressed', b.dataset.id === sample.id)
  const image = new Image()
  image.src = `samples/${sample.id}.png`
  await image.decode()
  check(image, W, H, sample.phi)
}

for (const s of samples) {
  const b = document.createElement('button')
  b.dataset.id = s.id
  b.textContent = s.name
  if (s.unseen) b.append(Object.assign(document.createElement('small'), { textContent: 'New layout' }))
  b.onclick = () => show(s)
  $('samples').append(b)
}
$('file').onchange = async e => {
  const file = e.target.files[0]
  if (!file) return
  for (const b of $('samples').children) b.setAttribute('aria-pressed', false)
  try {
    const image = await createImageBitmap(file)
    check(image, image.width, image.height, null)
  } catch (error) { fail(error) }
}
$('split').oninput = e => $('stage').style.setProperty('--x', `${e.target.value}%`)
$('strict').oninput = draw
$('save').onclick = () => after.canvas.toBlob(blob => {
  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: 'masked.png' })
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
})
show(samples[0])
