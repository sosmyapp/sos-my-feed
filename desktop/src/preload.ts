// Gives the app's pages the browser inside the app (`window.sosBrowser`, as frontend/src/browser.ts
// expects it) and the app's updater (`window.sosUpdates`, as frontend/src/stores/update.ts expects it). The main process answers only the app's own pages, never a page of the browser,
// which gets no preload at all.
import { contextBridge, ipcRenderer, type IpcRendererEvent } from 'electron'

contextBridge.exposeInMainWorld('sosBrowser', {
  open: (url: string) => ipcRenderer.send('browser:open', url),
  place: (box: unknown) => ipcRenderer.send('browser:place', box),
  go: (step: string) => ipcRenderer.send('browser:go', step),
  listen(heard: (state: unknown) => void) {
    const hear = (_event: IpcRendererEvent, state: unknown) => heard(state)
    ipcRenderer.on('browser:state', hear)
    // What it shows already, as for pages opened again after another page of the app.
    ipcRenderer.send('browser:tell')
    return () => void ipcRenderer.removeListener('browser:state', hear)
  },
})

contextBridge.exposeInMainWorld('sosUpdates', {
  // The page says what the app finds in the reader's language, then asks it to install it.
  check: (): Promise<{ version: string; installable: boolean } | null> => ipcRenderer.invoke('check-for-updates'),
  install: (): Promise<void> => ipcRenderer.invoke('install-update'),
})
