<script setup lang="ts">
import { ref, watch } from 'vue'
import AiSettings from '../components/AiSettings.vue'
import BackupSettings from '../components/BackupSettings.vue'
import { inAppBrowser } from '../browser'
import { CREDITS } from '../credits'
import { t } from '../i18n'
import { LANGUAGES } from '../languages'
import { isNative, saveFile } from '../native'
import { shareAddress, shareLink, tagged } from '../share'
import { useFeedsStore } from '../stores/feeds'
import { useOtherAppsStore } from '../stores/otherApps'
import { useSettingsStore } from '../stores/settings'
import { useUpdateStore } from '../stores/update'
import { type PageLanguage, REFRESH_MINUTES, type RefreshMinutes, type Theme } from '../types'

const feeds = useFeedsStore()
const settings = useSettingsStore()
const update = useUpdateStore()
// The feed whose removal waits to be confirmed.
const removing = ref<number | null>(null)
const chosen = (event: Event) => (event.target as HTMLSelectElement).value

/** How an interval of refreshing is named, e.g. "Every 30 minutes". */
function every(minutes: RefreshMinutes): string {
  if (minutes === 0) return t('settings.refreshNever')
  if (minutes < 60) return t('settings.refreshMinutes', { count: minutes })
  return minutes === 60 ? t('settings.refreshHour') : t('settings.refreshHours', { count: minutes / 60 })
}

/** Subscribes to the feeds of the OPML file chosen. */
async function importOpml(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  // Cleared, so that choosing the same file again imports it again.
  input.value = ''
  if (file) await feeds.importOpml(await file.text())
}

// Where the pages have a browser inside the app, the links to originals may open there.
const browser = inAppBrowser()

// The Android app does not follow a link to a download.
const native = isNative()
// The desktop app installs an update, or opens its download page, itself.
const desktop = !!window.sosUpdates

async function exportOpml() {
  const answer = await fetch('/api/opml')
  if (answer.ok) saveFile('sos-my-feed.opml', await answer.text(), 'text/x-opml')
}

async function remove(id: number) {
  await feeds.remove(id)
  removing.value = null
}

// The link to recommend the app with; it leads to the site in the reader's language.
const copied = ref<'' | 'done' | 'failed'>('')
watch(
  () => settings.language,
  () => (copied.value = ''),
)

async function copyLink() {
  copied.value = ''
  try {
    await navigator.clipboard.writeText(shareLink(settings.language))
    copied.value = 'done'
  } catch {
    copied.value = 'failed'
  }
}

// The other apps of the series, asked for only while this page is open.
const others = useOtherAppsStore()
watch(
  () => settings.language,
  (language) => void others.load(language),
  { immediate: true },
)
</script>

<template>
  <main class="mx-auto max-w-3xl p-4 sm:p-8">
    <h1 class="my-6 text-2xl font-semibold">{{ t('settings.title') }}</h1>
    <section class="card card-border mb-4 bg-base-100" aria-labelledby="your-language">
      <div class="card-body gap-4">
        <div>
          <h2 id="your-language" class="card-title">{{ t('settings.yourLanguage') }}</h2>
          <p class="text-sm text-base-content/70">{{ t('settings.yourLanguageBody') }}</p>
        </div>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">{{ t('settings.language') }}</span>
          <select class="select w-full" :value="settings.language" @change="settings.setLanguage(chosen($event) as PageLanguage)">
            <option v-for="l in LANGUAGES" :key="l.code" :value="l.code">{{ l.label }}</option>
          </select>
          <span class="text-xs text-base-content/60">{{ t('settings.yourLanguageNote') }}</span>
        </label>
      </div>
    </section>

    <section class="card card-border mb-4 bg-base-100">
      <div class="card-body gap-4">
        <label class="grid gap-2 font-semibold">
          {{ t('settings.theme') }}
          <select class="select" :value="settings.theme" @change="settings.setTheme(chosen($event) as Theme)">
            <option value="">{{ t('settings.auto') }}</option>
            <option value="sos">{{ t('settings.light') }}</option>
            <option value="sos-night">{{ t('settings.dark') }}</option>
          </select>
        </label>
        <label class="grid gap-2 font-semibold">
          {{ t('settings.refresh') }}
          <select class="select" :value="settings.refreshMinutes" @change="settings.setRefreshMinutes(Number(chosen($event)) as RefreshMinutes)">
            <option v-for="minutes in REFRESH_MINUTES" :key="minutes" :value="minutes">{{ every(minutes) }}</option>
          </select>
        </label>
        <label v-if="browser" class="flex items-start justify-between gap-4">
          <span class="grid gap-1">
            <span class="font-semibold">{{ t('settings.linksInside') }}</span>
            <span class="text-sm text-base-content/70">{{ t('settings.linksInsideHint') }}</span>
          </span>
          <input
            type="checkbox"
            class="toggle toggle-primary mt-1 shrink-0"
            :checked="settings.linksInside"
            @change="settings.setLinksInside(($event.target as HTMLInputElement).checked)"
          />
        </label>
      </div>
    </section>

    <section class="card card-border mb-4 bg-base-100">
      <div class="card-body">
        <h2 class="card-title">{{ t('settings.subscriptions') }}</h2>
        <p class="text-sm text-base-content/70">{{ t('opml.intro') }}</p>
        <div class="flex flex-wrap gap-2">
          <label class="btn btn-sm" :class="{ 'btn-disabled': feeds.busy }">
            {{ t('opml.import') }}
            <input type="file" accept=".opml,.xml,text/x-opml,text/xml,application/xml" class="hidden" :disabled="feeds.busy" @change="importOpml" />
          </label>
          <button v-if="feeds.feeds.length && native" class="btn btn-sm" @click="exportOpml">{{ t('opml.export') }}</button>
          <a v-else-if="feeds.feeds.length" class="btn btn-sm" href="/api/opml" download="sos-my-feed.opml">{{ t('opml.export') }}</a>
        </div>
        <p role="status" aria-live="polite" class="text-sm">
          {{ feeds.busy ? t('feed.busy') : feeds.message ? t(feeds.message) : '' }} {{ feeds.failures.join(', ') }}
        </p>
        <p v-if="!feeds.feeds.length">{{ t('feed.empty') }}</p>
        <div v-for="feed in feeds.feeds" :key="feed.id" class="flex flex-wrap items-center gap-2 border-t border-base-300 py-3">
          <div class="min-w-0 grow basis-52">
            <b>{{ feed.title }}</b>
            <p class="break-all text-xs">{{ feed.url }}</p>
          </div>
          <button v-if="removing === feed.id" class="btn btn-sm" @click="removing = null">{{ t('settings.cancel') }}</button>
          <button class="btn btn-sm btn-ghost" :disabled="feeds.busy" @click="removing === feed.id ? remove(feed.id) : (removing = feed.id)">
            {{ removing === feed.id ? t('settings.confirm') : t('settings.remove') }}
          </button>
        </div>
      </div>
    </section>

    <AiSettings />

    <BackupSettings />

    <section class="card card-border mb-4 bg-base-100" aria-labelledby="share">
      <div class="card-body gap-4">
        <div>
          <h2 id="share" class="card-title">{{ t('settings.share') }}</h2>
          <p class="text-sm text-base-content/70">{{ t('settings.shareBody') }}</p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <span class="min-w-64 flex-1 font-mono text-sm break-all select-all">{{ shareAddress(settings.language) }}</span>
          <button type="button" class="btn" @click="copyLink">{{ t('settings.shareCopy') }}</button>
        </div>
        <div v-if="copied === 'done'" role="status" class="alert alert-success alert-soft">{{ t('settings.shareCopied') }}</div>
        <div v-if="copied === 'failed'" role="alert" class="alert alert-error alert-soft">{{ t('settings.shareFailed') }}</div>
      </div>
    </section>

    <section v-if="others.apps.length" class="card card-border mb-4 bg-base-100" aria-labelledby="other-apps">
      <div class="card-body gap-4">
        <div>
          <h2 id="other-apps" class="card-title">{{ t('settings.otherApps') }}</h2>
          <p class="text-sm text-base-content/70">{{ t('settings.otherAppsBody') }}</p>
        </div>
        <ul class="list">
          <li v-for="app in others.apps" :key="app.slug" class="list-row px-0">
            <img v-if="app.icon" class="size-12" :src="app.icon" alt="" />
            <div class="list-col-grow">
              <p class="font-medium">{{ app.name }}</p>
              <p class="text-sm">{{ app.tagline }}</p>
              <p class="mt-1 text-sm text-base-content/70">{{ app.summary }}</p>
              <p v-if="app.platforms.length" class="mt-1 text-xs text-base-content/60">{{ app.platforms.join(' · ') }}</p>
            </div>
            <a
              class="btn btn-sm self-center"
              :href="tagged(app.url, 'app_list')"
              target="_blank"
              rel="noreferrer"
              :aria-label="`${t('settings.otherAppsOpen')}: ${app.name}`"
            >
              {{ t('settings.otherAppsOpen') }}
            </a>
          </li>
        </ul>
      </div>
    </section>

    <section class="card card-border mb-4 bg-base-100" aria-labelledby="update">
      <!-- As in sos-my-language: what is found is said here, not in a dialog. The Android app also
           offers an update it finds as it opens, in UpdateDialog. -->
      <div class="card-body gap-4">
        <div>
          <h2 id="update" class="card-title">{{ t('settings.version') }}</h2>
          <p class="text-sm text-base-content/70">{{ t('settings.currentVersion', { version: update.current }) }}</p>
        </div>
        <button class="btn self-start" :disabled="update.status === 'checking' || update.status === 'downloading'" @click="update.check({ asked: true })">
          {{ update.status === 'checking' ? t('settings.checking') : t('settings.checkUpdates') }}
        </button>
        <div v-if="update.offer && update.status !== 'checking'" role="status" class="alert alert-info alert-soft flex-wrap">
          <span class="grow">{{ t('settings.newVersion', { version: update.offer.version }) }}</span>
          <template v-if="desktop">
            <button class="btn btn-info btn-sm" :disabled="update.status === 'downloading'" @click="update.install()">
              {{ update.status === 'downloading' ? t('settings.installing') : update.offer.installable ? t('settings.updateAndRestart') : t('settings.download') }}
            </button>
          </template>
          <template v-else-if="native">
            <button v-if="update.status === 'downloading'" class="btn btn-sm" @click="update.later()">{{ t('settings.cancel') }}</button>
            <button v-else class="btn btn-info btn-sm" @click="update.install()">{{ t('update.install') }}</button>
          </template>
          <a v-else class="btn btn-info btn-sm" :href="update.offer.notes" target="_blank" rel="noreferrer">{{ t('settings.download') }}</a>
        </div>
        <div v-else-if="update.status === 'latest'" role="status" class="alert alert-success alert-soft">{{ t('settings.upToDate') }}</div>
        <div v-if="update.status === 'uncheckable'" role="alert" class="alert alert-error alert-soft">{{ t('settings.checkFailed', { error: update.error }) }}</div>
        <!-- The Android app downloads the update itself, then Android installs it. -->
        <div v-if="native && update.status === 'downloading'">
          <p class="text-sm">{{ t('update.downloading') }} {{ update.progress }}%</p>
          <progress class="progress progress-primary w-full" :value="update.progress" max="100" :aria-label="t('update.downloading')"></progress>
        </div>
        <div v-if="update.status === 'installing'" role="status" class="alert alert-info alert-soft">{{ t('update.installing') }}</div>
        <div v-if="update.status === 'failed'" role="alert" class="alert alert-error alert-soft">{{ t('update.failed') }}</div>
      </div>
    </section>

    <section class="card card-border bg-base-100">
      <div class="card-body gap-4">
        <div>
          <h2 class="card-title">{{ t('settings.openSource') }}</h2>
          <p class="text-sm text-base-content/70">{{ t('settings.openSourceBody') }}</p>
        </div>
        <ul class="list">
          <li v-for="c in CREDITS" :key="c.name" class="list-row items-center px-0">
            <div class="list-col-grow">
              <p class="font-medium">{{ c.name }}</p>
              <p class="text-xs text-base-content/60">{{ c.copyright }}</p>
            </div>
            <span class="badge badge-soft badge-sm">{{ c.license }}</span>
          </li>
        </ul>
        <a class="link text-sm" href="/THIRD_PARTY_NOTICES.txt" target="_blank" rel="noreferrer">
          {{ t('settings.licenses') }}
        </a>
      </div>
    </section>
  </main>
</template>
