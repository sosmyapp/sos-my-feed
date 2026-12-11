<script setup lang="ts">
// A link to an article's page on its site: in the browser inside the app where there is one and
// the reader has not chosen otherwise in Settings, in a new tab or the system's browser elsewhere.
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { inAppBrowser } from '../browser'
import { useSettingsStore } from '../stores/settings'

defineProps<{ href: string }>()
const settings = useSettingsStore()
const browser = inAppBrowser()
const inside = computed(() => !!browser && settings.linksInside)
const route = useRoute()
</script>

<template>
  <!-- `back`: the reader opened there closes back to this page. In the browser itself the link
       takes the place of the page shown, so that closing still goes back to where it was opened from. -->
  <RouterLink v-if="inside" :to="{ path: '/browse', query: { url: href, back: '1' } }" :replace="route.name === 'browse'"><slot /></RouterLink>
  <a v-else :href="href" target="_blank" rel="noreferrer"><slot /></a>
</template>
