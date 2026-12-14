#!/usr/bin/env node
/**
 * npm run setup:all -> installs everything Enjambre needs, one clear step at a time.
 *
 *   1. web page packages (npm)
 *   2. uv, the Python package manager (installed with pip when it is missing)
 *   3. Python and the backend packages (uv fetches Python 3.12 by itself if this computer has none)
 *   4. a .env settings file, when there is none yet
 *
 * If a step fails, it stops and says what to do. Running it again is safe.
 */
const fs = require('fs')
const path = require('path')
const { spawnSync } = require('child_process')
const { ROOT, IS_WIN, ENV_FILE, c, say, tr, hasCommand, findPython, findUv } = require('./lib')

let step = 0
const TOTAL = 4
function title(en, es) { step += 1; console.log(`\n${c.bold(`[${step}/${TOTAL}]`)} ${c.bold(tr(en, es))}`) }
function fail(en, es) {
  console.log(`\n${c.red(tr('Setup stopped:', 'La instalación se detuvo:'))} ${tr(en, es)}`)
  console.log(c.dim(tr('Fix that, then run `npm run setup:all` again (it skips what is already done).',
    'Arréglalo y ejecuta `npm run setup:all` otra vez (salta lo que ya está hecho).')))
  process.exit(1)
}
function run(cmd, args, opts = {}) {
  console.log(c.dim(`> ${[cmd, ...args].join(' ')}`))
  // npm is a .cmd file on Windows and needs a shell: pass it one plain command line (fixed words only).
  const r = cmd === 'npm'
    ? spawnSync([cmd, ...args].join(' '), { stdio: 'inherit', cwd: ROOT, shell: true, ...opts })
    : spawnSync(cmd, args, { stdio: 'inherit', cwd: ROOT, ...opts })
  return r.status === 0
}

const [maj] = process.versions.node.split('.').map(Number)
if (maj < 18) fail(`Node.js ${process.versions.node} is too old; install 18 or newer from https://nodejs.org`,
  `Node.js ${process.versions.node} es muy viejo; instala 18 o más nuevo desde https://nodejs.org`)

title('Web page packages (npm)', 'Paquetes de la página web (npm)')
if (!run('npm', ['install', '--no-audit', '--no-fund'])) fail('`npm install` failed (see the messages above).', '`npm install` falló (mira los mensajes de arriba).')
if (!run('npm', ['install', '--no-audit', '--no-fund'], { cwd: path.join(ROOT, 'frontend') }))
  fail('`npm install` in frontend/ failed (see the messages above).', '`npm install` en frontend/ falló (mira los mensajes de arriba).')

title('uv (Python package manager)', 'uv (gestor de paquetes de Python)')
let uv = findUv()
if (uv) say(`found: ${uv.join(' ')}`, `encontrado: ${uv.join(' ')}`)
else {
  const py = findPython() || (hasCommand(IS_WIN ? 'python' : 'python3') ? [IS_WIN ? 'python' : 'python3'] : null)
  if (!py) {
    fail('neither uv nor Python was found. Install uv (it brings its own Python): '
      + (IS_WIN ? '`winget install astral-sh.uv`' : '`curl -LsSf https://astral.sh/uv/install.sh | sh`')
      + ' — see https://docs.astral.sh/uv/getting-started/installation/ — then open a NEW terminal.',
    'no se encontró uv ni Python. Instala uv (trae su propio Python): '
      + (IS_WIN ? '`winget install astral-sh.uv`' : '`curl -LsSf https://astral.sh/uv/install.sh | sh`')
      + ' — ver https://docs.astral.sh/uv/getting-started/installation/ — y abre una terminal NUEVA.')
  }
  say('uv is not installed: installing it with pip (for this user only)...', 'uv no está instalado: se instala con pip (solo para este usuario)...')
  if (!run(py[0], [...py.slice(1), '-m', 'pip', 'install', '--user', '--disable-pip-version-check', 'uv']))
    fail('could not install uv with pip. Install it yourself: https://docs.astral.sh/uv/getting-started/installation/',
      'no se pudo instalar uv con pip. Instálalo tú: https://docs.astral.sh/uv/getting-started/installation/')
  uv = findUv() || [...py, '-m', 'uv']
}

title('Python and backend packages (a few minutes the first time)', 'Python y paquetes del backend (unos minutos la primera vez)')
// Python 3.12: every package has ready-made wheels for it. uv downloads it when it is not installed.
if (!run(uv[0], [...uv.slice(1), 'sync', '--python', '3.12'], { cwd: path.join(ROOT, 'backend') }))
  fail('`uv sync` failed (see the messages above). A slow or blocked internet connection is the usual cause; run it again.',
    '`uv sync` falló (mira los mensajes de arriba). Lo normal es una conexión lenta o bloqueada; ejecútalo otra vez.')

title('Settings file (.env)', 'Archivo de ajustes (.env)')
if (fs.existsSync(ENV_FILE)) say('.env already exists: kept as it is.', '.env ya existe: se deja como está.')
else {
  fs.copyFileSync(path.join(ROOT, '.env.example'), ENV_FILE)
  say('created .env from .env.example', 'se creó .env a partir de .env.example')
}

console.log(`\n${c.green(tr('Installed.', 'Instalado.'))}`)
const env = fs.readFileSync(ENV_FILE, 'utf8')
const keySet = /^[ \t]*LLM_API_KEY[ \t]*=[ \t]*(?!ollama[ \t]*$|your-key[ \t]*$)\S+/m.test(env)
if (!keySet) say(`Next: ${c.bold('npm run init')}  (enter your AI key), then ${c.bold('npm run dev')}`,
  `Siguiente: ${c.bold('npm run init')}  (pon tu clave de IA), luego ${c.bold('npm run dev')}`)
else say(`Next: ${c.bold('npm run doctor')} to check everything, then ${c.bold('npm run dev')}`,
  `Siguiente: ${c.bold('npm run doctor')} para revisar todo, luego ${c.bold('npm run dev')}`)
