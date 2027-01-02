#!/usr/bin/env node
/* global fetch, setTimeout, WebSocket */
/**
 * Real-browser acceptance for the React workspace.
 *
 * It talks to the Chrome DevTools Protocol that an already-running browser or
 * WebView2 exposes. It adds no dependency, starts no server, and never touches
 * the Local API, a token, or an owner record. Run it only against a surface the
 * acceptance job started:
 *
 *   node ui/scripts/ui-acceptance.mjs --port 9222 --surface web
 *   node ui/scripts/ui-acceptance.mjs --port 9223 --surface desktop
 */
import process from 'node:process'

const WORKSPACES = [
  ['home', 'Home'],
  ['conversation', 'Conversation'],
  ['memory', 'Memory and knowledge'],
  ['learning', 'Learning'],
  ['characters', 'Characters'],
  ['studios', 'Studios'],
  ['settings', 'Settings'],
]

const ARABIC_WORKSPACES = [
  ['home', 'الرئيسية'],
  ['conversation', 'المحادثة'],
  ['memory', 'الذاكرة والمعرفة'],
  ['learning', 'التعلّم'],
  ['characters', 'الشخصيات'],
  ['studios', 'الاستوديوهات'],
  ['settings', 'الإعدادات'],
]

function parseArgs(argv) {
  const args = { port: 9222, surface: 'web' }
  for (let index = 0; index < argv.length; index += 1) {
    const value = argv[index]
    if (value === '--port') args.port = Number(argv[++index])
    else if (value === '--surface') args.surface = argv[++index]
  }
  return args
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

async function targetFor(port) {
  const deadline = Date.now() + 60_000
  while (Date.now() < deadline) {
    try {
      const response = await fetch(`http://127.0.0.1:${port}/json`)
      if (response.ok) {
        const targets = await response.json()
        const page = targets.find(
          (target) => target.type === 'page' && !target.url.startsWith('devtools:'),
        )
        if (page?.webSocketDebuggerUrl) return page
      }
    } catch {
      // The surface may still be starting.
    }
    await sleep(500)
  }
  throw new Error(`No page target appeared on CDP port ${port}.`)
}

class CDP {
  constructor(socket) {
    this.socket = socket
    this.nextId = 1
    this.pending = new Map()
    this.errors = []
    socket.addEventListener('message', (event) => {
      const message = JSON.parse(event.data)
      if (message.id && this.pending.has(message.id)) {
        const { resolve, reject } = this.pending.get(message.id)
        this.pending.delete(message.id)
        if (message.error) reject(new Error(message.error.message))
        else resolve(message.result)
        return
      }
      if (message.method === 'Runtime.exceptionThrown') {
        this.errors.push(message.params.exceptionDetails.text || 'JavaScript exception')
      }
      if (message.method === 'Runtime.consoleAPICalled' && message.params.type === 'error') {
        const text = (message.params.args || [])
          .map((arg) => arg.value ?? arg.description ?? '')
          .join(' ')
        if (text) this.errors.push(text)
      }
    })
  }

  send(method, params = {}) {
    const id = this.nextId++
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject })
      this.socket.send(JSON.stringify({ id, method, params }))
      setTimeout(() => {
        if (this.pending.delete(id)) reject(new Error(`${method} timed out`))
      }, 20_000)
    })
  }

  async evaluate(expression) {
    const result = await this.send('Runtime.evaluate', {
      expression,
      returnByValue: true,
      awaitPromise: true,
    })
    if (result.exceptionDetails) {
      throw new Error(result.exceptionDetails.text || 'Evaluation failed')
    }
    return result.result?.value
  }

  async waitFor(expression, timeout = 20_000) {
    const deadline = Date.now() + timeout
    while (Date.now() < deadline) {
      if (await this.evaluate(expression)) return true
      await sleep(150)
    }
    throw new Error(`Timed out waiting for: ${expression}`)
  }
}

async function connect(port) {
  const target = await targetFor(port)
  const socket = new WebSocket(target.webSocketDebuggerUrl)
  await new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true })
    socket.addEventListener('error', reject, { once: true })
  })
  const cdp = new CDP(socket)
  await cdp.send('Runtime.enable')
  await cdp.send('Page.enable')
  return cdp
}

async function clickByText(cdp, text) {
  return cdp.evaluate(`(() => {
    const button = [...document.querySelectorAll('button')].find(
      (candidate) => (candidate.textContent || '').trim() === ${JSON.stringify(text)},
    )
    if (!button) return false
    button.click()
    return true
  })()`)
}

async function runWorkspaces(cdp) {
  const results = []
  for (const [id, label] of WORKSPACES) {
    const clicked = await clickByText(cdp, label)
    if (!clicked) {
      // Home is already the opening workspace and has no separate nav button.
      if (id !== 'home') throw new Error(`The ${label} navigation button is missing.`)
      await cdp.evaluate(`window.location.hash = '#/home'`)
    }
    await cdp.waitFor(`document.querySelector('[data-workspace="${id}"]') !== null`)
    if (id === 'settings') {
      await cdp.evaluate(`(() => {
        const tab = [...document.querySelectorAll('[role="tab"]')].find(
          (candidate) => (candidate.textContent || '').trim() === 'Capabilities',
        )
        if (tab) tab.click()
        return Boolean(tab)
      })()`)
      await sleep(300)
    }
    const state = await cdp.evaluate(`(() => {
      const root = document.querySelector('[data-workspace="${id}"]')
      return {
        present: root !== null,
        sections: root ? root.querySelectorAll('[data-slot="workspace-section"]').length : 0,
        text: (root?.innerText || '').trim().length,
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
      }
    })()`)
    results.push({ id, label, ...state })
    if (!state.present || state.text < 20) {
      throw new Error(`The ${id} workspace rendered no content.`)
    }
  }
  return results
}

async function runLearning(cdp) {
  await clickByText(cdp, 'Learning')
  await cdp.waitFor(`document.querySelector('[data-workspace="learning"]') !== null`)
  await cdp.waitFor(
    `document.querySelector('[data-slot="learning-activity"]') !== null`,
    30_000,
  )
  await cdp.waitFor(
    `[...document.querySelectorAll('[data-slot="learning-activity"] select option')].length > 0`,
    30_000,
  )
  await cdp.evaluate(`(() => {
    const select = document.querySelector('[data-slot="learning-activity"] select')
    if (!select) return false
    const first = [...select.options][0]
    if (!first) return false
    select.value = first.value
    select.dispatchEvent(new Event('change', { bubbles: true }))
    return true
  })()`)
  await clickByText(cdp, 'Open the lesson')
  await cdp.waitFor(
    `(document.querySelector('[data-slot="learning-activity"]')?.innerText || '').includes('Relations the course teaches')`,
    30_000,
  )
  await clickByText(cdp, 'Start the activity')
  await cdp.waitFor(
    `document.querySelector('input[name="learning-option"]') !== null`,
    30_000,
  )

  let answers = 0
  for (let index = 0; index < 12; index += 1) {
    const completed = await cdp.evaluate(
      `(document.querySelector('[data-slot="learning-activity"]')?.innerText || '').includes('Activity completed')`,
    )
    if (completed) break
    const picked = await cdp.evaluate(`(() => {
      const input = document.querySelector('input[name="learning-option"]')
      if (!input) return false
      input.click()
      return true
    })()`)
    if (!picked) throw new Error('The learning activity offered no answer to choose.')
    await clickByText(cdp, 'Submit the answer')
    await cdp.waitFor(
      `(document.querySelector('[data-slot="learning-activity"]')?.innerText || '').match(/Correct|Not quite/) !== null`,
      30_000,
    )
    answers += 1
    const next = await clickByText(cdp, 'Next question')
    if (!next) {
      const done = await cdp.evaluate(
        `(document.querySelector('[data-slot="learning-activity"]')?.innerText || '').includes('Activity completed')`,
      )
      if (!done) throw new Error('The learning activity did not advance after an answer.')
    }
    await sleep(200)
  }

  const state = await cdp.evaluate(`(() => {
    const root = document.querySelector('[data-slot="learning-activity"]')
    const text = (root?.innerText || '').trim()
    const resources = performance.getEntriesByType('resource').map((entry) => entry.name)
    return {
      present: root !== null,
      answers: ${answers},
      completed: text.includes('Activity completed'),
      sessions: (document.querySelector('[data-slot="learning-activity"]')?.innerText || '').includes('Your learning sessions'),
      requests: {
        catalog: resources.some((name) => name.includes('/api/learning/catalog')),
        lesson: resources.some((name) => name.includes('/api/learning/lesson')),
        start: resources.some((name) => name.includes('/api/learning/start')),
        answer: resources.some((name) => name.includes('/api/learning/answer')),
        progress: resources.some((name) => name.includes('/api/learning/progress')),
      },
    }
  })()`)
  if (!state.present || state.answers < 1 || !state.completed || !state.sessions) {
    throw new Error(`The Learning activity did not complete through the real runtime: ${JSON.stringify(state)}`)
  }
  if (!Object.values(state.requests).every(Boolean)) {
    throw new Error(`The Learning activity did not call every real endpoint: ${JSON.stringify(state.requests)}`)
  }
  return state
}

async function runLanguages(cdp) {
  const englishDir = await cdp.evaluate(`document.documentElement.dir`)
  await cdp.evaluate(`(() => {
    const button = [...document.querySelectorAll('button')].find(
      (candidate) => (candidate.getAttribute('aria-label') || '') === 'العربية',
    )
    if (button) button.click()
    return Boolean(button)
  })()`)
  await cdp.waitFor(`document.documentElement.dir === 'rtl'`)
  const arabicWorkspaces = []
  for (const [id, label] of ARABIC_WORKSPACES) {
    const clicked = await clickByText(cdp, label)
    if (!clicked && id !== 'home') throw new Error(`The Arabic ${label} navigation button is missing.`)
    if (!clicked) await cdp.evaluate(`window.location.hash = '#/home'`)
    await cdp.waitFor(`document.querySelector('[data-workspace="${id}"]') !== null`)
    const text = await cdp.evaluate(
      `(document.querySelector('[data-workspace="${id}"]')?.innerText || '').trim().length`,
    )
    if (text < 20) throw new Error(`The Arabic ${id} workspace rendered no content.`)
    if (id === 'learning') {
      await cdp.waitFor(
        `(() => {
          const panel = document.querySelector('[data-slot="learning-activity"]')
          const section = panel?.closest('[data-slot="workspace-section"]')
          return (section?.innerText || '').includes('نشاط التعلّم')
        })()`,
        30_000,
      )
    }
    arabicWorkspaces.push({ id, label, text })
  }
  const arabic = await cdp.evaluate(`(() => ({
    dir: document.documentElement.dir,
    lang: document.documentElement.lang,
    workspaces: ${JSON.stringify(arabicWorkspaces)},
  }))()`)
  await cdp.evaluate(`(() => {
    const button = [...document.querySelectorAll('button')].find(
      (candidate) => (candidate.textContent || '').trim() === 'EN',
    )
    if (button) button.click()
    return Boolean(button)
  })()`)
  await cdp.waitFor(`document.documentElement.dir === 'ltr'`)
  const back = await cdp.evaluate(`document.documentElement.dir`)
  return { englishDir, arabic, back }
}

async function runThemes(cdp) {
  const before = await cdp.evaluate(`document.documentElement.classList.contains('dark')`)
  await cdp.evaluate(`(() => {
    const button = [...document.querySelectorAll('button')].find(
      (candidate) => (candidate.getAttribute('aria-label') || '') === 'Toggle appearance',
    )
    if (button) button.click()
    return Boolean(button)
  })()`)
  await cdp.waitFor(`document.documentElement.classList.contains('dark') !== ${before}`)
  const toggled = await cdp.evaluate(`document.documentElement.classList.contains('dark')`)

  const resolveTheme = async (theme) => {
    await cdp.evaluate(`localStorage.setItem('fayd.ui.theme', ${JSON.stringify(theme)})`)
    await cdp.send('Page.reload', { ignoreCache: true })
    await cdp.waitFor(`document.querySelector('[data-workspace]') !== null`)
    return cdp.evaluate(`(() => ({
      theme: localStorage.getItem('fayd.ui.theme'),
      colorScheme: document.documentElement.style.colorScheme,
      dark: document.documentElement.classList.contains('dark'),
    }))()`)
  }
  const light = await resolveTheme('light')
  const dark = await resolveTheme('dark')
  const system = await resolveTheme('system')
  return { before, toggled, light, dark, system }
}

async function main() {
  const args = parseArgs(process.argv.slice(2))
  const cdp = await connect(args.port)
  const result = {
    surface: args.surface,
    port: args.port,
    ok: false,
    workspaces: [],
    learning: null,
    languages: null,
    themes: null,
    errors: [],
  }
  try {
    const base = (await cdp.evaluate('window.location.href')).split(/[?#]/)[0]
    await cdp.evaluate("localStorage.setItem('fayd.ui.locale', 'en')")
    await cdp.send('Page.addScriptToEvaluateOnNewDocument', {
      source: "localStorage.setItem('fayd.ui.locale', 'en')",
    })
    await cdp.send('Page.navigate', { url: `${base}?fayd-acceptance=1#/home` })
    await cdp.waitFor(`document.querySelector('[data-workspace]') !== null`, 60_000)
    result.workspaces = await runWorkspaces(cdp)
    result.learning = await runLearning(cdp)
    result.languages = await runLanguages(cdp)
    result.themes = await runThemes(cdp)
    result.errors = cdp.errors
    const themesOk =
      result.themes.light.theme === 'light' &&
      result.themes.light.dark === false &&
      result.themes.dark.theme === 'dark' &&
      result.themes.dark.dark === true &&
      result.themes.system.theme === 'system' &&
      ['light', 'dark'].includes(result.themes.system.colorScheme) &&
      result.themes.system.dark === (result.themes.system.colorScheme === 'dark')
    result.ok =
      result.workspaces.length === WORKSPACES.length &&
      result.learning.completed === true &&
      result.learning.answers >= 1 &&
      Object.values(result.learning.requests).every(Boolean) &&
      result.languages.arabic.dir === 'rtl' &&
      result.languages.arabic.workspaces.length === ARABIC_WORKSPACES.length &&
      result.languages.back === 'ltr' &&
      themesOk &&
      result.errors.length === 0
  } catch (error) {
    result.errors = [...cdp.errors, error.message]
  }
  process.stdout.write(`${JSON.stringify(result, null, 2)}\n`)
  process.exit(result.ok ? 0 : 1)
}

await main()
