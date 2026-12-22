<script setup lang="ts">
import { ref } from 'vue'
import { t } from '../i18n'
import { isNative, saveFile } from '../native'
import { useBackupStore } from '../stores/backup'
import { useFeedsStore } from '../stores/feeds'

const backup = useBackupStore()
const feeds = useFeedsStore()
// Off at first: the size of the text and the like suit one device and not another.
const withSettings = ref(false)

// The Android app does not follow a link to a download.
const native = isNative()

async function exportBackup() {
  const answer = await fetch('/api/backup')
  if (answer.ok) saveFile('sos-my-feed-backup.json', await answer.text(), 'application/json')
}

async function importBackup(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  // Cleared, so that choosing the same file again imports it again.
  input.value = ''
  if (file) await backup.restore(await file.text(), withSettings.value)
}
</script>

<template>
  <section class="card card-border mb-4 bg-base-100" aria-labelledby="backup">
    <div class="card-body gap-4">
      <div>
        <h2 id="backup" class="card-title">{{ t('backup.title') }}</h2>
        <p class="text-sm text-base-content/70">{{ t('backup.intro') }}</p>
      </div>
      <label class="flex items-center gap-2 text-sm">
        <input v-model="withSettings" type="checkbox" class="checkbox checkbox-sm" :disabled="backup.busy" />
        {{ t('backup.settings') }}
      </label>
      <div class="flex flex-wrap gap-2">
        <button v-if="native" class="btn btn-sm" @click="exportBackup">{{ t('backup.export') }}</button>
        <a v-else class="btn btn-sm" href="/api/backup" download="sos-my-feed-backup.json">{{ t('backup.export') }}</a>
        <label class="btn btn-sm" :class="{ 'btn-disabled': backup.busy || feeds.busy }">
          {{ t('backup.import') }}
          <input type="file" accept=".json,application/json" class="hidden" :disabled="backup.busy || feeds.busy" @change="importBackup" />
        </label>
      </div>
      <p v-if="backup.busy" role="status" class="text-sm">{{ t('feed.busy') }}</p>
      <div v-if="backup.added" role="status" class="alert alert-success alert-soft">{{ t('backup.added', { ...backup.added }) }}</div>
      <div v-if="backup.error" role="alert" class="alert alert-error alert-soft">{{ backup.error }}</div>
    </div>
  </section>
</template>
