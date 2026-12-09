import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { assertFraming, silhouette } from './framing.mjs';

const url = process.env.OBSERVATORY_URL ?? 'http://127.0.0.1:5173';
const output = new URL('../../outputs/fe-002r/framing/', import.meta.url);
const browser = await chromium.launch({
  executablePath: process.env.OBSERVATORY_CHROME,
  channel: process.env.OBSERVATORY_CHROME ? undefined : 'chrome',
  args: ['--enable-unsafe-swiftshader'],
});

try {
  await fs.mkdir(output, { recursive: true });
  const metrics = {};
  for (const [name, width, height] of [['desktop', 1440, 900], ['ultrawide', 2560, 1080],
    ['tablet-portrait', 820, 1180], ['tablet-landscape', 1024, 768], ['mobile', 390, 844]]) {
    const page = await browser.newPage({ viewport: { width, height } });
    for (const [route, slug] of [['/', 'landing'], ['/anatomy', 'anatomy']]) {
      await page.goto(url + route);
      const viewer = page.getByRole('region', { name: 'Brain reference viewer' });
      const canvas = viewer.locator('canvas[data-model-ready]');
      await viewer.scrollIntoViewIfNeeded();
      await canvas.waitFor();
      const label = slug + '-' + name;
      const initial = await assertFraming(page, canvas, label + ' default');
      metrics[label] = initial;
      await viewer.screenshot({ path: fileURLToPath(new URL('after-' + label + '.png', output)) });
      await page.waitForTimeout(400);
      await assertFraming(page, canvas, label + ' idle');
      if (slug === 'landing' && name === 'desktop') {
        await page.locator('.discovery').scrollIntoViewIfNeeded();
        await page.waitForTimeout(950);
        await assertFraming(page, canvas, label + ' scroll');
        await page.evaluate(() => scrollTo(0, 0));
      }
      await viewer.getByRole('button', { name: 'Pause idle and scroll motion' }).click();
      await viewer.getByRole('button', { name: 'Focus brain' }).click();
      await page.waitForTimeout(950);
      const focused = await silhouette(page, canvas);
      assert.ok(focused.right - focused.left > initial.right - initial.left, label + ' focus magnifies anatomy');
      await viewer.getByRole('button', { name: 'Reset camera' }).click();
      await page.waitForTimeout(950);
      await assertFraming(page, canvas, label + ' reset');
      if (name === 'desktop') {
        if (slug === 'anatomy') {
          await page.getByRole('button', { name: 'Collapse sidebar' }).click();
          await page.waitForTimeout(400);
          await assertFraming(page, canvas, label + ' collapsed rail');
        }
        await viewer.getByRole('button', { name: 'Fullscreen' }).click();
        await page.waitForFunction(() => document.fullscreenElement &&
          Math.abs(document.fullscreenElement.querySelector('canvas').clientWidth - innerWidth) < 2);
        await page.waitForTimeout(350);
        await assertFraming(page, canvas, label + ' fullscreen');
        await viewer.getByRole('button', { name: 'Exit fullscreen' }).click();
        await page.waitForFunction(() => !document.fullscreenElement);
        await page.waitForTimeout(350);
        await assertFraming(page, canvas, label + ' after fullscreen');
      }
    }
    await page.close();
  }
  await fs.writeFile(new URL('framing.json', output), JSON.stringify(metrics, null, 2) + '\n');
  console.log('Passed default, idle, focus and reset on both viewers at five sizes, plus desktop fullscreen and Anatomy rail resize.');
} finally {
  await browser.close();
}
