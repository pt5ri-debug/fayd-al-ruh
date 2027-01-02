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

const here = dirname(fileURLToPath(import.meta.url))
const uiDir = resolve(here, '..')
const root = resolve(uiDir, '..')
const port = Number(process.env.FAYD_UI_PORT || 12000)
const host = '127.0.0.1'
const python = process.env.FAYD_PYTHON || (process.platform === 'win32' ? 'python' : 'python3')

function portOpen() {
  return new Promise((accept) => {
    const socket = createConnection({ host, port })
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

async function waitForPort(attempts = 120) {
  for (let index = 0; index < attempts; index += 1) {
    if (await portOpen()) return true
    await new Promise((accept) => setTimeout(accept, 500))
  }
  return false
}

let runtime = null
let vite = null
let stopping = false

function stop(code = 0) {
  if (stopping) return
  stopping = true
  if (vite) vite.kill()
  if (runtime) runtime.kill()
  process.exit(code)
}

process.on('SIGINT', () => stop(0))
process.on('SIGTERM', () => stop(0))

if (!(await portOpen())) {
  runtime = spawn(
    python,
    ['-m', 'cli', 'ui', 'open', '--no-browser', '--no-local-api', '--port', String(port)],
    { cwd: root, stdio: 'inherit', env: { ...process.env, PYTHONUNBUFFERED: '1' } },
  )
  runtime.once('exit', (code, signal) => {
    if (!stopping && code !== 0 && signal === null) {
      console.error(`[fayd] the Python runtime exited with code ${code}`)
      stop(code || 1)
    }
  })
  if (!(await waitForPort())) {
    console.error(`[fayd] the Python runtime did not answer on http://${host}:${port}`)
    stop(1)
  }
  console.log(`[fayd] Python runtime ready on http://${host}:${port}`)
} else {
  console.log(`[fayd] reusing the Python runtime already on http://${host}:${port}`)
}

const npm = process.platform === 'win32' ? 'npm.cmd' : 'npm'
vite = spawn(npm, ['run', 'dev:vite'], {
  cwd: uiDir,
  stdio: 'inherit',
  env: { ...process.env, FAYD_UI_RUNTIME: `http://${host}:${port}` },
})
vite.once('exit', (code) => stop(code || 0))
