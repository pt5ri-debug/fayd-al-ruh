import { EventEmitter } from 'node:events'

import { describe, expect, it, vi } from 'vitest'

import {
  buildNpmRun,
  buildPythonSpawn,
  buildViteSpawn,
  stopChild,
} from './dev-runtime-process.mjs'

function fakeChild(pid = 4242) {
  const child = new EventEmitter()
  child.pid = pid
  child.exitCode = null
  child.signalCode = null
  return child
}

describe('development process commands', () => {
  it('runs npm through its JavaScript CLI when npm supplies one', () => {
    const spec = buildViteSpawn({
      platform: 'win32',
      env: { npm_execpath: 'C:\\node\\npm-cli.js' },
      execPath: 'C:\\node\\node.exe',
      exists: () => true,
    })
    expect(spec).toEqual({
      command: 'C:\\node\\node.exe',
      args: ['C:\\node\\npm-cli.js', 'run', 'dev:vite'],
      shell: false,
    })
  })

  it('falls back to the Windows command interpreter without a JavaScript npm CLI', () => {
    const spec = buildViteSpawn({
      platform: 'win32',
      env: { ComSpec: 'C:\\Windows\\System32\\cmd.exe' },
      exists: () => false,
    })
    expect(spec.command).toBe('C:\\Windows\\System32\\cmd.exe')
    expect(spec.args).toEqual(['/d', '/s', '/c', 'npm run dev:vite'])
    expect(spec.shell).toBe(false)
  })

  it('spawns npm directly on Linux and macOS', () => {
    expect(buildViteSpawn({ platform: 'linux', env: {} })).toEqual({
      command: 'npm',
      args: ['run', 'dev:vite'],
      shell: false,
    })
    expect(buildNpmRun('other', { platform: 'darwin', env: {} }).args).toEqual(['run', 'other'])
  })

  it('names the Python runtime per platform and keeps the loopback port', () => {
    expect(buildPythonSpawn({ platform: 'win32', env: {} }).command).toBe('python')
    expect(buildPythonSpawn({ platform: 'linux', env: {} }).command).toBe('python3')
    const spec = buildPythonSpawn({ platform: 'linux', env: { FAYD_PYTHON: 'py' }, port: 12100 })
    expect(spec.command).toBe('py')
    expect(spec.args).toContain('--port')
    expect(spec.args).toContain('12100')
    expect(spec.args).toContain('--no-local-api')
  })
})

describe('owned child shutdown', () => {
  it('uses a tree taskkill on Windows', async () => {
    const child = fakeChild()
    const taskkill = vi.fn(async (pid) => {
      expect(pid).toBe(4242)
      child.exitCode = 0
      child.emit('exit', 0, null)
    })
    await expect(stopChild(child, { platform: 'win32', taskkill, timeoutMs: 50 })).resolves.toBe(true)
    expect(taskkill).toHaveBeenCalledWith(4242)
  })

  it('signals the whole process group on POSIX', async () => {
    const child = fakeChild()
    const kill = vi.fn((pid, signal) => {
      expect(pid).toBe(-4242)
      expect(signal).toBe('SIGTERM')
      child.exitCode = 0
      child.emit('exit', 0, null)
    })
    await expect(stopChild(child, { platform: 'linux', kill, timeoutMs: 50 })).resolves.toBe(true)
  })

  it('does not signal an already-exited child', async () => {
    const child = fakeChild()
    child.exitCode = 0
    const taskkill = vi.fn()
    await expect(stopChild(child, { platform: 'win32', taskkill })).resolves.toBe(true)
    expect(taskkill).not.toHaveBeenCalled()
  })
})
