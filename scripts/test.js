#!/usr/bin/env node
// npm test -> the backend's offline tests (no AI calls, no Neo4j, no cost), with backend/.venv's Python.
const fs = require('fs')
const path = require('path')
const { spawnSync } = require('child_process')
const { ROOT, VENV_PY } = require('./lib')

if (!fs.existsSync(VENV_PY)) { console.log('backend/.venv is missing: run `npm run setup:all` first'); process.exit(1) }
const r = spawnSync(VENV_PY, ['-m', 'pytest', '-q', 'tests'], { cwd: path.join(ROOT, 'backend'), stdio: 'inherit' })
process.exit(r.status === null ? 1 : r.status)
