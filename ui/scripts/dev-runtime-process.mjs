/* global setTimeout */
/**
 * Process plumbing for the Windows/Linux/macOS Tauri development launcher.
 *
 * A `.cmd` shim cannot be spawned directly by Node on Windows (`spawn EINVAL`),
 * so npm is reached through its JavaScript CLI when npm supplies it, with the
 * Windows command interpreter as the documented fallback. Commands are fixed
 * here; no caller input reaches a shell.
 */
/* global process */
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { existsSync } from 'node:fs'

export const VITE_SCRIPT = 'dev:vite'
export const DEV_VITE_PORT = 1420

const NPM_CLI = /\.(?:cjs|mjs|js)$/i

export function buildNpmRun(script, options = {}) {
  const platform = options.platform ?? process.platform
  const env = options.env ?? process.env
  const execPath = options.execPath ?? process.execPath
  const exists = options.exists ?? existsSync
  const npmExecPath = env.npm_execpath
  if (typeof npmExecPath === 'string' && NPM_CLI.test(npmExecPath) && exists(npmExecPath)) {
    return {
      command: execPath,
      args: [npmExecPath, 'run', script],
      shell: false,
    }
  }
  if (platform === 'win32') {
    return {
      command: env.ComSpec || env.COMSPEC || 'cmd.exe',
      args: ['/d', '/s', '/c', `npm run ${script}`],
      shell: false,
    }
  }
  return { command: 'npm', args: ['run', script], shell: false }
}

export function buildViteSpawn(options = {}) {
  return buildNpmRun(VITE_SCRIPT, options)
}

export function buildPythonSpawn(options = {}) {
  const platform = options.platform ?? process.platform
  const env = options.env ?? process.env
  return {
    command: env.FAYD_PYTHON || (platform === 'win32' ? 'python' : 'python3'),
    args: ['-m', 'cli', 'ui', 'open', '--no-browser', '--no-local-api', '--port', String(options.port ?? 12000)],
    shell: false,
  }
}

function exited(child) {
  return !child || child.exitCode !== null || child.signalCode !== null
}

async function waitForExit(child, timeoutMs) {
  if (exited(child)) return true
  const exitedEvent = once(child, 'exit')
  const timer = new Promise((accept) => setTimeout(() => accept('timeout'), timeoutMs))
  return (await Promise.race([exitedEvent.then(() => true), timer])) === true
}

function defaultTaskkill(pid) {
  return new Promise((accept) => {
    const killer = spawn('taskkill', ['/pid', String(pid), '/T', '/F'], {
      stdio: 'ignore',
      windowsHide: true,
    })
    killer.once('error', () => accept(false))
    killer.once('exit', () => accept(true))
  })
}

export async function stopChild(child, options = {}) {
  if (exited(child)) return true
  const platform = options.platform ?? process.platform
  const timeoutMs = options.timeoutMs ?? 5000
  const pid = child.pid
  if (!pid) return true
  if (platform === 'win32') {
    const taskkill = options.taskkill ?? defaultTaskkill
    await taskkill(pid)
    return waitForExit(child, timeoutMs)
  }
  const kill = options.kill ?? process.kill
  try {
    kill(-pid, 'SIGTERM')
  } catch {
    try {
      kill(pid, 'SIGTERM')
    } catch {
      return true
    }
  }
  if (await waitForExit(child, timeoutMs)) return true
  try {
    kill(-pid, 'SIGKILL')
  } catch {
    // The group is already gone.
  }
  return waitForExit(child, 1000)
}
