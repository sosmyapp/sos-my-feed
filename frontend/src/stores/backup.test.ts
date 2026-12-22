import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useBackupStore } from './backup'
import { useFeedsStore } from './feeds'
import { usePagesStore } from './pages'
import { useSettingsStore } from './settings'
import { useWordsStore } from './words'

const FEED = { id: 1, url: 'https://example.org/news', title: 'News', articles: [] }
const ADDED = { feeds: 1, words: 2, pages: 3 }
const SETTINGS = { language: 'en', theme: 'sos-night', refresh_minutes: 30, links_inside: true }

// A backend that holds what was restored, and answers the restoring itself as given.
function backend(status = 200, body: unknown = ADDED) {
  const kept: Record<string, unknown> = {
    '/api/feeds': [FEED],
    '/api/feeds/refresh': { feeds: [FEED], failed: ['News'] },
    '/api/words': [{ id: 1, word: 'begins' }],
    '/api/pages': [{ id: 1, title: 'An essay' }],
    '/api/settings': SETTINGS,
  }
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) =>
    url.startsWith('/api/backup')
      ? new Response(JSON.stringify(body), { status })
      : new Response(JSON.stringify(kept[url]), { status: 200 }),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}
const asked = (fetchMock: ReturnType<typeof backend>) => fetchMock.mock.calls.map(([url]) => url)

beforeEach(() => {
  vi.stubGlobal('navigator', { language: 'en-US' })
  setActivePinia(createPinia())
})
afterEach(() => vi.unstubAllGlobals())

describe('restoring a backup', () => {
  it('sends the file, shows what it added, and reads the feeds', async () => {
    const fetchMock = backend()
    const store = useBackupStore()
    await store.restore('{"version":1}', false)
    expect(fetchMock.mock.calls[0][0]).toBe('/api/backup')
    expect(fetchMock.mock.calls[0][1]!.body).toBe('{"version":1}')
    expect(store.added).toEqual(ADDED)
    expect(useWordsStore().words).toHaveLength(1)
    expect(usePagesStore().pages).toHaveLength(1)
    expect(useFeedsStore().feeds).toEqual([FEED])
    expect(useFeedsStore().failures).toEqual(['News'])
    expect(asked(fetchMock)).not.toContain('/api/settings')
    expect(store.busy).toBe(false)
  })

  it('takes over the settings when asked to', async () => {
    const fetchMock = backend()
    await useBackupStore().restore('{}', true)
    expect(fetchMock.mock.calls[0][0]).toBe('/api/backup?settings=true')
    expect(useSettingsStore().theme).toBe('sos-night')
  })

  it.each(['not json', '[]', 'null'])('refuses a file that holds %s without sending it', async (text) => {
    const fetchMock = backend()
    const store = useBackupStore()
    await store.restore(text, false)
    expect(store.error).toBe('This file is not a backup of SOS My Feed.')
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it.each([
    ['Not a backup of this app.', 'This file is not a backup of SOS My Feed.'],
    ['This backup was made by a newer version of the app.', 'This backup was made by a newer version of the app. Update the app, then import it again.'],
    ['disk full', 'Could not import the backup: disk full'],
  ])('says why when the backend answers "%s"', async (detail, shown) => {
    const fetchMock = backend(422, { detail })
    const store = useBackupStore()
    await store.restore('{}', false)
    expect(store.error).toBe(shown)
    expect(store.added).toBeNull()
    expect(store.busy).toBe(false)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })
})
