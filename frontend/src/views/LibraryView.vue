<script setup lang="ts">
// The library: pages from no feed, saved to be read later like the articles of a feed.
import { onMounted, ref, watch } from 'vue'
import { inAppBrowser } from '../browser'
import { useRoute, useRouter } from 'vue-router'
import ArticleReader from '../components/ArticleReader.vue'
import OriginalLink from '../components/OriginalLink.vue'
import ReaderIcon from '../components/ReaderIcon.vue'
import { t } from '../i18n'
import { siteName } from '../reader'
import { usePagesStore } from '../stores/pages'
import { useSettingsStore } from '../stores/settings'
import type { SavedPage } from '../types'

const pages = usePagesStore()
const settings = useSettingsStore()
const address = ref('')
// The page open in the reader.
const selected = ref<SavedPage>()

// The app's own browser, where a page can be looked at before it is kept.
const browser = inAppBrowser()

function browse() {
  if (address.value.trim()) void router.push({ path: '/browse', query: { url: address.value.trim() } })
}

async function save() {
  if (await pages.save(address.value)) address.value = ''
}

/** Opens a page in the reader; it counts as read from then on. */
function open(page: SavedPage) {
  selected.value = page
  void pages.mark(page, true)
}

const route = useRoute()
const router = useRouter()
const loading = pages.load()

// An address shared with the app (`?save=`), from another app or a link dropped on it: the page
// is kept, or found if it is kept already, and opened.
watch(
  () => route.query.save,
  async (shared) => {
    if (typeof shared !== 'string') return
    void router.replace({ query: {} })
    await loading
    const page = await pages.keep(shared)
    if (page) open(page)
  },
  { immediate: true },
)

const savedOn = (at: string) => new Intl.DateTimeFormat(settings.language, { dateStyle: 'medium' }).format(new Date(at))

onMounted(() => {
  // What was said of a page saved before is not said again.
  pages.message = null
})
</script>

<template>
  <main class="mx-auto max-w-3xl p-4 sm:p-8">
    <h1 class="mt-6 text-2xl font-semibold">{{ t('nav.library') }}</h1>
    <p class="mb-6 text-sm text-base-content/70">{{ t('library.intro') }}</p>

    <form class="card card-border bg-base-100" @submit.prevent="save">
      <div class="card-body gap-3">
        <label for="page-address" class="card-title">{{ t('library.address') }}</label>
        <div class="flex flex-wrap gap-2">
          <input id="page-address" v-model="address" type="url" required placeholder="https://example.org/article" class="input grow basis-56" />
          <button v-if="browser" type="button" class="btn btn-soft btn-primary" @click="browse">{{ t('library.open') }}</button>
          <button class="btn btn-primary" :disabled="pages.busy">{{ t('library.save') }}</button>
        </div>
      </div>
    </form>
    <p role="status" aria-live="polite" class="my-3 text-sm">
      {{ pages.busy ? t('feed.busy') : pages.message ? t(pages.message) : '' }}
    </p>
    <div v-if="pages.error" role="alert" class="alert alert-error alert-soft mb-4">{{ pages.error }}</div>

    <p v-if="!pages.pages.length" class="card card-border bg-base-100 p-8 text-center text-base-content/70">{{ t('library.empty') }}</p>
    <div v-else class="grid grid-cols-1 gap-3">
      <div v-for="page in pages.pages" :key="page.id" class="card card-border flex-row items-center bg-base-100 transition hover:border-primary">
        <button aria-haspopup="dialog" class="card-body min-w-0 grow flex-row items-center gap-4 text-left" @click="open(page)">
          <div class="min-w-0 grow" :class="{ 'opacity-60': page.read }">
            <p class="text-xs text-base-content/65">{{ siteName(page.url) }} · {{ savedOn(page.saved_at) }}</p>
            <h2 class="card-title my-1 break-words text-lg" :class="{ 'font-normal': page.read }">{{ page.title || siteName(page.url) }}</h2>
          </div>
          <span class="text-2xl text-primary" aria-hidden="true">›</span>
        </button>
        <!-- A dot while the page is unread; a ring once it is read. Either marks it the other way. -->
        <button
          class="btn btn-ghost btn-circle btn-sm shrink-0"
          :aria-label="`${t(page.read ? 'feed.markUnread' : 'feed.markRead')}: ${page.title || siteName(page.url)}`"
          :title="t(page.read ? 'feed.markUnread' : 'feed.markRead')"
          @click="pages.mark(page, !page.read)"
        >
          <span class="size-2.5 rounded-full border-2 border-primary" :class="{ 'bg-primary': !page.read }"></span>
        </button>
        <OriginalLink
          class="btn btn-ghost btn-circle btn-sm shrink-0 text-base-content/60"
          :href="page.url"
          :aria-label="`${t('reader.original')}: ${page.title || siteName(page.url)}`"
          :title="t('reader.original')"
        >
          <ReaderIcon name="external" />
        </OriginalLink>
        <button
          class="btn btn-ghost btn-circle btn-sm mr-3 shrink-0 hover:text-error"
          :aria-label="t('library.remove', { title: page.title || siteName(page.url) })"
          :title="t('library.remove', { title: page.title || siteName(page.url) })"
          @click="pages.remove(page.id)"
        >
          ✕
        </button>
      </div>
    </div>

    <!-- Opened anew for another page, such as one shared while a page is open. -->
    <ArticleReader
      v-if="selected"
      :key="selected.id"
      :article="{ title: selected.title, url: selected.url, summary: '' }"
      :source="siteName(selected.url)"
      :text="() => pages.text(selected!.id)"
      :start-at="selected.position"
      @progress="(through) => pages.place(selected!, through)"
      @close="selected = undefined"
    />
  </main>
</template>
