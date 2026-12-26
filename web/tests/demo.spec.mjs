import { readFileSync } from 'node:fs'
import { expect, test } from '@playwright/test'

const samples = JSON.parse(readFileSync('public/samples/samples.json'))

test('agrees with Python on every example, masks an opened image, and talks to no other site', async ({ page }) => {
  const hosts = new Set(), errors = []
  page.on('request', r => { const u = new URL(r.url()); if (u.protocol.startsWith('http')) hosts.add(u.host) })
  page.on('pageerror', e => errors.push(e.message))
  await page.goto('/')
  const status = page.locator('#status')
  await expect(status).toContainText(/of \d+ identifiers hidden/, { timeout: 40_000 })
  for (const { name, hidden, phi } of samples) {
    await page.getByRole('button', { name }).click()
    await expect(status).toContainText(`${hidden} of ${phi.length} identifiers hidden`, { timeout: 40_000 })
  }

  for (const { id, masks } of samples.slice(-3)) { // The number of masks shows that ordinary text gets the same answer too.
    await page.locator('#file').setInputFiles(`public/samples/${id}.png`)
    await expect(status).toContainText(`${masks} identifiers masked`, { timeout: 40_000 })
  }
  const [download] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'Save masked image' }).click()])
  expect(download.suggestedFilename()).toBe('masked.png')
  expect([...hosts]).toEqual(['127.0.0.1:4173'])
  expect(errors).toEqual([])
})

test('shows nothing on the agent side when the model cannot load', async ({ page }) => {
  await page.route('**/reader.onnx', r => r.abort())
  await page.goto('/')
  await expect(page.locator('#status')).toContainText('could not be checked', { timeout: 40_000 })
  await expect(page.getByRole('button', { name: 'Save masked image' })).toBeDisabled()
})

test('fits a phone', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 800 })
  await page.goto('/')
  await expect(page.locator('#samples button')).toHaveCount(6)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
})
