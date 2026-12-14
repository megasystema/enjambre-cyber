#!/usr/bin/env node
/**
 * npm run doctor           -> checks everything Enjambre needs and says how to fix what is missing
 * npm run doctor -- --quick -> skip the calls to the AI provider (no internet needed)
 *
 * Safe to paste into a GitHub issue: keys are never printed, only whether they are set.
 */
const fs = require('fs')
const path = require('path')
const { ROOT, VENV_PY, ES, c, tr, loadEnv, findUv, findPython, runText, portOpen, getJson } = require('./lib')

const quick = process.argv.includes('--quick')
const results = []
const add = (level, title, detail, fix_en = '', fix_es = '') => results.push({ level, title, detail, fix_en, fix_es })

async function main() {
  console.log(c.bold(tr('Enjambre setup check', 'Revisión de instalación de Enjambre')))
  console.log(c.dim(`${process.platform} ${process.arch}, ${new Date().toISOString().slice(0, 10)}\n`))

  const [maj] = process.versions.node.split('.').map(Number)
  if (maj >= 18) add('ok', 'Node.js', process.versions.node)
  else add('fail', 'Node.js', `${process.versions.node} (needs 18 or newer)`,
    'Install Node.js 18+ from https://nodejs.org (LTS).', 'Instala Node.js 18+ desde https://nodejs.org (LTS).')

  const rootMods = fs.existsSync(path.join(ROOT, 'node_modules'))
  const feMods = fs.existsSync(path.join(ROOT, 'frontend', 'node_modules', 'vite'))
  if (rootMods && feMods) add('ok', tr('Web page packages', 'Paquetes de la página web'), 'installed')
  else add('fail', tr('Web page packages', 'Paquetes de la página web'), 'not installed',
    'Run `npm run setup:all`.', 'Ejecuta `npm run setup:all`.')

  const uv = findUv()
  const venv = fs.existsSync(VENV_PY)
  if (venv) add('ok', tr('Backend packages', 'Paquetes del backend'), `backend/.venv${uv ? `, uv: ${uv.join(' ')}` : ''}`)
  else add('fail', tr('Backend packages', 'Paquetes del backend'), `backend/.venv missing${uv ? '' : '; uv not found'}`,
    'Run `npm run setup:all` (it installs uv and Python packages for you).',
    'Ejecuta `npm run setup:all` (instala uv y los paquetes de Python por ti).')
  if (!venv && !uv && !findPython()) add('fail', 'Python / uv', 'neither Python 3.11+ nor uv found',
    'Install uv (https://docs.astral.sh/uv/getting-started/installation/; on Windows `winget install astral-sh.uv`), then run `npm run setup:all`.',
    'Instala uv (https://docs.astral.sh/uv/getting-started/installation/; en Windows `winget install astral-sh.uv`) y luego `npm run setup:all`.')

  const env = loadEnv()
  const backendPort = Number(env.FLASK_PORT || 5001)
  const backendUp = await getJson(`http://127.0.0.1:${backendPort}/health`)
  if (backendUp) add('ok', tr('Ports', 'Puertos'), tr(`Enjambre is already running on ${backendPort}`, `Enjambre ya está en marcha en ${backendPort}`))
  else {
    const busy = []
    for (const p of [backendPort, 3000]) if (await portOpen(p)) busy.push(p)
    if (busy.length) add('warn', tr('Ports', 'Puertos'), `in use by another program: ${busy.join(', ')}`,
      `Close the program using port ${busy.join(' / ')} (or stop the earlier Enjambre with \`npm run stop\`).`,
      `Cierra el programa que usa el puerto ${busy.join(' / ')} (o detén el Enjambre anterior con \`npm run stop\`).`)
    else add('ok', tr('Ports', 'Puertos'), `${backendPort} and 3000 are free`)
  }

  // The rest is checked by the backend's own Python code, with the settings exactly as the app reads them.
  if (venv) {
    const r = runText(VENV_PY, ['-m', 'app.doctor', '--json', ...(quick ? [] : ['--live'])],
      { cwd: path.join(ROOT, 'backend'), env: { ...process.env, PYTHONIOENCODING: 'utf-8' }, timeout: 90000 })
    const line = r.out.split(/\r?\n/).reverse().find((l) => l.startsWith('{'))
    if (line) for (const x of JSON.parse(line).checks) results.push(x)
    else add('fail', tr('Backend', 'Backend'), tr('could not run the backend check', 'no se pudo ejecutar la revisión del backend'),
      `Run \`npm run setup:all\` again. Output: ${r.out.slice(-300)}`, `Ejecuta \`npm run setup:all\` otra vez. Salida: ${r.out.slice(-300)}`)
  }

  const icon = { ok: c.green('  ok '), warn: c.yellow(' warn'), fail: c.red(' FAIL') }
  for (const x of results) {
    console.log(`${icon[x.level]}  ${c.bold(x.title)}: ${x.detail}`)
    const fix = ES && x.fix_es ? x.fix_es : x.fix_en
    if (fix && x.level !== 'ok') console.log(`        ${c.cyan('→')} ${fix}`)
  }
  const fails = results.filter((x) => x.level === 'fail').length
  const warns = results.filter((x) => x.level === 'warn').length
  console.log('')
  if (fails) console.log(c.red(tr(`${fails} problem(s) to fix before Enjambre can run.`, `${fails} problema(s) por resolver antes de usar Enjambre.`)))
  else if (warns) console.log(c.yellow(tr('Ready: you can run `npm run dev`. The warnings only limit some extras.', 'Listo: puedes ejecutar `npm run dev`. Los avisos solo limitan algunos extras.')))
  else if (backendUp) console.log(c.green(tr('All good: Enjambre is running at http://localhost:3000', 'Todo bien: Enjambre está en marcha en http://localhost:3000')))
  else console.log(c.green(tr('All good: run `npm run dev` and open http://localhost:3000', 'Todo bien: ejecuta `npm run dev` y abre http://localhost:3000')))
  if (quick) console.log(c.dim(tr('(--quick: the AI key was not tested)', '(--quick: no se probó la clave de IA)')))
  console.log(c.dim(tr('Asking for help? Paste this output in a GitHub issue: it contains no keys.', '¿Pides ayuda? Pega esta salida en un issue de GitHub: no contiene claves.')))
  process.exit(fails ? 1 : 0)
}

main()
