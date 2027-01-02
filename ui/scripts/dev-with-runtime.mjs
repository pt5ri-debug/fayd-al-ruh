/**
 * Start the real Python runtime, then Vite, for the Tauri development shell.
 *
 * The desktop app loads the same authenticated Python-served workspace as the
 * browser. Vite is only the development front end; it proxies `/api` to the
 * loopback Python server so the browser keeps one origin and the HttpOnly
 * session cookie stays intact. Nothing here is a Tauri IPC bridge.
 */
/* global process, console, setTimeout */
import { spawn } from 'node:child_process'
import { createConnection } from 'node:net'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

import {
  buildPythonSpawn,
  buildViteSpawn,
  DEV_VITE_PORT,
  stopChild,
} from './dev-runtime-process.mjs'

const here = dirname(fileURLToPath(import.meta.url))
const uiDir = resolve(here, '..')
const root = resolve(uiDir, '..')
const port = Number(process.env.FAYD_UI_PORT || 12000)
const vitePort = Number(process.env.FAYD_UI_VITE_PORT || DEV_VITE_PORT)
const host = '127.0.0.1'

function portOpen(target = port) {
  return new Promise((accept) => {
    const socket = createConnection({ host, port: target })
    socket.setTimeout(400)
    socket.once('connect', () => {
      socket.destroy()
      accept(true)
    })
    socket.once('timeout', () => {
      socket.destroy()
      accept(false)
    })
    socket.once('error', () => accept(false))
  })
}

async function waitForPort(target = port, attempts = 120) {
  for (let index = 0; index < attempts; index += 1) {
    if (stopping) return false
    if (await portOpen(target)) return true
    await new Promise((accept) => setTimeout(accept, 500))
  }
  return false
}

let runtime = null
let vite = null
let ownedRuntime = false
let stopping = false
let stopPromise = null

function reportSpawnError(label, error) {
  const code = error?.code ? ` (${error.code})` : ''
  console.error(`[fayd] could not start ${label}${code}: ${error?.message || error}`)
}

async function shutdown(code = 0) {
  stopping = true
  if (vite) await stopChild(vite)
  if (runtime && ownedRuntime) await stopChild(runtime)
  process.exit(code)
}

function stop(code = 0) {
  if (!stopPromise) stopPromise = shutdown(code)
  return stopPromise
}

process.on('SIGINT', () => void stop(0))
process.on('SIGTERM', () => void stop(0))
if (process.platform === 'win32') process.on('SIGBREAK', () => void stop(0))

if (await portOpen()) {
  console.log(`[fayd] reusing the Python runtime already on http://${host}:${port}`)
} else {
  const spec = buildPythonSpawn({ port })
  console.log(`[fayd] starting the Python runtime with ${spec.command}`)
  runtime = spawn(spec.command, spec.args, {
    cwd: root,
    stdio: 'inherit',
    detached: process.platform !== 'win32',
    windowsHide: false,
    env: { ...process.env, PYTHONUNBUFFERED: '1' },
  })
  ownedRuntime = true
  runtime.once('error', (error) => {
    reportSpawnError('the Python runtime', error)
    void stop(1)
  })
  runtime.once('exit', (code, signal) => {
    if (!stopping) {
      console.error(
        `[fayd] the Python runtime exited${code === null ? ` from ${signal}` : ` with code ${code}`}`,
      )
      void stop(code === 0 ? 1 : code || 1)
    }
  })
  if (!(await waitForPort())) {
    if (!stopping) console.error(`[fayd] the Python runtime did not answer on http://${host}:${port}`)
    await stop(1)
  }
  console.log(`[fayd] Python runtime ready on http://${host}:${port}`)
}

if (await portOpen(vitePort)) {
  console.error(
    `[fayd] Vite is already listening on http://localhost:${vitePort}; stop it before starting Tauri dev`,
  )
  await stop(1)
}

const spec = buildViteSpawn()
console.log(`[fayd] starting Vite with ${spec.command}`)
vite = spawn(spec.command, spec.args, {
  cwd: uiDir,
  stdio: 'inherit',
  detached: process.platform !== 'win32',
  windowsHide: false,
  env: {
    ...process.env,
    FAYD_UI_RUNTIME: `http://${host}:${port}`,
    FAYD_UI_VITE_PORT: String(vitePort),
  },
})
vite.once('error', (error) => {
  reportSpawnError('Vite', error)
  void stop(1)
})
vite.once('exit', (code, signal) => {
  if (!stopping) {
    console.error(`[fayd] Vite exited${code === null ? ` from ${signal}` : ` with code ${code}`}`)
    void stop(code === 0 ? 0 : 1)
  }
})

// The runtime must not outlive a Vite failure; shutdown is idempotent.
process.on('exit', () => {
  if (!ownedRuntime || !runtime || runtime.exitCode !== null) return
  try {
    runtime.kill()
  } catch {
    // Best effort during process teardown.
  }
})
