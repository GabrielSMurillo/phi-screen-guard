import * as ort from './ort/ort.wasm.min.mjs'
import { segments, tiles } from './lines.js'

ort.env.wasm.wasmPaths = new URL('./ort/', import.meta.url).href
ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.min(4, navigator.hardwareConcurrency) : 1
const load = name => ort.InferenceSession.create(new URL(`./model/${name}`, import.meta.url).href)
const ready = Promise.all([load('model.onnx'), load('reader.onnx')])
ready.then(() => postMessage({ ready: true }), e => postMessage({ error: String(e) }))

const W = 1280, H = 800

onmessage = async ({ data: { id, pixels, propose, labels } }) => {
  try {
    const [detector, reader] = await ready, screen = new ort.Tensor('float32', pixels, [1, 3, H, W])
    const { logits, boxes } = await detector.run({ pixels: screen })
    const queries = Array.from({ length: boxes.data.length / 4 }, (_, i) => {
      const row = logits.data.subarray(i * labels, i * labels + labels), best = Math.max(...row)
      const [cx, cy, w, h] = boxes.data.subarray(i * 4, i * 4 + 4)
      return { k: row.indexOf(best), score: 1 / (1 + Math.exp(-best)),
        box: [(cx - w / 2) * W, (cy - h / 2) * H, (cx + w / 2) * W, (cy + h / 2) * H] }
    })
    if (queries.some(q => !Number.isFinite(q.score + q.box[0] + q.box[1] + q.box[2] + q.box[3]))) throw Error('invalid numbers')
    const lines = segments(queries, propose), { where, owner } = tiles(lines)
    const parts = lines.length
      ? (await reader.run({ pixels: screen, tiles: new ort.Tensor('float32', where, [owner.length, 3]) })).parts.data : new Float32Array()
    if (!parts.every(Number.isFinite)) throw Error('invalid numbers')
    postMessage({ id, queries, read: { parts, where, owner, lines } })
  } catch (e) {
    postMessage({ id, error: String(e) })
  }
}
