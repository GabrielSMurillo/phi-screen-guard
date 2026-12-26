// The same steps as src/phi_screen_guard/lines.py. The browser test checks that both give the same result.
const TOP = 22, LINE = 18, LEFT = 96, CORE = 256, STRIDE = 4, WIDER = 16, SAME = .8
export const COLUMNS = 96

export function segments(queries, propose) {
  const out = []
  for (const { score, box: [x0, y0, x1, y1] } of queries.filter(q => q.score >= propose).sort((a, b) => b.score - a.score)) {
    const h = y1 - y0
    if (x1 - x0 < 2 || h < 4) continue
    const s = out.find(s => {
      const shared = Math.min(y1, s[3]) - Math.max(y0, s[1]), tall = s[3] - s[1]
      return shared > .6 * Math.min(h, tall) && shared > .45 * Math.max(h, tall) && x0 < s[2] + 6 && x1 > s[0] - 6
    })
    if (s) { s[0] = Math.min(s[0], x0); s[2] = Math.max(s[2], x1) } else out.push([x0, y0, x1, y1])
  }
  const row = [] // Wider lines can overlap. Read each place once.
  for (const [a, y0, b, y1] of out) {
    const x0 = Math.max(0, a - WIDER * (y1 - y0)), x1 = Math.min(1280, b + WIDER * (y1 - y0))
    const s = row.find(s => Math.min(y1, s[3]) - Math.max(y0, s[1]) > SAME * Math.max(y1 - y0, s[3] - s[1]) && x0 <= s[2] && x1 >= s[0])
    if (s) { s[0] = Math.min(s[0], x0); s[2] = Math.max(s[2], x1) } else row.push([x0, y0, x1, y1])
  }
  return row
}

export function tiles(lines) {
  const where = [], owner = []
  lines.forEach(([x0, y0, x1, y1], k) => {
    const s = LINE / (y1 - y0)
    for (let j = 0; j < Math.max(1, Math.ceil((x1 - x0) * s / CORE)); j++) {
      where.push(x0 - LEFT / s + j * CORE / s, y0 - TOP / s, s)
      owner.push(k)
    }
  })
  return { where: new Float32Array(where), owner }
}

export function runs({ parts, where, owner, lines }, threshold) {
  const out = []
  owner.forEach((k, i) => {
    const [, y0, x1, y1] = lines[k], x = where[3 * i], s = where[3 * i + 2]
    let from = -1, last = -1, best = 0
    const close = () => {
      const a = x + (LEFT + from * STRIDE) / s, b = x + (LEFT + (last + 1) * STRIDE) / s
      if (from >= 0 && a < x1 + 4) out.push({ score: best, box: [a, y0, Math.min(b, x1 + 4), y1] })
    }
    for (let c = 0; c < CORE / STRIDE; c++) {
      const p = 1 / (1 + Math.exp(-parts[i * COLUMNS + LEFT / STRIDE + c]))
      if (!(p >= threshold)) continue
      if (c - last > 4 || from < 0) { close(); from = c; best = 0 }
      last = c
      best = Math.max(best, p)
    }
    close()
  })
  return out
}

export function bestLabel([x0, y0, x1, y1], queries, propose, count) {
  const sum = new Array(count).fill(0)
  for (const { k, score, box: b } of queries) if (score >= propose)
    sum[k] += Math.max(0, Math.min(b[2], x1) - Math.max(b[0], x0)) * Math.max(0, Math.min(b[3], y1) - Math.max(b[1], y0)) * score
  return sum.indexOf(Math.max(...sum))
}
