import { defineStore } from 'pinia'
import { api } from '../api'
import { t } from '../i18n'
import { useFeedsStore } from './feeds'
import { usePagesStore } from './pages'
import { useSettingsStore } from './settings'
import { useWordsStore } from './words'

/** How much a backup added to what was kept here. */
interface Added {
  feeds: number
  words: number
  pages: number
}

/** What the backend's answers to a file it refuses mean to the reader. */
function refusal(detail: string): string {
  if (detail === 'Not a backup of this app.') return t('backup.invalid')
  if (detail === 'This backup was made by a newer version of the app.') return t('backup.newer')
  return t('backup.failed', { error: detail })
}

function parsed(text: string): object | null {
  try {
    const value: unknown = JSON.parse(text)
    return value && typeof value === 'object' && !Array.isArray(value) ? value : null
  } catch {
    return null
  }
}

/** Restoring a backup made on another device. */
export const useBackupStore = defineStore('backup', {
  state: () => ({
    busy: false,
    // What the last restoring added; null when there is nothing to say.
    added: null as Added | null,
    error: '',
  }),
  actions: {
    /** Adds what a backup file holds to what is kept here, and shows it. */
    async restore(text: string, withSettings: boolean) {
      if (this.busy) return
      this.added = null
      this.error = ''
      const backup = parsed(text)
      if (!backup) {
        this.error = t('backup.invalid')
        return
      }
      this.busy = true
      try {
        const added = await api<Added>(withSettings ? '/backup?settings=true' : '/backup', { method: 'POST', json: backup })
        if (withSettings) await useSettingsStore().load()
        const feeds = useFeedsStore()
        await Promise.all([feeds.load(), usePagesStore().load(), useWordsStore().load()])
        this.added = added
        // A backup holds no articles: they come from the feeds themselves.
        await feeds.refresh()
      } catch (e) {
        this.error = refusal((e as Error).message)
      } finally {
        this.busy = false
      }
    },
  },
})
