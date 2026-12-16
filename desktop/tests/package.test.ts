import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

const config = JSON.parse(readFileSync(join(__dirname, '..', 'package.json'), 'utf8'))

describe('the packaged backend', () => {
  it('ships the Python version pin, so uv installs the Python the tests ran on', () => {
    const backend = config.build.extraResources.find((entry: { to: string }) => entry.to === 'backend')
    expect(backend.filter).toContain('.python-version')
  })
})

describe('the Windows installer', () => {
  it('is an installer for 64-bit Windows', () => {
    expect(config.build.win.target).toEqual([{ target: 'nsis', arch: ['x64'] }])
  })

  it('ships uv under the name it has on each platform', () => {
    const uv = config.build.extraResources.find((entry: { to: string }) => entry.to === 'uv')
    expect(uv.filter).toEqual(expect.arrayContaining(['uv', 'uv.exe']))
  })

  it('ships Python itself, so the first launch does not have to download it', () => {
    expect(config.build.win.extraResources).toEqual([{ from: 'vendor/python', to: 'python' }])
    expect(config.scripts.dist).toContain('npm run python')
  })

  it('installs for the current user, without asking for administrator rights', () => {
    expect(config.build.nsis.perMachine).toBe(false)
  })
})

describe('the Linux packages', () => {
  it('are an AppImage and a Debian package, built for the processor of the machine that builds them', () => {
    // No fixed arch: each is built on a machine of its own processor, next to the uv for it.
    expect(config.build.linux.target).toEqual(['AppImage', 'deb'])
  })

  it('are named like the other downloads, without spaces', () => {
    expect(config.build.appImage.artifactName).toBe('SOS-My-Feed-${version}-${arch}.${ext}')
    expect(config.build.deb.artifactName).toBe('SOS-My-Feed-${version}-${arch}.${ext}')
  })

  it('name a maintainer, which a Debian package must have', () => {
    expect(config.build.linux.maintainer).toBeTruthy()
  })

  it('install the sound and graphics libraries that Electron cannot start without', () => {
    // electron-builder's own list leaves them out; a desktop without them stops at launch.
    expect(config.build.deb.depends).toEqual(
      expect.arrayContaining(['libgtk-3-0', 'libnss3', 'libgbm1']),
    )
  })

  it('ask for the real sound library first, which on Ubuntu 24.04 is libasound2t64', () => {
    // There "libasound2" is also provided by an OSS emulation (liboss4-salsa-asound2) that
    // Electron cannot start with; apt picks it when libasound2 is named first and is not installed.
    expect(config.build.deb.depends).toContain('libasound2t64 | libasound2')
  })

  it('tie the window to the menu entry, so the desktop shows the app icon for it', () => {
    expect(config.desktopName).toBe('sos-my-feed.desktop')
    expect(config.build.linux.syncDesktopName).toBe(true)
  })

  it('show the product name in the applications menu, though their files are named sos-my-feed', () => {
    expect(config.build.linux.desktop.entry.Name).toBe('SOS My Feed')
  })
})
