#!/usr/bin/env node
/**
 * One-command start on Windows, macOS and Linux.
 *
 *   node scripts/dev.js            -> Neo4j (if NEO4J_HOME is set) + backend + frontend
 *   node scripts/dev.js backend    -> backend only
 *   node scripts/dev.js frontend   -> frontend only
 *   node scripts/dev.js stop       -> stop what an earlier start left running (for example after
 *                                     its window was closed), using the ids saved in .dev-pids.json
 *
 * Settings read from the root .env (optional):
 *   NEO4J_HOME       folder of a Neo4j install to start when bolt is not already up
 *   NEO4J_JAVA_HOME  Java to run that Neo4j with (Neo4j 5 needs Java 17 or 21)
 *   FRONTEND_HOST    address the web page listens on (default: all addresses, as before)
 *
 * The backend runs with backend/.venv's Python (made by `npm run setup:all`), or `uv run` without one.
 * Everything this script started is stopped when one part exits or on Ctrl+C.
 */
const { spawn, spawnSync } = require('child_process')
const fs = require('fs')
const net = require('net')
const path = require('path')

const ROOT = path.resolve(__dirname, '..')
const IS_WIN = process.platform === 'win32'
const PID_FILE = path.join(ROOT, '.dev-pids.json')
const children = []
let stopping = false

function readPids() {
  try { return JSON.parse(fs.readFileSync(PID_FILE, 'utf8')) } catch { return [] }
}

function savePids() {
  const live = children.filter((c) => c.exitCode === null).map((c) => c.pid)
  if (live.length) fs.writeFileSync(PID_FILE, JSON.stringify(live))
  else fs.rmSync(PID_FILE, { force: true })
}

function killTree(pid) {
  if (IS_WIN) spawnSync('taskkill', ['/pid', String(pid), '/T', '/F'], { stdio: 'ignore' })
  else {
    try { process.kill(-pid, 'SIGTERM') } catch { try { process.kill(pid, 'SIGTERM') } catch {} }
  }
}

// A saved id may have been reused by an unrelated program: only stop it if its command line
// still names this project folder (every part is started with a full path inside ROOT).
function isOurs(pid) {
  let cmdline = ''
  if (IS_WIN) {
    const r = spawnSync('powershell', ['-NoProfile', '-Command',
      `(Get-CimInstance Win32_Process -Filter "ProcessId=${Number(pid)}").CommandLine`], { encoding: 'utf8' })
    cmdline = r.stdout || ''
  } else {
    cmdline = spawnSync('ps', ['-o', 'args=', '-p', String(pid)], { encoding: 'utf8' }).stdout || ''
  }
  return cmdline.toLowerCase().includes(ROOT.toLowerCase())
}

// Command-line signatures of the parts this script starts, all with full paths inside ROOT.
function signatures() {
  const env = loadEnv()
  const sigs = [
    path.join(ROOT, 'backend', '.venv'),                       // backend (directly or through uv)
    path.join(ROOT, 'frontend', 'node_modules', 'vite'),       // web page
  ]
  if (env.NEO4J_HOME) sigs.push(path.resolve(ROOT, env.NEO4J_HOME))
  return sigs.map((s) => s.toLowerCase())
}

function listProcesses() {
  if (IS_WIN) {
    const r = spawnSync('powershell', ['-NoProfile', '-Command',
      'Get-CimInstance Win32_Process | ForEach-Object { "$($_.ProcessId)`t$($_.CommandLine)" }'],
      { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 })
    return (r.stdout || '').split(/\r?\n/).map((l) => l.split('\t')).filter((p) => p[1])
      .map(([pid, cmd]) => ({ pid: Number(pid), cmd }))
  }
  const r = spawnSync('ps', ['-eo', 'pid=,args='], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 })
  return (r.stdout || '').split('\n').map((l) => l.trim().match(/^(\d+)\s+(.*)$/)).filter(Boolean)
    .map((m) => ({ pid: Number(m[1]), cmd: m[2] }))
}

function stopSaved() {
  const pids = readPids()
  const ours = pids.filter(isOurs)
  ours.forEach(killTree)
  fs.rmSync(PID_FILE, { force: true })
  const skipped = pids.filter((p) => !ours.includes(p))
  console.log(ours.length ? `stopped ${ours.length} process tree(s): ${ours.join(', ')}` : 'nothing recorded was running')
  if (skipped.length) console.log(`skipped ${skipped.join(', ')}: no longer this project's processes`)
  // Children whose parent died first (for example Flask's reloader) escape the tree kill:
  // stop anything still running this project's own backend, web page or Neo4j.
  const sigs = signatures()
  const strays = listProcesses().filter((p) => p.pid !== process.pid &&
    sigs.some((s) => p.cmd.toLowerCase().includes(s)))
  strays.forEach((p) => killTree(p.pid))
  if (strays.length) console.log(`also stopped ${strays.length} leftover process(es): ${strays.map((p) => p.pid).join(', ')}`)
}

function loadEnv() {
  const file = path.join(ROOT, '.env')
  const env = {}
  if (!fs.existsSync(file)) return env
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$/)
    if (m && !line.trim().startsWith('#')) env[m[1]] = m[2].replace(/^(['"])(.*)\1$/, '$2')
  }
  return env
}

function log(name, text) {
  for (const line of String(text).split(/\r?\n/)) if (line.trim()) console.log(`[${name}] ${line}`)
}

function run(name, cmd, args, opts = {}) {
  // detached on Unix gives each part its own process group, so the whole tree can be stopped
  // No shell wrapper (except for Neo4j's .bat), so the saved id is the real process and
  // `stop` can still reach it if this launcher was killed without cleaning up.
  const child = spawn(cmd, args, { cwd: ROOT, shell: false, detached: !IS_WIN, ...opts })
  child.stdout.on('data', (d) => log(name, d))
  child.stderr.on('data', (d) => log(name, d))
  child.on('exit', (code) => {
    log(name, `exited with code ${code}`)
    stopAll(code || 0)
  })
  children.push(child)
  savePids()
  return child
}

function stopAll(code) {
  if (stopping) return
  stopping = true
  children.filter((c) => c.exitCode === null).forEach((c) => killTree(c.pid))
  fs.rmSync(PID_FILE, { force: true })
  process.exit(code)
}

function portOpen(port, host = '127.0.0.1') {
  return new Promise((resolve) => {
    const s = net.connect(port, host)
    s.once('connect', () => { s.destroy(); resolve(true) })
    s.once('error', () => resolve(false))
  })
}

function hasCommand(cmd) {
  const r = spawnSync(IS_WIN ? 'where' : 'which', [cmd], { stdio: 'ignore' })
  return r.status === 0
}

async function startNeo4j(env) {
  const home = env.NEO4J_HOME
  if (!home) return
  const boltPort = Number((env.NEO4J_URI || '').match(/:(\d+)\s*$/)?.[1] || 7687)
  if (await portOpen(boltPort)) {
    log('neo4j', `already running on port ${boltPort}`)
    return
  }
  const neo4jHome = path.resolve(ROOT, home)
  const bin = path.join(neo4jHome, 'bin', IS_WIN ? 'neo4j.bat' : 'neo4j')
  if (!fs.existsSync(bin)) {
    log('neo4j', `NEO4J_HOME has no ${bin}; start Neo4j yourself`)
    return
  }
  const childEnv = { ...process.env }
  if (env.NEO4J_JAVA_HOME) childEnv.JAVA_HOME = path.resolve(ROOT, env.NEO4J_JAVA_HOME)
  if (IS_WIN) run('neo4j', `"${bin}" console`, [], { cwd: neo4jHome, env: childEnv, shell: true })
  else run('neo4j', bin, ['console'], { cwd: neo4jHome, env: childEnv })
  for (let i = 0; i < 90; i++) {
    if (await portOpen(boltPort)) { log('neo4j', 'ready'); return }
    await new Promise((r) => setTimeout(r, 1000))
  }
  log('neo4j', 'did not open its port within 90 s')
  stopAll(1)
}

function startBackend() {
  const backend = path.join(ROOT, 'backend')
  const py = path.join(backend, '.venv', IS_WIN ? 'Scripts/python.exe' : 'bin/python')
  if (fs.existsSync(py)) return run('backend', py, ['run.py'], { cwd: backend })
  if (hasCommand('uv')) {
    return run('backend', 'uv', ['run', '--project', backend, 'python', 'run.py'], { cwd: backend })
  }
  log('backend', 'the backend is not installed yet: run `npm run setup:all` first')
  return stopAll(1)
}

function startFrontend(env) {
  const host = env.FRONTEND_HOST || process.env.FRONTEND_HOST
  const vite = path.join(ROOT, 'frontend', 'node_modules', 'vite', 'bin', 'vite.js')
  if (!fs.existsSync(vite)) {
    log('frontend', 'frontend/node_modules is missing: run `npm run setup` first')
    return stopAll(1)
  }
  const args = [vite, host ? `--host=${host}` : '--host']
  return run('frontend', process.execPath, args, { cwd: path.join(ROOT, 'frontend') })
}

async function main() {
  const only = process.argv[2]
  if (only === 'stop') return stopSaved()
  if (readPids().length) {
    console.log('An earlier start is still recorded in .dev-pids.json. Run `npm run stop` first.')
    process.exit(1)
  }
  const env = loadEnv()
  process.on('SIGINT', () => stopAll(0))
  process.on('SIGTERM', () => stopAll(0))
  if (only === 'backend') return startBackend()
  if (only === 'frontend') return startFrontend(env)
  if (!fs.existsSync(path.join(ROOT, '.env'))) {
    console.log('No .env settings file yet: run `npm run init` to enter your AI key. Starting anyway;')
    console.log('the start page will show what is missing.')
  }
  await startNeo4j(env)
  startBackend()
  startFrontend(env)
  // Say where to go once both parts answer (the web page port can move if 3000 is taken: Vite prints it).
  const backendPort = Number(env.FLASK_PORT || 5001)
  for (let i = 0; i < 120 && !stopping; i++) {
    if (await portOpen(backendPort) && await portOpen(3000)) {
      console.log('\n  Enjambre is ready: open http://localhost:3000   (stop: Ctrl+C, or `npm run stop`)')
      console.log('  Problems? Run `npm run doctor` in another terminal.\n')
      return
    }
    await new Promise((r) => setTimeout(r, 1000))
  }
}

main()
