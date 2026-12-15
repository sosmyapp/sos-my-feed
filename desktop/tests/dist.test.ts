import { describe, expect, it } from 'vitest'
import { builderArgs } from '../scripts/dist.mjs'

describe('builderArgs', () => {
  it('names the Linux install folder without spaces, which the Chromium sandbox cannot start from', () => {
    expect(builderArgs('linux', ['--publish', 'never'])).toEqual(['--publish', 'never', '-c.productName=sos-my-feed'])
  })

  it('leaves the macOS and Windows builds as they are', () => {
    expect(builderArgs('darwin', ['--dir'])).toEqual(['--dir'])
    expect(builderArgs('win32', [])).toEqual([])
  })
})
