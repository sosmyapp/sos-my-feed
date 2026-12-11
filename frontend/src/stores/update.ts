import { defineStore } from 'pinia'
import { isNative, updateStep } from '../native'

interface Offer {
  current: string
  version: string
  /** The release's page, which says what changed. */
  notes: string
  /** Whether the app installs it itself; in a browser it is downloaded from the release's page,
   * and the desktop app opens that page itself. */
  installable: boolean
}

declare global {
  interface Window {
    /** The desktop app's updater, from desktop/src/preload.ts. */
    sosUpdates?: {
      /** The newer version the app finds; rejects when GitHub cannot be asked. */
      check(): Promise<{ version: string; installable: boolean } | null>
      /** Installs it and restarts when the app can, else opens its download page. */
      install(): Promise<void>
    }
  }
}

const REPOSITORY = 'sosmyapp/sos-my-feed'
const LATEST_RELEASE = `https://api.github.com/repos/${REPOSITORY}/releases/latest`
// Links are accepted only to this project's releases.
const RELEASES = `https://github.com/${REPOSITORY}/releases/`

const parse = (version: string) => (/^\d+\.\d+\.\d+$/.test(version) ? version.split('.').map(Number) : null)

/** Whether `candidate` is a later x.y.z version than `current`. */
function isNewer(candidate: string, current: string): boolean {
  const [a, b] = [parse(candidate), parse(current)]
  if (!a || !b) return false
  const differs = a.findIndex((part, i) => part !== b[i])
  return differs >= 0 && a[differs] > b[differs]
}

/** The newer version that GitHub's reply about the latest release names, as the desktop and
 * Android apps find it; the reply comes from the network, so every field is checked. */
function newerRelease(reply: unknown, current: string): Offer | null {
  if (typeof reply !== 'object' || reply === null) return null
  const release = reply as Record<string, unknown>
  if (release.draft !== false || release.prerelease !== false || typeof release.tag_name !== 'string') return null
  const version = release.tag_name.replace(/^v/, '')
  if (!release.tag_name.startsWith('v') || !isNewer(version, current)) return null
  const page = release.html_url
  const notes = typeof page === 'string' && page.startsWith(RELEASES) ? page : `${RELEASES}latest`
  return { current, version, notes, installable: false }
}

// Bumped for every download, so that one put off no longer says how it ended.
let download = 0

/** The app's version, and a newer one: the Android app's is downloaded by the app and installed
 * by Android; the desktop app offers its own. */
export const useUpdateStore = defineStore('update', {
  state: () => ({
    status: 'idle' as 'idle' | 'checking' | 'latest' | 'uncheckable' | 'offered' | 'downloading' | 'installing' | 'failed',
    current: __APP_VERSION__,
    offer: null as Offer | null,
    /** Whether the offer is to be shown; not once it was put off. */
    shown: false,
    /** How much is downloaded, in percent. */
    progress: 0,
    /** Why an update could not be looked for. */
    error: '',
  }),
  actions: {
    /** Looks for a newer version; `asked` when the reader asked, rather than as the app opens. */
    async check({ asked = false } = {}) {
      this.error = ''
      if (window.sosUpdates) return asked ? this.checkDesktop() : undefined
      if (!isNative()) return asked ? this.checkGitHub() : undefined
      if (this.status === 'checking' || this.status === 'downloading') return
      this.status = 'checking'
      try {
        const answer = await updateStep('check')
        const found = (await answer.json()) as Partial<Offer>
        this.current = found.current ?? this.current
        if (!answer.ok) throw new Error(`HTTP ${answer.status}`)
        this.offer = found.version ? ({ ...found, installable: true } as Offer) : null
        // Asked for in Settings, it is offered there.
        this.shown = !!this.offer && !asked
        this.status = this.offer ? 'offered' : 'latest'
      } catch (e) {
        this.fail(e)
      }
    },
    /** In the desktop app, which looks for one itself when it opens. */
    async checkDesktop() {
      if (this.status === 'checking' || this.status === 'downloading') return
      this.status = 'checking'
      try {
        const found = await window.sosUpdates!.check()
        this.offer = found && { current: this.current, version: found.version, notes: '', installable: found.installable }
        this.status = this.offer ? 'offered' : 'latest'
      } catch (e) {
        this.fail(e)
      }
    },
    /** In a browser, where the app is run from its source: says whether there is a newer
     * release, which is installed by hand. */
    async checkGitHub() {
      if (this.status === 'checking') return
      this.status = 'checking'
      try {
        const answer = await fetch(LATEST_RELEASE, { headers: { Accept: 'application/vnd.github+json' } })
        if (!answer.ok) throw new Error(`HTTP ${answer.status}`)
        this.offer = newerRelease(await answer.json(), this.current)
        this.status = this.offer ? 'offered' : 'latest'
      } catch (e) {
        this.fail(e)
      }
    },
    fail(error: unknown) {
      this.error = error instanceof Error ? error.message : String(error)
      this.status = 'uncheckable'
    },
    async install() {
      if (this.status === 'downloading') return
      const mine = ++download
      this.status = 'downloading'
      this.progress = 0
      if (window.sosUpdates) {
        // The window's title says how far it is, and the app says itself when it fails.
        await window.sosUpdates.install().catch(() => {})
        return void (this.status = 'offered')
      }
      // Called by the Android app while it downloads.
      window.sosProgress = (percent) => (this.progress = percent)
      const answer = await updateStep('install')
      if (mine === download) this.status = answer.ok ? 'installing' : 'failed'
    },
    /** Puts the update off until the app is opened again, or looked for in Settings. */
    later() {
      if (this.status === 'downloading') void updateStep('cancel')
      download++
      this.status = 'offered'
      this.shown = false
    },
  },
})
