import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { version } from '../../package.json'
import { useUpdateStore } from './update'

const OFFER = { current: '0.8.1', version: '0.9.0', notes: 'https://github.com/sosmyapp/sos-my-feed/releases/tag/v0.9.0' }

// The Android app: answers what each step of an update is answered.
function androidApp(answers: Partial<Record<string, { status: number; body?: object }>>) {
  const asked: string[] = []
  const held = new Map<string, () => void>()
  const port = {
    onmessage: null as ((event: { data: string }) => void) | null,
    postMessage(text: string) {
      const { id, update } = JSON.parse(text) as { id: number; update: string }
      asked.push(update)
      const answer = answers[update]
      const send = () =>
        port.onmessage?.({ data: JSON.stringify({ id, status: answer?.status ?? 204, body: JSON.stringify(answer?.body ?? {}) }) })
      if (answer) queueMicrotask(send)
      else held.set(update, send)
    },
  }
  vi.stubGlobal('window', { sosNative: port })
  return { asked, release: (update: string) => held.get(update)!() }
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

describe('the current version', () => {
  it('is known before an update is looked for, wherever the pages are shown', () => {
    vi.stubGlobal('window', {})
    expect(useUpdateStore().current).toBe(version)
  })
})

describe('an update', () => {
  it('is offered when the app finds a newer version', async () => {
    androidApp({ check: { status: 200, body: OFFER } })
    const store = useUpdateStore()
    await store.check()
    expect(store.offer).toEqual({ ...OFFER, installable: true })
    expect(store.shown).toBe(true)
  })

  it('is not offered when there is none', async () => {
    androidApp({ check: { status: 200, body: { current: '0.8.1' } } })
    const store = useUpdateStore()
    await store.check()
    expect(store.offer).toBeNull()
    expect(store.shown).toBe(false)
    expect(store.current).toBe('0.8.1')
    expect(store.status).toBe('latest')
  })

  it('that cannot be looked for is no offer', async () => {
    androidApp({ check: { status: 502, body: { current: '0.8.1' } } })
    const store = useUpdateStore()
    await store.check()
    expect(store.shown).toBe(false)
    expect(store.status).toBe('uncheckable')
  })

  it('is not looked for outside the Android app', async () => {
    vi.stubGlobal('window', {})
    const store = useUpdateStore()
    await store.check()
    expect(store.status).toBe('idle')
  })

  it('tells how far its download is, then leaves the rest to the phone', async () => {
    const app = androidApp({ check: { status: 200, body: OFFER } })
    const store = useUpdateStore()
    await store.check()
    const done = store.install()
    expect(store.status).toBe('downloading')
    window.sosProgress!(42)
    expect(store.progress).toBe(42)
    app.release('install')
    await done
    expect(store.status).toBe('installing')
  })

  it('that fails can be tried again', async () => {
    androidApp({ check: { status: 200, body: OFFER }, install: { status: 502 } })
    const store = useUpdateStore()
    await store.check()
    await store.install()
    expect(store.status).toBe('failed')
    expect(store.shown).toBe(true)
  })

  it('put off while it is downloaded is cancelled', async () => {
    const app = androidApp({ check: { status: 200, body: OFFER }, cancel: { status: 204 } })
    const store = useUpdateStore()
    await store.check()
    const done = store.install()
    store.later()
    expect(app.asked).toEqual(['check', 'install', 'cancel'])
    app.release('install')
    await done
    expect(store.shown).toBe(false)
    expect(store.status).toBe('offered')
  })
})

describe('asked for in Settings, an update', () => {
  it('is offered there rather than in a dialog', async () => {
    androidApp({ check: { status: 200, body: OFFER } })
    const store = useUpdateStore()
    await store.check({ asked: true })
    expect(store.status).toBe('offered')
    expect(store.offer?.installable).toBe(true)
    expect(store.shown).toBe(false)
  })
})

describe('in the desktop app, an update', () => {
  const desktopApp = (updates: object) => vi.stubGlobal('window', { sosUpdates: updates })

  it('found by the app when the reader asks is offered in the pages', async () => {
    desktopApp({ check: async () => ({ version: '99.0.0', installable: true }) })
    const store = useUpdateStore()
    await store.check({ asked: true })
    expect(store.status).toBe('offered')
    expect(store.offer).toMatchObject({ version: '99.0.0', installable: true })
    expect(store.shown).toBe(false)
  })

  it('is none when the app finds none', async () => {
    desktopApp({ check: async () => null })
    const store = useUpdateStore()
    await store.check({ asked: true })
    expect(store.status).toBe('latest')
    expect(store.offer).toBeNull()
  })

  it('that the app cannot look for is said so, with why', async () => {
    desktopApp({ check: async () => Promise.reject(new Error('GitHub answered HTTP 403')) })
    const store = useUpdateStore()
    await store.check({ asked: true })
    expect(store.status).toBe('uncheckable')
    expect(store.error).toBe('GitHub answered HTTP 403')
  })

  it('is installed by the app, which restarts or opens its download page', async () => {
    let done = () => {}
    const install = vi.fn(() => new Promise<void>((resolve) => (done = resolve)))
    desktopApp({ check: async () => ({ version: '99.0.0', installable: true }), install })
    const store = useUpdateStore()
    await store.check({ asked: true })
    const installing = store.install()
    expect(store.status).toBe('downloading')
    done()
    await installing
    expect(install).toHaveBeenCalledOnce()
    expect(store.status).toBe('offered')
  })

  it('is not looked for by the pages when they open, as the app looks for one itself', async () => {
    const check = vi.fn()
    desktopApp({ check })
    await useUpdateStore().check()
    expect(check).not.toHaveBeenCalled()
  })
})

describe('in a browser, an update', () => {
  const release = (tag: string, more: object = {}) => ({
    tag_name: tag,
    draft: false,
    prerelease: false,
    html_url: `https://github.com/sosmyapp/sos-my-feed/releases/tag/${tag}`,
    ...more,
  })
  function github(status: number, body: object) {
    const fetch = vi.fn(async () => new Response(JSON.stringify(body), { status }))
    vi.stubGlobal('window', {})
    vi.stubGlobal('fetch', fetch)
    return fetch
  }

  it('is found in the latest release of the project, and named without a dialog', async () => {
    const fetch = github(200, release('v99.0.0'))
    const store = useUpdateStore()
    await store.check({ asked: true })
    expect(fetch).toHaveBeenCalledWith('https://api.github.com/repos/sosmyapp/sos-my-feed/releases/latest', expect.anything())
    expect(store.offer).toEqual({ current: version, version: '99.0.0', notes: 'https://github.com/sosmyapp/sos-my-feed/releases/tag/v99.0.0', installable: false })
    expect(store.status).toBe('offered')
    expect(store.shown).toBe(false)
  })

  it('is none when the latest release is this version', async () => {
    github(200, release(`v${version}`))
    const store = useUpdateStore()
    await store.check({ asked: true })
    expect(store.offer).toBeNull()
    expect(store.status).toBe('latest')
  })

  it('is none when the latest release is a draft or a prerelease', async () => {
    github(200, release('v99.0.0', { prerelease: true }))
    const store = useUpdateStore()
    await store.check({ asked: true })
    expect(store.offer).toBeNull()
  })

  it('links to the releases of the project, whatever page the reply names', async () => {
    github(200, release('v99.0.0', { html_url: 'https://example.com/' }))
    const store = useUpdateStore()
    await store.check({ asked: true })
    expect(store.offer?.notes).toBe('https://github.com/sosmyapp/sos-my-feed/releases/latest')
  })

  it('that cannot be looked for is said so', async () => {
    github(403, { message: 'rate limited' })
    const store = useUpdateStore()
    await store.check({ asked: true })
    expect(store.status).toBe('uncheckable')
    expect(store.error).toBe('HTTP 403')
  })

  it('is not looked for when the pages open', async () => {
    const fetch = github(200, release('v99.0.0'))
    await useUpdateStore().check()
    expect(fetch).not.toHaveBeenCalled()
  })
})
