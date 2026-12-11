<script setup lang="ts">
// The browser: web pages shown inside the app under a bar of its own, so that an article found
// there is read in the reader with a tap. The app draws the pages over the stage below the bar;
// in a browser, which has no such pages, an address opens in a new tab instead.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ArticleReader from '../components/ArticleReader.vue'
import ReaderIcon from '../components/ReaderIcon.vue'
import { type Browsed, browsable, inAppBrowser } from '../browser'
import { t } from '../i18n'
import { siteName } from '../reader'
import { usePagesStore } from '../stores/pages'

const browser = inAppBrowser()
const pages = usePagesStore()
const route = useRoute()
const router = useRouter()
const stage = ref<HTMLElement>()
const typed = ref('')
const invalid = ref(false)
const state = ref<Browsed>({ url: '', title: '', back: false, forward: false, loading: false })
// The article of the page shown, open in the reader.
const reading = ref<{ title: string; url: string; summary: string }>()
const kept = computed(() => (state.value.url ? pages.find(state.value.url) : undefined))
// Where a page opens when there is no browser inside the app.
const elsewhere = ref('')

function open(address: string) {
  const url = browsable(address)
  invalid.value = !url
  if (!url) return
  typed.value = url
  if (browser) browser.open(url)
  else elsewhere.value = url
}

function read() {
  // Under the title the article gives itself, rather than the one in the browser's tab.
  if (state.value.url) reading.value = { title: '', url: state.value.url, summary: '' }
}

/** Closes the reader. Opened from a link to an article, the browser was only a step on the way:
 * closing the reader goes back to where the link was, unless it closed to show the page here. */
function closed(toPage: boolean) {
  reading.value = undefined
  if (!toPage && route.query.back && window.history.state?.back) router.back()
}

async function keep() {
  if (kept.value) await pages.remove(kept.value.id)
  else if (state.value.url) await pages.save(state.value.url)
}

// The pages are drawn over the stage, above everything the app shows there, so they are hidden
// while something of the app is over the stage: a dialog such as the reader, or the menu.
function covered(): boolean {
  return !!reading.value || !!document.querySelector('dialog[open], [aria-expanded="true"]')
}

// Where the pages were last placed, so that the app is told only of a change.
let placed = ''

function place() {
  if (!browser) return
  const box = stage.value?.getBoundingClientRect()
  const shown = box && state.value.url && !covered() && box.width && box.height
  const next = shown ? { x: box.left, y: box.top, width: box.width, height: box.height } : null
  if (JSON.stringify(next) === placed) return
  placed = JSON.stringify(next)
  browser.place(next)
}

let stopListening = () => {}
let resized: ResizeObserver | undefined
let changed: MutationObserver | undefined

onMounted(() => {
  void pages.load()
  if (!browser) return
  stopListening = browser.listen((now) => {
    const opened = !state.value.url && now.url
    state.value = now
    // What is typed is kept while the address being typed is not opened yet.
    if (document.activeElement?.id !== 'browser-address') typed.value = now.url
    if (opened) place()
  })
  resized = new ResizeObserver(place)
  if (stage.value) resized.observe(stage.value)
  // A dialog opened, the menu unfolded, or a message above moving the stage.
  changed = new MutationObserver(place)
  changed.observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['open', 'aria-expanded', 'class'] })
  window.addEventListener('resize', place)
  place()
})

onBeforeUnmount(() => {
  stopListening()
  resized?.disconnect()
  changed?.disconnect()
  window.removeEventListener('resize', place)
  browser?.place(null)
  placed = ''
})

watch(reading, place, { flush: 'post' })

// An address given to the browser (`?url=`), as from the library or a link to an original.
watch(
  () => route.query.url,
  (given) => {
    if (typeof given === 'string') open(given)
  },
  { immediate: true },
)
</script>

<template>
  <main class="browser flex min-h-0 grow flex-col">
    <form class="flex items-center gap-1 border-b border-base-300 bg-base-100 p-2" @submit.prevent="open(typed)">
      <template v-if="browser">
        <button type="button" class="btn btn-ghost btn-circle btn-sm" :aria-label="t('browser.back')" :title="t('browser.back')" :disabled="!state.back" @click="browser.go('back')">
          <ReaderIcon name="previous" />
        </button>
        <button type="button" class="btn btn-ghost btn-circle btn-sm max-sm:hidden" :aria-label="t('browser.forward')" :title="t('browser.forward')" :disabled="!state.forward" @click="browser.go('forward')">
          <ReaderIcon name="next" />
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-circle btn-sm max-sm:hidden"
          :aria-label="t(state.loading ? 'browser.stop' : 'browser.reload')"
          :title="t(state.loading ? 'browser.stop' : 'browser.reload')"
          :disabled="!state.url"
          @click="browser.go(state.loading ? 'stop' : 'reload')"
        >
          <ReaderIcon :name="state.loading ? 'x' : 'reload'" />
        </button>
      </template>
      <input
        id="browser-address"
        v-model="typed"
        type="text"
        inputmode="url"
        autocomplete="off"
        autocapitalize="off"
        spellcheck="false"
        :aria-label="t('browser.address')"
        :aria-invalid="invalid"
        placeholder="example.org"
        class="input input-sm min-w-0 grow"
        :class="{ 'input-error': invalid }"
        @focus="($event.target as HTMLInputElement).select()"
      />
      <button type="button" class="btn btn-primary btn-sm" :disabled="!state.url" :title="t('browser.read')" @click="read">
        <ReaderIcon name="book" />
        <span class="max-sm:hidden">{{ t('browser.read') }}</span>
      </button>
      <button
        type="button"
        class="btn btn-ghost btn-circle btn-sm"
        :class="{ 'text-primary': kept }"
        :aria-label="t('reader.keep')"
        :aria-pressed="!!kept"
        :title="t('reader.keep')"
        :disabled="!state.url || pages.busy"
        @click="keep"
      >
        <ReaderIcon name="bookmark" :class="{ 'fill-current': kept }" />
      </button>
      <a
        v-if="state.url"
        class="btn btn-ghost btn-circle btn-sm"
        :href="state.url"
        target="_blank"
        rel="noreferrer"
        :aria-label="t('browser.outside')"
        :title="t('browser.outside')"
      >
        <ReaderIcon name="external" />
      </a>
    </form>
    <p v-if="invalid" role="alert" class="bg-base-100 px-3 pb-2 text-sm text-error">{{ t('browser.invalid') }}</p>
    <div ref="stage" class="relative grow">
      <!-- Under the pages: seen before a page is opened, while one is covered, and without a browser. -->
      <div class="absolute inset-0 grid place-items-center p-8 text-center text-base-content/70">
        <p v-if="!browser" class="max-w-md">
          {{ t('browser.none') }}
          <a v-if="elsewhere" class="link link-primary mt-3 block break-all" :href="elsewhere" target="_blank" rel="noreferrer">{{ elsewhere }}</a>
        </p>
        <p v-else-if="!state.url" class="max-w-md">{{ t('browser.empty') }}</p>
        <span v-else class="loading loading-dots loading-md" aria-hidden="true"></span>
      </div>
    </div>
    <ArticleReader v-if="reading" :key="reading.url" :article="reading" :source="siteName(reading.url)" @close="closed" />
  </main>
</template>
