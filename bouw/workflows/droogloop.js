// Gebruik: node bouw/workflows/droogloop.js <script.js> <args.json> [uitvoermap]
// Droogloop: voert een workflowscript uit met nep-agents en schrijft de prompts weg.
const fs = require('fs')
const path = require('path')
const file = process.argv[2]
const argsJson = process.argv[3] ? JSON.parse(fs.readFileSync(process.argv[3], 'utf8')) : undefined
let src = fs.readFileSync(file, 'utf8').replace('export const meta', 'const meta')
const prompts = []
const agent = async (prompt, opts) => {
  prompts.push({ label: (opts && opts.label) || '?', phase: opts && opts.phase, len: prompt.length, prompt })
  const s = (opts && opts.schema && opts.schema.properties) || {}
  const out = {}
  for (const k of Object.keys(s)) {
    const t = s[k]
    if (t.enum) out[k] = t.enum[0]
    else if (t.type === 'array') out[k] = []
    else if (t.type === 'integer') out[k] = 1
    else if (t.type === 'boolean') out[k] = true
    else out[k] = 'x'
  }
  return out
}
const parallel = async (thunks) => Promise.all(thunks.map(t => t().catch(e => { console.log('THUNK ERROR', e.message); return null })))
const pipeline = async (items, ...stages) => Promise.all(items.map(async (it, i) => { let r = it; for (const st of stages) r = await st(r, it, i); return r }))
const phase = () => {}
const log = (m) => console.log('LOG', m)
const fn = new Function('agent', 'parallel', 'pipeline', 'phase', 'log', 'args', 'budget', 'workflow', `return (async () => {\n${src}\n})()`)
fn(agent, parallel, pipeline, phase, log, argsJson, { total: null, spent: () => 0, remaining: () => Infinity }, async () => null).then(res => {
  const outdir = process.argv[4] || path.join(require('os').tmpdir(), 'kb-droogloop', path.basename(file, '.js'))
  fs.mkdirSync(outdir, { recursive: true })
  prompts.forEach((p, i) => fs.writeFileSync(path.join(outdir, `${String(i).padStart(2, '0')}-${p.label}.txt`), p.prompt))
  console.log(path.basename(file), 'agents:', prompts.map(p => `${p.label}(${p.len})`).join(', '))
  const bad = prompts.filter(p => /undefined|\[object Object\]|\$\{/.test(p.prompt)).map(p => p.label)
  console.log('verdachte prompts (undefined / [object Object] / ${):', bad.length ? bad : 'geen')
  console.log('resultaat-sleutels:', res && Object.keys(res))
}).catch(e => { console.log('FOUT', e.stack) })
