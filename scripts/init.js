#!/usr/bin/env node
/**
 * npm run init -> asks which AI provider you use and your key, then writes .env for you.
 *
 * The key is typed (or pasted) in your own terminal and is not shown on screen. It is written
 * only to the local .env file, which git ignores. Other settings already in .env are kept.
 */
const fs = require('fs')
const path = require('path')
const readline = require('readline')
const { spawnSync } = require('child_process')
const { ROOT, ENV_FILE, c, say, tr, loadEnv, setEnv } = require('./lib')

const PROVIDERS = [
  { name: 'OpenAI', note: tr('recommended, tested', 'recomendado, probado'), url: 'https://api.openai.com/v1',
    model: 'gpt-4o-mini', keyPage: 'https://platform.openai.com/api-keys', embed: 'openai' },
  { name: 'DeepSeek', note: tr('cheap; no embeddings, see below', 'barato; sin embeddings, ver abajo'),
    url: 'https://api.deepseek.com/v1', model: 'deepseek-chat', keyPage: 'https://platform.deepseek.com/api_keys', embed: 'ollama' },
  { name: tr('Other OpenAI-compatible service (OpenRouter, Groq, Together, LM Studio...)', 'Otro servicio compatible con OpenAI (OpenRouter, Groq, Together, LM Studio...)'),
    note: '', url: '', model: '', keyPage: '', embed: 'ollama' },
  { name: tr('Ollama on this computer (free, needs a strong GPU)', 'Ollama en esta computadora (gratis, necesita buena GPU)'),
    note: '', url: 'http://localhost:11434/v1', model: 'qwen2.5:14b', keyPage: '', embed: 'ollama', local: true },
]

let muted = false
const rl = readline.createInterface({ input: process.stdin, output: process.stdout, terminal: process.stdin.isTTY })
rl._writeToOutput = function (s) { if (!muted || s.includes('\n') || s.includes('\r')) rl.output.write(muted ? '\n' : s) }
const lines = []
let waiting = null
rl.on('line', (l) => { if (waiting) { const w = waiting; waiting = null; w(l) } else lines.push(l) })
rl.on('close', () => { if (waiting) waiting('') })
function ask(q, { hidden = false, def = '' } = {}) {
  process.stdout.write(`${q}${def ? c.dim(` [${def}]`) : ''} `)
  muted = hidden
  return new Promise((resolve) => {
    const done = (a) => { muted = false; if (hidden && !process.stdin.isTTY) process.stdout.write('\n'); resolve(a.trim().replace(/^(['"])(.*)\1$/, '$2') || def) }
    if (lines.length) done(lines.shift())
    else waiting = done
  })
}

async function main() {
  console.log(c.bold(tr('Enjambre setup: your AI key', 'Configuración de Enjambre: tu clave de IA')))
  say('Enjambre needs ONE key from an AI provider. Nothing else: no other sign-ups.',
    'Enjambre necesita UNA sola clave de un proveedor de IA. Nada más: ningún otro registro.')
  console.log('')
  if (!fs.existsSync(ENV_FILE)) {
    fs.copyFileSync(path.join(ROOT, '.env.example'), ENV_FILE)
    say('Created .env from .env.example.', 'Se creó .env a partir de .env.example.')
  } else {
    fs.copyFileSync(ENV_FILE, `${ENV_FILE}.bak`)
    say('.env already exists: only the AI settings will change (a copy was saved as .env.bak).',
      '.env ya existe: solo cambian los ajustes de IA (se guardó una copia como .env.bak).')
  }
  console.log('')
  PROVIDERS.forEach((p, i) => console.log(`  ${i + 1}) ${p.name}${p.note ? c.dim(`  (${p.note})`) : ''}`))
  const pick = Number(await ask(tr('Which one do you use?', '¿Cuál usas?'), { def: '1' }))
  const p = PROVIDERS[(pick >= 1 && pick <= PROVIDERS.length ? pick : 1) - 1]

  let url = p.url
  if (!url) url = await ask(tr('Its API address (base URL), for example https://openrouter.ai/api/v1:', 'Su dirección de API (base URL), por ejemplo https://openrouter.ai/api/v1:'))
  let key = 'ollama'
  if (!p.local) {
    if (p.keyPage) say(`Get a key at ${p.keyPage}`, `Consigue una clave en ${p.keyPage}`)
    say(c.dim('Paste it with right-click or Ctrl+V. Nothing is shown while you type; that is normal.'),
      c.dim('Pégala con clic derecho o Ctrl+V. No se muestra nada al escribir; es normal.'))
    for (let i = 0; i < 3 && (!key || key === 'ollama'); i++) {
      key = await ask(tr('Your API key:', 'Tu clave de API:'), { hidden: true })
      if (!key) say(c.yellow('The key is empty; try again.'), c.yellow('La clave está vacía; inténtalo de nuevo.'))
    }
    if (!key) { say(c.red('No key given: nothing was changed.'), c.red('No se dio una clave: no se cambió nada.')); return finish(1) }
    if (/\s/.test(key)) say(c.yellow('Note: the key contains spaces; check that you copied it whole.'), c.yellow('Ojo: la clave tiene espacios; revisa que la copiaste completa.'))
    if (p.name === 'OpenAI' && !key.startsWith('sk-')) say(c.yellow('Note: OpenAI keys usually start with "sk-".'), c.yellow('Ojo: las claves de OpenAI suelen empezar con "sk-".'))
    say(c.dim(`Key received (${key.length} characters).`), c.dim(`Clave recibida (${key.length} caracteres).`))
  }
  const model = await ask(tr('Model name:', 'Nombre del modelo:'), { def: p.model || 'gpt-4o-mini' })

  const values = {
    LLM_API_KEY: key, LLM_BASE_URL: url, LLM_MODEL_NAME: model,
    // The simulation engine's own settings now default to the ones above: one key only.
    OPENAI_API_KEY: null, OPENAI_API_BASE_URL: null,
  }
  if (p.embed === 'openai') {
    Object.assign(values, { EMBEDDING_PROVIDER: 'openai', EMBEDDING_MODEL: 'text-embedding-3-small',
      EMBEDDING_BASE_URL: url, EMBEDDING_DIMENSIONS: '768', EMBEDDING_API_KEY: null })
  } else {
    Object.assign(values, { EMBEDDING_PROVIDER: 'ollama', EMBEDDING_MODEL: 'nomic-embed-text',
      EMBEDDING_BASE_URL: 'http://localhost:11434', EMBEDDING_API_KEY: null })
  }
  setEnv(values)
  console.log('')
  say(c.green('Saved to .env (git never uploads this file).'), c.green('Guardado en .env (git nunca sube este archivo).'))
  if (p.embed !== 'openai') {
    say(c.dim('The sample company and all four modes work as is. To build a graph from YOUR OWN documents, '
      + 'Enjambre also needs embeddings: run Ollama with `ollama pull nomic-embed-text`, or put an OpenAI key in '
      + 'EMBEDDING_API_KEY with EMBEDDING_PROVIDER=openai and EMBEDDING_BASE_URL=https://api.openai.com/v1.'),
    c.dim('La empresa de ejemplo y los cuatro modos funcionan así. Para crear un grafo con TUS documentos, '
      + 'Enjambre también necesita embeddings: usa Ollama con `ollama pull nomic-embed-text`, o pon una clave de OpenAI en '
      + 'EMBEDDING_API_KEY con EMBEDDING_PROVIDER=openai y EMBEDDING_BASE_URL=https://api.openai.com/v1.'))
  }
  console.log('')
  say('Checking the key with your provider (free: it only asks for the list of models)...',
    'Probando la clave con tu proveedor (gratis: solo pide la lista de modelos)...')
  const r = spawnSync(process.execPath, [path.join(__dirname, 'doctor.js')], { stdio: 'inherit' })
  finish(r.status || 0)
}

function finish(code) { rl.close(); process.exitCode = code }

main()
