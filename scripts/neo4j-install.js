#!/usr/bin/env node
/**
 * npm run neo4j:install -> downloads Neo4j Community and the Java it needs into tools/ (inside this
 * folder, nothing installed system-wide, no Docker, no admin rights), sets its password and writes
 * NEO4J_HOME / NEO4J_JAVA_HOME into .env. After that `npm run dev` starts Neo4j by itself.
 *
 * Downloads (about 160 MB + 200 MB), only from the official sites:
 *   Neo4j Community 5.26 LTS  https://dist.neo4j.org
 *   Eclipse Temurin Java 21   https://api.adoptium.net
 * Neo4j is only needed to build graphs from your own documents: the sample company works without it.
 */
const fs = require('fs')
const path = require('path')
const { pipeline } = require('stream/promises')
const { Readable } = require('stream')
const { spawnSync } = require('child_process')
const { ROOT, IS_WIN, ENV_FILE, c, say, tr, loadEnv, setEnv } = require('./lib')

const NEO4J_VERSION = '5.26.0'
const PASSWORD = loadEnv().NEO4J_PASSWORD || 'mirofish'
const TOOLS = path.join(ROOT, 'tools')
const OS = IS_WIN ? 'windows' : process.platform === 'darwin' ? 'mac' : 'linux'
const ARCH = process.arch === 'arm64' ? 'aarch64' : 'x64'

function fail(en, es) { console.log(c.red(tr(en, es))); process.exit(1) }

async function download(url, file) {
  console.log(c.dim(`  ${url}`))
  const r = await fetch(url, { redirect: 'follow' })
  if (!r.ok) throw new Error(`HTTP ${r.status} for ${url}`)
  const total = Number(r.headers.get('content-length')) || 0
  let got = 0; let shown = -1
  const body = Readable.fromWeb(r.body)
  body.on('data', (chunk) => {
    got += chunk.length
    const pct = total ? Math.floor((got / total) * 100) : -1
    if (process.stdout.isTTY && pct !== shown && pct % 5 === 0) {
      shown = pct
      process.stdout.write(`\r  ${(got / 1048576).toFixed(0)} MB${total ? ` / ${(total / 1048576).toFixed(0)} MB (${pct}%)` : ''}   `)
    }
  })
  await pipeline(body, fs.createWriteStream(file))
  if (process.stdout.isTTY) process.stdout.write('\n')
}

function extract(archive, into) {
  // tar opens both .zip and .tar.gz (Windows 10+ ships bsdtar as tar.exe).
  // On Windows use the system's own tar.exe: Git's tar, often first on PATH, cannot open "C:\\..." paths or zips.
  const tar = IS_WIN ? path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'tar.exe') : 'tar'
  const r = spawnSync(tar, ['-xf', archive, '-C', into], { stdio: 'inherit' })
  if (r.status !== 0) {
    const e = new Error(`could not unpack ${path.basename(archive)} (delete the tools folder and run it again)`)
    e.unpack = true
    throw e
  }
}

function newestDir(prefix) {
  const dirs = fs.readdirSync(TOOLS).filter((d) => d.startsWith(prefix) && fs.statSync(path.join(TOOLS, d)).isDirectory())
  return dirs.sort().pop()
}

async function main() {
  console.log(c.bold(tr('Neo4j for Enjambre (local, no Docker)', 'Neo4j para Enjambre (local, sin Docker)')))
  fs.mkdirSync(TOOLS, { recursive: true })

  // 1. Java 21
  let jdk = newestDir('jdk-21')
  if (jdk) say(`Java already here: tools/${jdk}`, `Java ya está aquí: tools/${jdk}`)
  else {
    say('Downloading Java 21 (Eclipse Temurin)...', 'Descargando Java 21 (Eclipse Temurin)...')
    const file = path.join(TOOLS, `jdk21.${IS_WIN ? 'zip' : 'tar.gz'}`)
    await download(`https://api.adoptium.net/v3/binary/latest/21/ga/${OS}/${ARCH}/jdk/hotspot/normal/eclipse`, file)
    extract(file, TOOLS)
    fs.rmSync(file)
    jdk = newestDir('jdk-21')
    if (!jdk) fail('Java was downloaded but its folder was not found in tools/.', 'Java se descargó pero no se encontró su carpeta en tools/.')
  }
  let javaHome = path.join('tools', jdk)
  if (fs.existsSync(path.join(ROOT, javaHome, 'Contents', 'Home'))) javaHome = path.join(javaHome, 'Contents', 'Home') // macOS

  // 2. Neo4j
  const neoDir = `neo4j-community-${NEO4J_VERSION}`
  const neoHome = path.join(TOOLS, neoDir)
  const fresh = !fs.existsSync(neoHome)
  if (!fresh) say(`Neo4j already here: tools/${neoDir}`, `Neo4j ya está aquí: tools/${neoDir}`)
  else {
    say(`Downloading Neo4j Community ${NEO4J_VERSION}...`, `Descargando Neo4j Community ${NEO4J_VERSION}...`)
    const file = path.join(TOOLS, `neo4j.${IS_WIN ? 'zip' : 'tar.gz'}`)
    await download(`https://dist.neo4j.org/${neoDir}-${IS_WIN ? 'windows.zip' : 'unix.tar.gz'}`, file)
    extract(file, TOOLS)
    fs.rmSync(file)
  }

  // 3. Password (only possible before Neo4j's first start)
  if (fresh) {
    const admin = path.join(neoHome, 'bin', IS_WIN ? 'neo4j-admin.bat' : 'neo4j-admin')
    const opts = { stdio: 'inherit', env: { ...process.env, JAVA_HOME: path.join(ROOT, javaHome) } }
    // neo4j-admin is a .bat on Windows: run it through the shell as one command line.
    const r = IS_WIN
      ? spawnSync(`"${admin}" dbms set-initial-password "${PASSWORD.replace(/"/g, '')}"`, { ...opts, shell: true })
      : spawnSync(admin, ['dbms', 'set-initial-password', PASSWORD], opts)
    if (r.status !== 0) say(c.yellow('Could not set the password; Neo4j will ask you to change "neo4j" on first login.'),
      c.yellow('No se pudo poner la contraseña; Neo4j pedirá cambiar "neo4j" al primer inicio.'))
  }

  // 4. Settings
  if (!fs.existsSync(ENV_FILE)) fs.copyFileSync(path.join(ROOT, '.env.example'), ENV_FILE)
  setEnv({ NEO4J_HOME: path.join('tools', neoDir).replace(/\\/g, '/'), NEO4J_JAVA_HOME: javaHome.replace(/\\/g, '/'),
    NEO4J_URI: 'bolt://localhost:7687', NEO4J_USER: 'neo4j', NEO4J_PASSWORD: PASSWORD })
  console.log('')
  say(c.green(`Done. .env now points to tools/${neoDir}; \`npm run dev\` starts Neo4j with the rest.`),
    c.green(`Listo. .env apunta a tools/${neoDir}; \`npm run dev\` inicia Neo4j junto con lo demás.`))
}

main().catch((e) => e.unpack
  ? fail(`Neo4j install failed: ${e.message}.`, `La instalación de Neo4j falló: ${e.message}.`)
  : fail(`Neo4j install failed: ${e.message}. Check your internet connection and run it again.`,
    `La instalación de Neo4j falló: ${e.message}. Revisa tu conexión a internet y ejecútalo otra vez.`))
