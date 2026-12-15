// Runs electron-builder with the arguments given to it. Run by `npm run dist` and `npm run package`.
//
// The Debian package installs the app in /opt/<product name>. From a folder with spaces in its
// name ("SOS My Feed") Chromium's sandbox helper cannot start the app's processes, so on Linux
// the packages are named "sos-my-feed". Only the files are: the app keeps the name in
// package.json, and with it its window title and its folder for data.
import { spawnSync } from 'node:child_process'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

export function builderArgs(platform, args) {
  return platform === 'linux' ? [...args, '-c.productName=sos-my-feed'] : args
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const desktop = join(dirname(fileURLToPath(import.meta.url)), '..')
  const result = spawnSync('npx', ['electron-builder', ...builderArgs(process.platform, process.argv.slice(2))], {
    cwd: desktop,
    stdio: 'inherit',
    // npx is a script on Windows, which only a shell runs.
    shell: process.platform === 'win32',
  })
  process.exit(result.status ?? 1)
}
