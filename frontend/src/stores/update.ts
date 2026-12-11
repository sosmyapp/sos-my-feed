import { defineStore } from 'pinia'
import { isNative, updateStep } from '../native'

interface Offer {
  current: string
  version: string
  /** The release's page, which says what changed. */
  notes: string
}

declare global {
  interface Window {
    /** The desktop app's updater, from desktop/src/preload.ts: it says what it finds itself. */
    sosUpdates?: { check(): void }
  }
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
  }),
  actions: {
    /** Looks for a newer version; `asked` when the reader asked, rather than as the app opens. */
    async check({ asked = false } = {}) {
      if (window.sosUpdates) return void (asked && window.sosUpdates.check())
      if (!isNative() || this.status === 'checking' || this.status === 'downloading') return
      this.status = 'checking'
      try {
        const answer = await updateStep('check')
        const found = (await answer.json()) as Partial<Offer>
        this.current = found.current ?? this.current
        if (!answer.ok) throw new Error(`HTTP ${answer.status}`)
        this.offer = found.version ? (found as Offer) : null
        this.shown = !!this.offer
        this.status = this.offer ? 'offered' : 'latest'
      } catch {
        this.status = 'uncheckable'
      }
    },
    async install() {
      if (this.status === 'downloading') return
      const mine = ++download
      this.status = 'downloading'
      this.progress = 0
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
