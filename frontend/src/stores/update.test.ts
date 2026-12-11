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
    expect(store.offer).toEqual(OFFER)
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

describe('in the desktop app, an update', () => {
  it('is looked for by the app when the reader asks', async () => {
    const check = vi.fn()
    vi.stubGlobal('window', { sosUpdates: { check } })
    await useUpdateStore().check({ asked: true })
    expect(check).toHaveBeenCalledOnce()
  })

  it('is not looked for by the pages when they open, as the app looks for one itself', async () => {
    const check = vi.fn()
    vi.stubGlobal('window', { sosUpdates: { check } })
    await useUpdateStore().check()
    expect(check).not.toHaveBeenCalled()
  })
})
