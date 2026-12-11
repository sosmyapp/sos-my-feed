<script setup lang="ts">
// Reads one article like a book, after the Re:Leaf reader: pages instead of scrolling, turned
// by a tap on either side or the arrow keys, on paper of a chosen colour, one or two at a time.
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { api } from '../api'
import { inAppBrowser } from '../browser'
import { isNative, saveFile, takeVolumeKeys } from '../native'
import { t } from '../i18n'
import { articleMarkdown, markdownFileName } from '../markdown'
import { imageAddress, isTap, PAGE_GAP, pageAt, pageCount, type Press, READER_THEMES, readThrough, siteName, SPREAD_MIN_WIDTH, tapZone } from '../reader'
import { useSettingsStore } from '../stores/settings'
import type { Block, Explanation, ReaderSettings, ReaderTheme } from '../types'
import { useLLMStore } from '../stores/llm'
import { usePagesStore } from '../stores/pages'
import { useWordsStore } from '../stores/words'
import { wordPlace } from '../wordPlace'
import { chosenWord, dictionaryLinks, sentenceAround } from '../words'
import MorseSignal from './MorseSignal.vue'
import OriginalLink from './OriginalLink.vue'
import ReaderIcon from './ReaderIcon.vue'
import ReaderTutorial from './ReaderTutorial.vue'

const props = defineProps<{
  /** An article of a feed, or a page from no feed, whose title is empty until it is read. */
  article: { title: string; url: string; summary: string }
  source: string
  /** Where the text comes from when it is not read from the page now, as for a page of the library. */
  text?: () => Promise<{ title: string; blocks: Block[] }>
  /** How far the text was read before, from 0 to 1, to open it there; it opens at its start without. */
  startAt?: number
}>()
// `close` says whether the reader closed to show the article's page in the browser inside the app;
// `progress` says how far the text is read, from 0 to 1, each time a page is turned.
const emit = defineEmits<{ close: [toPage: boolean]; progress: [through: number] }>()

const settings = useSettingsStore()
const words = useWordsStore()
const llm = useLLMStore()
const pages = usePagesStore()
const dialog = ref<HTMLDialogElement>()
// What is seen of the pages, and all of them laid out side by side behind it.
const view = ref<HTMLElement>()
const sheet = ref<HTMLElement>()
const blocks = ref<Block[]>([])
// The title the page gives itself, for a page whose title is not known beforehand.
const pageTitle = ref('')
const title = computed(() => props.article.title || pageTitle.value || siteName(props.article.url))
const status = ref<'loading' | 'ready' | 'failed'>('loading')
const page = ref(1)
const total = ref(1)
const width = ref(0)
const menuShown = ref(true)
const settingsShown = ref(false)
// The videos whose player was asked for; a player loads nothing until then.
const playing = ref<number[]>([])
// The pictures that could not be loaded, left out of the pages.
const broken = ref<number[]>([])
const controller = new AbortController()
let observer: ResizeObserver | undefined
let hideMenu: ReturnType<typeof setTimeout> | undefined
let pressed: Press | undefined

// The word selected on the page, offered to be looked up next to where it stands.
const chosen = ref<{ word: string; sentence: string; left: number; right: number; top: number; bottom: number } | null>(null)
const savingWord = ref(false)
// What the AI model says the chosen word means, when a model is set up.
const explained = ref<Explanation | null>(null)
const explaining = ref(false)
const explainError = ref('')
// Bumped for every word chosen, so that an answer for an earlier one is not shown.
let explainRequest = 0

const THEMES = Object.keys(READER_THEMES) as ReaderTheme[]
// How long what keeping the article in the library came to is shown.
const KEEP_NOTE_MS = 3000
// The menu is in sight for this long when an article opens, so that it is known to be there.
const MENU_GLIMPSE_MS = 3000

const colours = computed(() => READER_THEMES[settings.reader.theme])
// Two pages side by side need room; a narrow window shows one whatever was chosen.
const spread = computed(() => settings.reader.pages === 2 && width.value >= SPREAD_MIN_WIDTH)
const links = computed(() =>
  chosen.value ? dictionaryLinks(chosen.value.word, settings.language, t('word.searchQuery', { word: chosen.value.word })) : null,
)
// The chosen word as it is in the list of words, if it is there.
const savedWord = computed(() => chosen.value && words.find(chosen.value.word, chosen.value.sentence, props.article.url))
const place = computed(() =>
  chosen.value ? wordPlace(chosen.value, { width: window.innerWidth, height: window.innerHeight }) : null,
)

function turn(to: number) {
  page.value = Math.min(total.value, Math.max(1, to))
}

// Where the text was left before, until it is turned to.
let startAt = props.startAt

function paginate() {
  // Measured to the fraction of a pixel, as the columns are laid out: a phone's screen is seldom
  // a whole number of pixels wide, and a width rounded off would put each page a little further
  // off its place than the one before.
  const shown = view.value?.getBoundingClientRect().width
  if (!shown || !sheet.value) return
  // The word is elsewhere once the text is laid out anew.
  if (width.value && width.value !== shown) chosen.value = null
  width.value = shown
  total.value = pageCount(sheet.value.scrollWidth, width.value)
  if (startAt !== undefined && status.value === 'ready') {
    // Once, when the text is first laid out: where it was left before.
    turn(pageAt(startAt, total.value))
    startAt = undefined
  } else {
    turn(page.value)
  }
}

/** Offers to look up the word selected on the page, if a word is selected there. */
function pickWord(): boolean {
  const selection = window.getSelection()
  if (!selection || selection.isCollapsed || !selection.rangeCount) return false
  const range = selection.getRangeAt(0)
  if (!sheet.value?.contains(range.commonAncestorContainer)) return false
  const word = chosenWord(selection.toString())
  if (!word) return false
  const box = range.getBoundingClientRect()
  chosen.value = { word, sentence: sentenceOf(range, word), left: box.left, right: box.right, top: box.top, bottom: box.bottom }
  return true
}

// The sentence of the paragraph (or heading, quote, caption) that a selection starts in.
function sentenceOf(range: Range, word: string): string {
  const start = range.startContainer
  const block = (start instanceof Element ? start : start.parentElement)?.closest('p, h1, h2, blockquote, figcaption')
  if (!block) return word
  const before = document.createRange()
  before.setStart(block, 0)
  before.setEnd(range.startContainer, range.startOffset)
  const from = before.toString().length
  const sentence = sentenceAround(block.textContent ?? '', from, from + range.toString().length)
  return sentence.toLowerCase().includes(word.toLowerCase()) ? sentence : word
}

async function explain() {
  const at = chosen.value
  const mine = ++explainRequest
  explained.value = null
  explainError.value = ''
  if (!at || !llm.ready) return
  explaining.value = true
  try {
    const answer = await words.explain(at.word, at.sentence)
    if (mine === explainRequest) explained.value = answer
  } catch (e) {
    if (mine === explainRequest) explainError.value = (e as Error).message
  } finally {
    if (mine === explainRequest) explaining.value = false
  }
}

/** Saves the chosen word to the list of words, or takes it off when it is there. */
async function toggleSaved() {
  const at = chosen.value
  if (!at || savingWord.value) return
  savingWord.value = true
  if (savedWord.value) await words.remove(savedWord.value.id)
  else await words.save({ word: at.word, sentence: at.sentence, article_url: props.article.url, article_title: title.value, source: props.source })
  savingWord.value = false
}

function closeWord() {
  chosen.value = null
  window.getSelection()?.removeAllRanges()
}

// A word selected by holding it, as on a touch screen, is offered once it is let go.
function selectionChanged() {
  if (!pressed) pickWord()
}

function toggleMenu() {
  clearTimeout(hideMenu)
  menuShown.value = !menuShown.value
  if (!menuShown.value) settingsShown.value = false
}

function toggleSettings() {
  clearTimeout(hideMenu)
  settingsShown.value = !settingsShown.value
}

function keydown(event: KeyboardEvent) {
  // A slider, a button, and a link take the keys that are theirs.
  if ((event.target as HTMLElement).closest('input, button, a')) return
  const forward = ['ArrowRight', 'PageDown', ' '].includes(event.key)
  if (!forward && !['ArrowLeft', 'PageUp'].includes(event.key)) return
  event.preventDefault()
  turn(page.value + (forward ? 1 : -1))
}

// Escape closes the settings or the word looked up first, and the reader only after.
function cancel(event: Event) {
  if (!settingsShown.value && !chosen.value) return
  event.preventDefault()
  if (chosen.value) closeWord()
  else settingsShown.value = false
}

const onControls = (event: Event) => !!(event.target as HTMLElement).closest('[data-reader-ui]')

function pointerdown(event: PointerEvent) {
  pressed = event.button === 0 && !onControls(event) ? { x: event.clientX, y: event.clientY, time: event.timeStamp } : undefined
}

function pointerup(event: PointerEvent) {
  const down = pressed
  pressed = undefined
  if (!down || onControls(event)) return
  // A word selected (dragged over, or clicked twice) is offered to be looked up, and the page stays.
  if (pickWord()) return
  if (!isTap(down, { x: event.clientX, y: event.clientY, time: event.timeStamp })) return
  // A tap beside the open settings or word puts them away, as a tap beside any menu does.
  if (chosen.value) return closeWord()
  if (settingsShown.value) return void (settingsShown.value = false)
  const zone = tapZone(event.clientX, window.innerWidth)
  if (zone === 'menu') toggleMenu()
  else turn(page.value + (zone === 'next' ? 1 : -1))
}

// A word held on a touch screen is selected by the browser, which then takes the touch over.
function pointercancel() {
  const held = pressed
  pressed = undefined
  if (held) pickWord()
}

const sliderValue = (event: Event) => Number((event.target as HTMLInputElement).value)
// While a slider is dragged the page follows; the choice is saved when it is let go.
const preview = (changed: Partial<ReaderSettings>) => settings.previewReader(changed)
const choose = (changed: Partial<ReaderSettings>) => settings.setReader(changed)

// The page as the library keeps it, if it does, and what keeping it or taking it out came to.
const keptPage = computed(() => pages.find(props.article.url))
const keepNote = ref('')
let hideKeepNote: ReturnType<typeof setTimeout> | undefined

/** Keeps the article in the library, under the title its feed gives it, or takes it out. */
async function toggleKept() {
  const page = keptPage.value
  let note: string
  if (page) {
    await pages.remove(page.id)
    note = pages.error || t('library.removed')
  } else {
    await pages.save(props.article.url, props.article.title || undefined)
    note = pages.message ? t(pages.message) : ''
  }
  keepNote.value = note
  clearTimeout(hideKeepNote)
  hideKeepNote = setTimeout(() => (keepNote.value = ''), KEEP_NOTE_MS)
}

// The article's page opened in the browser inside the app is seen once the reader is closed; it
// may be the page the reader was opened from, which the browser shows already.
let toPage = false
function leave() {
  if (!inAppBrowser() || !settings.linksInside) return
  toPage = true
  dialog.value?.close()
}

function download() {
  const date = new Date().toISOString().split('T')[0]
  saveFile(markdownFileName(title.value, date), articleMarkdown({ ...props.article, title: title.value }, blocks.value, date, t('reader.video')), 'text/markdown')
}

function tutorialDone(seen: boolean) {
  if (seen) void choose({ tutorialSeen: true })
  else tutorialDismissed.value = true
}
// Closed without "don't show again": gone for this article, back for the next.
const tutorialDismissed = ref(false)

// The volume keys turn pages while an article is open, except that the sound of a video needs them.
const volumeKeysTurn = computed(() => settings.reader.volumeKeys && !playing.value.length)
watch(volumeKeysTurn, takeVolumeKeys)

// The word looked up stays with its page.
watch(page, () => (chosen.value = null))
watch(page, (shown) => {
  if (status.value === 'ready') emit('progress', readThrough(shown, total.value))
})
// Another word chosen is explained in its turn.
watch(() => chosen.value && `${chosen.value.word}\n${chosen.value.sentence}`, explain)

watch(
  [blocks, broken, status, spread, () => [settings.reader.size, settings.reader.lineHeight, settings.reader.marginV, settings.reader.marginH]],
  paginate,
  { flush: 'post', deep: true },
)

onMounted(async () => {
  dialog.value?.showModal()
  takeVolumeKeys(volumeKeysTurn.value)
  observer = new ResizeObserver(paginate)
  if (view.value) observer.observe(view.value)
  hideMenu = setTimeout(() => (menuShown.value = false), MENU_GLIMPSE_MS)
  document.addEventListener('selectionchange', selectionChanged)
  void words.load()
  void llm.load()
  void pages.load()
  try {
    const text = props.text
      ? await props.text()
      : await api<{ title: string; blocks: Block[] }>('/article', {
          method: 'POST',
          json: { url: props.article.url },
          signal: controller.signal,
        })
    if (controller.signal.aborted) return
    pageTitle.value = text.title
    blocks.value = text.blocks
    status.value = 'ready'
  } catch {
    if (controller.signal.aborted) return
    blocks.value = props.article.summary ? [{ kind: 'paragraph', text: props.article.summary }] : []
    status.value = 'failed'
  }
})

onUnmounted(() => {
  takeVolumeKeys(false)
  controller.abort()
  observer?.disconnect()
  clearTimeout(hideMenu)
  clearTimeout(hideKeepNote)
  document.removeEventListener('selectionchange', selectionChanged)
})
</script>

<template>
  <dialog
    ref="dialog"
    aria-labelledby="reader-title"
    class="reader"
    :style="{
      '--paper': colours.paper,
      '--ink': colours.ink,
      '--rule': colours.rule,
      '--heading': colours.heading ?? colours.ink,
      // The height of a page, which a picture or video is fitted into.
      '--page-height': `calc(100dvh - ${2 * settings.reader.marginV}px)`,
      padding: `${settings.reader.marginV}px ${settings.reader.marginH}px`,
    }"
    @keydown="keydown"
    @cancel="cancel"
    @close="emit('close', toPage)"
    @pointerdown="pointerdown"
    @pointerup="pointerup"
    @pointercancel="pointercancel"
  >
    <div ref="view" class="view">
      <!-- Focused when the reader opens, so that the keys turn pages and the menu can hide. -->
      <article
        ref="sheet"
        autofocus
        tabindex="-1"
        class="sheet"
        :class="{ spread }"
        :style="{
          fontSize: `${settings.reader.size}px`,
          lineHeight: settings.reader.lineHeight,
          columnGap: `${PAGE_GAP}px`,
          transform: `translateX(${-(page - 1) * (width + PAGE_GAP)}px)`,
        }"
      >
        <p class="source">{{ source }}</p>
        <h1 id="reader-title">{{ title }}</h1>
        <p v-if="status !== 'ready'" role="status" class="note">
          {{ status === 'loading' ? t('feed.busy') : blocks.length ? t('reader.summaryOnly') : t('reader.noBody') }}
          <OriginalLink v-if="status === 'failed'" data-reader-ui :href="article.url" @click="leave">{{ t('reader.original') }}</OriginalLink>
        </p>
        <template v-for="(block, index) in blocks" :key="index">
          <h2 v-if="block.kind === 'heading'">{{ block.text }}</h2>
          <blockquote v-else-if="block.kind === 'quote'">{{ block.text }}</blockquote>
          <figure v-else-if="block.kind === 'image'" v-show="!broken.includes(index)" class="media">
            <img :src="imageAddress(block.src)" :alt="block.alt" @error="broken.push(index)" />
            <figcaption v-if="block.text">{{ block.text }}</figcaption>
          </figure>
          <!-- A video is played only when asked for; one the site plays itself is watched there. -->
          <figure v-else-if="block.kind === 'video'" class="media" data-reader-ui>
            <div class="frame">
              <iframe
                v-if="playing.includes(index)"
                :src="`${block.src}?autoplay=1`"
                :title="block.text || t('reader.video')"
                allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
                allowfullscreen
                referrerpolicy="strict-origin-when-cross-origin"
              ></iframe>
              <button v-else-if="block.src" type="button" class="play" @click="playing.push(index)">
                <ReaderIcon name="play" /> {{ t('reader.playVideo') }}
              </button>
              <OriginalLink v-else class="play" :href="article.url" @click="leave">
                <ReaderIcon name="external" /> {{ t('reader.watchOnSite') }}
              </OriginalLink>
            </div>
            <figcaption v-if="block.text">{{ block.text }}</figcaption>
          </figure>
          <p v-else>{{ block.text }}</p>
        </template>
      </article>
    </div>

    <!-- The word selected, with where it can be looked up. -->
    <section
      v-if="chosen && links"
      data-reader-ui
      class="word card card-border bg-base-100 text-base-content shadow-lg"
      :class="place?.kind"
      :aria-label="t('word.title')"
      :style="place?.style"
    >
      <div class="card-body min-h-0 gap-3 overflow-y-auto p-4">
        <div class="flex items-start justify-between gap-2">
          <p class="text-lg font-semibold leading-snug">{{ explained?.headword || chosen.word }}</p>
          <button class="btn btn-ghost btn-circle btn-xs" :aria-label="t('word.close')" @click="closeWord">
            <ReaderIcon name="x" />
          </button>
        </div>
        <p v-if="explaining" class="flex items-center gap-2 text-base-content/60">
          <MorseSignal animated /> {{ t('word.explaining') }}
        </p>
        <div v-else-if="explainError" role="alert" class="explained alert alert-error alert-soft p-2 text-xs">
          {{ explainError }}
          <button class="btn btn-xs" @click="explain">{{ t('word.tryAgain') }}</button>
        </div>
        <div v-else-if="explained" class="explained grid gap-1">
          <p v-if="explained.pronunciation || explained.part_of_speech" class="text-base-content/60">
            <span v-if="explained.pronunciation">/{{ explained.pronunciation }}/</span>
            <span v-if="explained.pronunciation && explained.part_of_speech"> · </span>
            <span v-if="explained.part_of_speech">{{ explained.part_of_speech }}</span>
          </p>
          <p class="font-medium">{{ explained.meaning }}</p>
          <p v-if="explained.translation" class="text-base-content/70">{{ explained.translation }}</p>
        </div>
        <p v-else-if="!llm.ready" class="text-xs text-base-content/60">{{ t('word.setUp') }}</p>
        <div class="flex flex-wrap gap-2">
          <a class="btn btn-sm btn-soft btn-primary" :href="links.wiktionary" target="_blank" rel="noreferrer">
            <ReaderIcon name="external" /> {{ t('word.wiktionary') }}
          </a>
          <a class="btn btn-sm btn-soft" :href="links.google" target="_blank" rel="noreferrer">
            <ReaderIcon name="external" /> {{ t('word.google') }}
          </a>
        </div>
        <!-- Pressed again, a saved word is taken off the list. -->
        <button
          class="btn btn-sm"
          :class="savedWord ? 'btn-soft btn-success' : 'btn-primary'"
          :aria-pressed="!!savedWord"
          :title="savedWord ? t('word.unsave') : undefined"
          :disabled="savingWord"
          @click="toggleSaved"
        >
          {{ savedWord ? `✓ ${t('word.saved')}` : t('word.save') }}
        </button>
        <p v-if="words.error" role="alert" class="text-error">{{ words.error }}</p>
      </div>
    </section>

    <!-- The view settings, above the menu. -->
    <section v-if="settingsShown" data-reader-ui class="settings bg-base-100 text-base-content" :aria-label="t('reader.settings')">
      <header class="mb-4 flex items-center justify-between border-b border-base-300 pb-3">
        <h2 class="font-semibold">{{ t('reader.settings') }}</h2>
        <button class="btn btn-ghost btn-circle btn-xs" :aria-label="t('reader.closeSettings')" @click="settingsShown = false">
          <ReaderIcon name="x" />
        </button>
      </header>
      <div class="mb-5 flex justify-center gap-2.5" role="group" :aria-label="t('reader.paper')">
        <button
          v-for="theme in THEMES"
          :key="theme"
          class="swatch"
          :class="{ active: settings.reader.theme === theme }"
          :style="{ background: READER_THEMES[theme].paper }"
          :aria-label="t(`reader.theme.${theme}`)"
          :aria-pressed="settings.reader.theme === theme"
          :title="t(`reader.theme.${theme}`)"
          @click="choose({ theme })"
        ></button>
      </div>
      <label class="row">
        <span class="label-text"><ReaderIcon name="text" /> {{ t('reader.textSize') }}</span>
        <input
          type="range" class="range range-xs w-36" min="14" max="32" :value="settings.reader.size"
          @input="preview({ size: sliderValue($event) })" @change="choose({ size: sliderValue($event) })"
        />
      </label>
      <label class="row">
        <span class="label-text"><ReaderIcon name="spacing" /> {{ t('reader.lineSpacing') }}</span>
        <input
          type="range" class="range range-xs w-36" min="12" max="24" :value="Math.round(settings.reader.lineHeight * 10)"
          @input="preview({ lineHeight: sliderValue($event) / 10 })" @change="choose({ lineHeight: sliderValue($event) / 10 })"
        />
      </label>
      <label class="row">
        <span class="label-text"><ReaderIcon name="margin-v" /> {{ t('reader.marginV') }}</span>
        <input
          type="range" class="range range-xs w-36" min="40" max="120" :value="settings.reader.marginV"
          @input="preview({ marginV: sliderValue($event) })" @change="choose({ marginV: sliderValue($event) })"
        />
      </label>
      <label class="row">
        <span class="label-text"><ReaderIcon name="margin-h" /> {{ t('reader.marginH') }}</span>
        <input
          type="range" class="range range-xs w-36" min="20" max="80" :value="settings.reader.marginH"
          @input="preview({ marginH: sliderValue($event) })" @change="choose({ marginH: sliderValue($event) })"
        />
      </label>
      <div class="row">
        <span class="label-text"><ReaderIcon name="view" /> {{ t('reader.pageView') }}</span>
        <div class="join" role="group" :aria-label="t('reader.pageView')">
          <button
            v-for="count in [1, 2]"
            :key="count"
            class="btn btn-sm btn-square join-item"
            :class="settings.reader.pages === count ? 'btn-neutral' : ''"
            :aria-label="count === 1 ? t('reader.onePage') : t('reader.twoPages')"
            :aria-pressed="settings.reader.pages === count"
            :title="count === 1 ? t('reader.onePage') : t('reader.twoPages')"
            @click="choose({ pages: count })"
          >
            <ReaderIcon :name="count === 1 ? 'page-1' : 'page-2'" />
          </button>
        </div>
      </div>
      <label v-if="isNative()" class="row">
        <span class="label-text"><ReaderIcon name="volume" /> {{ t('reader.volumeKeys') }}</span>
        <input
          type="checkbox" class="toggle toggle-sm" :checked="settings.reader.volumeKeys"
          @change="choose({ volumeKeys: ($event.target as HTMLInputElement).checked })"
        />
      </label>
    </section>

    <!-- The menu: out of sight while reading, back with a tap on the middle of the page. -->
    <nav data-reader-ui class="menu-bar bg-base-100/90 text-base-content" :class="{ shown: menuShown || settingsShown }">
      <button class="btn btn-ghost btn-circle btn-sm" :aria-label="t('reader.settings')" :aria-expanded="settingsShown" :title="t('reader.settings')" @click="toggleSettings">
        <ReaderIcon name="settings" />
      </button>
      <button class="btn btn-ghost btn-circle btn-sm" :aria-label="t('reader.previous')" :disabled="page === 1" @click="turn(page - 1)">
        <ReaderIcon name="previous" />
      </button>
      <span aria-live="polite" class="counter bg-base-content/5">{{ page }} / {{ total }}</span>
      <button class="btn btn-ghost btn-circle btn-sm" :aria-label="t('reader.next')" :disabled="page === total" @click="turn(page + 1)">
        <ReaderIcon name="next" />
      </button>
      <OriginalLink class="btn btn-ghost btn-circle btn-sm" :href="article.url" :aria-label="t('reader.original')" :title="t('reader.original')" @click="leave">
        <ReaderIcon name="external" />
      </OriginalLink>
      <button
        class="btn btn-ghost btn-circle btn-sm"
        :class="{ 'text-primary': keptPage }"
        :aria-label="t('reader.keep')"
        :aria-pressed="!!keptPage"
        :title="t('reader.keep')"
        :disabled="pages.busy"
        @click="toggleKept"
      >
        <ReaderIcon name="bookmark" :class="{ 'fill-current': keptPage }" />
      </button>
      <button class="btn btn-ghost btn-circle btn-sm" :aria-label="t('reader.download')" :title="t('reader.download')" :disabled="!blocks.length" @click="download">
        <ReaderIcon name="download" />
      </button>
      <button class="btn btn-ghost btn-circle btn-sm hover:text-error" :aria-label="t('reader.close')" :title="t('reader.close')" @click="dialog?.close()">
        <ReaderIcon name="close" />
      </button>
    </nav>

    <div v-if="keepNote" data-reader-ui class="toast toast-top toast-center z-50">
      <p role="status" class="alert alert-soft text-sm">{{ keepNote }}</p>
    </div>

    <ReaderTutorial v-if="!settings.reader.tutorialSeen && !tutorialDismissed" @done="tutorialDone" />
  </dialog>
</template>

<style scoped>
.reader[open] {
  position: fixed;
  inset: 0;
  width: 100%;
  max-width: none;
  height: 100%;
  max-height: none;
  margin: 0;
  overflow: hidden;
  background: var(--paper);
  color: var(--ink);
  transition: background-color 0.3s, color 0.3s;
}
.view {
  height: 100%;
  overflow: hidden;
}
.sheet {
  height: 100%;
  column-count: 1;
  column-fill: auto;
  overflow-wrap: anywhere;
  font-family: Georgia, 'AppleMyungjo', 'Batang', serif;
  outline: none;
  transition: transform 0.3s ease;
}
.sheet.spread {
  column-count: 2;
}
@media (prefers-reduced-motion: reduce) {
  .sheet {
    transition: none;
  }
}
.source {
  font-family: var(--font-display, system-ui, sans-serif);
  font-size: 0.7em;
  font-weight: 600;
  opacity: 0.65;
}
h1,
.sheet h2 {
  color: var(--heading);
  font-family: 'Helvetica Neue', Arial, 'Apple SD Gothic Neo', sans-serif;
  font-weight: 700;
  line-height: 1.3;
  break-inside: avoid;
  break-after: avoid;
}
h1 {
  /* Alone on the first page rather than taken to the next by a picture that has no room. */
  break-after: auto;
  margin: 0.3em 0 1em;
  font-size: 1.65em;
}
.sheet h2 {
  margin: 1em 0 0.5em;
  font-size: 1.25em;
}
.sheet p {
  margin-bottom: 1.5em;
  text-align: justify;
}
.sheet .source {
  margin-bottom: 0;
}
.note {
  font-family: var(--font-sans, system-ui, sans-serif);
  font-size: 0.7em;
  opacity: 0.7;
}
.note a {
  margin-left: 0.25em;
  text-decoration: underline;
}
/* A picture or video keeps to one page, in a frame of a fixed height, so that the pages do not
   move when it loads. */
.media {
  margin: 0 0 1.5em;
  break-inside: avoid;
}
.media img,
.media .frame {
  display: block;
  width: 100%;
  /* On a phone no higher than a picture as wide as it. */
  height: min(calc(var(--page-height) * 0.55), 75vw);
  border-radius: 0.25rem;
}
.media img {
  object-fit: contain;
}
.media .frame {
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  background: color-mix(in srgb, var(--ink) 8%, transparent);
}
.media iframe {
  width: 100%;
  height: 100%;
  border: 0;
}
.play {
  display: inline-flex;
  align-items: center;
  gap: 0.5em;
  padding: 0.6em 1.1em;
  border: 1px solid var(--rule);
  border-radius: 9999px;
  font-family: var(--font-sans, system-ui, sans-serif);
  font-size: 0.75em;
  font-weight: 600;
  cursor: pointer;
}
.play:hover {
  background: color-mix(in srgb, var(--ink) 10%, transparent);
}
figcaption {
  margin-top: 0.4em;
  font-family: var(--font-sans, system-ui, sans-serif);
  font-size: 0.7em;
  line-height: 1.4;
  opacity: 0.75;
}
blockquote {
  margin: 0 0 1.5em;
  padding-left: 1em;
  border-left: 4px solid var(--rule);
  font-style: italic;
  opacity: 0.85;
  break-inside: avoid;
}

.menu-bar {
  position: absolute;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: 15;
  display: flex;
  height: 4rem;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  border-top: 1px solid rgb(0 0 0 / 0.1);
  font-family: var(--font-sans, system-ui, sans-serif);
  opacity: 0;
  pointer-events: none;
  transform: translateY(100%);
  transition: opacity 0.3s ease, transform 0.3s ease;
  backdrop-filter: blur(12px);
}
/* Reached with the Tab key, the menu comes into sight like after a tap. */
.menu-bar.shown,
.menu-bar:focus-within {
  opacity: 1;
  pointer-events: auto;
  transform: none;
}
.counter {
  min-width: 4.5rem;
  padding: 0.375rem 0.75rem;
  border-radius: 9999px;
  font-size: 0.875rem;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  text-align: center;
}

.word {
  position: fixed;
  z-index: 30;
  font-family: var(--font-sans, system-ui, sans-serif);
  font-size: 0.875rem;
}
/* On a phone a sheet along an edge, or held sideways a panel along a side (see wordPlace.ts). */
.word.bottom,
.word.top {
  left: 0;
  right: 0;
}
.word.bottom {
  bottom: 0;
  border-radius: 1rem 1rem 0 0;
}
.word.top {
  top: 0;
  border-radius: 0 0 1rem 1rem;
}
.word.left,
.word.right {
  top: 0;
  bottom: 0;
  width: 45%;
  border-radius: 0;
}
.word.left {
  left: 0;
}
.word.right {
  right: 0;
}
/* The explanation gives way, so that the buttons under it stay in reach. */
.word .card-body > * {
  flex-shrink: 0;
}
.word .card-body > .explained {
  flex-shrink: 1;
  min-height: 3.5rem;
  overflow-y: auto;
}
.word svg {
  width: 1rem;
  height: 1rem;
}
.settings {
  position: absolute;
  bottom: 5rem;
  left: 50%;
  z-index: 25;
  width: min(23rem, calc(100% - 2rem));
  max-height: calc(100% - 6rem);
  overflow-y: auto;
  padding: 1.25rem;
  border: 1px solid rgb(0 0 0 / 0.1);
  border-radius: 1rem;
  box-shadow: 0 8px 32px rgb(0 0 0 / 0.15);
  font-family: var(--font-sans, system-ui, sans-serif);
  transform: translateX(-50%);
}
.row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  margin-bottom: 1rem;
}
.row:last-child {
  margin-bottom: 0;
}
.label-text {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.875rem;
}
.label-text svg {
  width: 1.125rem;
  height: 1.125rem;
  opacity: 0.6;
}
.swatch {
  width: 2.25rem;
  height: 2.25rem;
  border: 2px solid rgb(0 0 0 / 0.12);
  border-radius: 9999px;
  cursor: pointer;
  transition: transform 0.2s, border-color 0.2s;
}
.swatch:hover {
  transform: scale(1.1);
}
.swatch.active {
  border-color: var(--color-primary);
  box-shadow: 0 0 0 2px var(--color-base-100), 0 0 0 4px var(--color-primary);
}
</style>
