// Small helpers shared by the setup scripts (setup, init, doctor, neo4j-install). No dependencies.
const { spawnSync } = require('child_process')
const fs = require('fs')
const net = require('net')
const path = require('path')

const ROOT = path.resolve(__dirname, '..')
const IS_WIN = process.platform === 'win32'
const ENV_FILE = path.join(ROOT, '.env')
const VENV_PY = path.join(ROOT, 'backend', '.venv', IS_WIN ? 'Scripts/python.exe' : 'bin/python')
const ES = /^es/i.test(process.env.ENJAMBRE_LANG || Intl.DateTimeFormat().resolvedOptions().locale || '')

const color = process.stdout.isTTY && !process.env.NO_COLOR
const paint = (code) => (s) => (color ? `\x1b[${code}m${s}\x1b[0m` : String(s))
const c = { green: paint(32), yellow: paint(33), red: paint(31), bold: paint(1), dim: paint(2), cyan: paint(36) }

// say('English', 'Español') prints the line in the user's language.
const say = (en, es) => console.log(ES && es ? es : en)
const tr = (en, es) => (ES && es ? es : en)

function loadEnv(file = ENV_FILE) {
  const env = {}
  if (!fs.existsSync(file)) return env
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$/)
    if (m && !line.trim().startsWith('#')) env[m[1]] = m[2].replace(/^(['"])(.*)\1$/, '$2')
  }
  return env
}

// Set (or add) KEY=value lines in .env, keeping every other line and comment as it is.
function setEnv(values, file = ENV_FILE) {
// A value of null comments the setting out. A commented "# KEY=..." example line is reused when
// the key has no active line.
  const lines = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').split(/\r?\n/) : []
  const find = (key, commented) => lines.findIndex((l) =>
    (commented ? new RegExp(`^\\s*#\\s*${key}\\s*=`) : new RegExp(`^\\s*${key}\\s*=`)).test(l))
  for (const [k, v] of Object.entries(values)) {
    const active = find(k, false)
    if (v === null) { if (active >= 0) lines[active] = `# ${lines[active].trim()}`; continue }
    const at = active >= 0 ? active : find(k, true)
    if (at >= 0) lines[at] = `${k}=${v}`
    else lines.push(`${k}=${v}`)
  }
  fs.writeFileSync(file, lines.join('\n').replace(/\n*$/, '\n'))
}

function hasCommand(cmd) {
  return spawnSync(IS_WIN ? 'where' : 'which', [cmd], { stdio: 'ignore' }).status === 0
}

function runText(cmd, args, opts = {}) {
  const r = spawnSync(cmd, args, { encoding: 'utf8', ...opts })
  return { ok: r.status === 0, out: `${r.stdout || ''}${r.stderr || ''}`.trim(), status: r.status, error: r.error }
}

// A Python 3.11+ on this computer: returns [command, ...args] or null.
function findPython() {
  const tries = IS_WIN ? [['py', '-3.12'], ['py', '-3.11'], ['python'], ['python3']] : [['python3.12'], ['python3.11'], ['python3'], ['python']]
  for (const t of tries) {
    const r = runText(t[0], [...t.slice(1), '-c', 'import sys;print("%d.%d"%sys.version_info[:2])'])
    if (r.ok) {
      const [maj, min] = r.out.split(/\s+/).pop().split('.').map(Number)
      if (maj === 3 && min >= 11) return t
    }
  }
  return null
}

// How to call uv: ['uv'] when on PATH, [python, '-m', 'uv'] when installed as a Python package, else null.
function findUv() {
  if (hasCommand('uv')) return ['uv']
  const py = findPython()
  if (py && runText(py[0], [...py.slice(1), '-m', 'uv', '--version']).ok) return [...py, '-m', 'uv']
  return null
}

function portOpen(port, host = '127.0.0.1') {
  return new Promise((resolve) => {
    const s = net.connect(port, host)
    s.setTimeout(1500, () => { s.destroy(); resolve(false) })
    s.once('connect', () => { s.destroy(); resolve(true) })
    s.once('error', () => resolve(false))
  })
}

async function getJson(url, timeoutMs = 3000) {
  const ctl = new AbortController()
  const t = setTimeout(() => ctl.abort(), timeoutMs)
  try {
    const r = await fetch(url, { signal: ctl.signal })
    return await r.json()
  } catch { return null } finally { clearTimeout(t) }
}

module.exports = { ROOT, IS_WIN, ENV_FILE, VENV_PY, ES, c, say, tr, loadEnv, setEnv, hasCommand, runText, findPython, findUv, portOpen, getJson }
