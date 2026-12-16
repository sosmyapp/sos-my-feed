import { describe, expect, it } from 'vitest'
import { builderArgs } from '../scripts/dist.mjs'

describe('builderArgs', () => {
  it('names the Linux install folder without spaces, which the Chromium sandbox cannot start from', () => {
    expect(builderArgs('linux', 'x64', ['--publish', 'never'])).toContain('-c.productName=sos-my-feed')
  })

  it('builds the Linux packages for the processor whose uv was fetched', () => {
    expect(builderArgs('linux', 'x64', ['--publish', 'never'])).toEqual([
      '--publish',
      'never',
      '-c.productName=sos-my-feed',
      '--x64',
    ])
    expect(builderArgs('linux', 'arm64', [])).toEqual(['-c.productName=sos-my-feed', '--arm64'])
  })

  it('leaves the macOS and Windows builds as they are', () => {
    expect(builderArgs('darwin', 'arm64', ['--dir'])).toEqual(['--dir'])
    expect(builderArgs('win32', 'x64', [])).toEqual([])
  })
})
