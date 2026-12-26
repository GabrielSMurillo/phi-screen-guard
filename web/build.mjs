// Copies the page, the model and the ONNX runtime into dist. Nothing is loaded from another site.
import { cpSync, mkdirSync, rmSync } from 'node:fs'

rmSync('dist', { recursive: true, force: true })
cpSync('public', 'dist', { recursive: true })
mkdirSync('dist/ort')
for (const f of ['ort.wasm.min.mjs', 'ort-wasm-simd-threaded.mjs', 'ort-wasm-simd-threaded.wasm'])
  cpSync(`node_modules/onnxruntime-web/dist/${f}`, `dist/ort/${f}`)
cpSync('../model', 'dist/model', { recursive: true })
