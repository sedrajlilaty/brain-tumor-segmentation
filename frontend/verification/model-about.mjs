import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { chromium, devices } from 'playwright-core';
import { saveCapture, startCapture } from './browser-capture.mjs';

const base = process.env.OBSERVATORY_URL ?? 'http://127.0.0.1:4173';
const output = new URL('../../outputs/fe-002r/model-about/', import.meta.url);
await fs.mkdir(output, { recursive: true });
const browser = await chromium.launch({
  executablePath: process.env.OBSERVATORY_CHROME,
  channel: process.env.OBSERVATORY_CHROME ? undefined : 'chrome',
});
const profiles = [
  ['desktop', { viewport: { width: 1440, height: 900 } }],
  ['tablet', devices['iPad (gen 7)']],
  ['mobile', devices['Pixel 7']],
];
const shot = (page, name, fullPage = false) => page.screenshot({
  path: fileURLToPath(new URL(name + '.png', output)), fullPage, animations: 'disabled',
});
const heading = (page, name) => page.getByRole('heading', { level: 1, name }).waitFor();
const settle = page => page.evaluate(() => Promise.all(document.getAnimations().map(animation => animation.finished.catch(() => {}))));

try {
  for (const [profile, options] of profiles) {
    const page = await browser.newPage(options);
    const rail = page.locator(profile === 'mobile' ? '.mobile-rail' : '.app-rail');
    for (const [route, title] of [['models', 'Model Intelligence'], ['about', 'About NeuroVision']]) {
      await page.goto(base + '/' + route);
      await heading(page, title);
      if (route === 'models') {
        await page.getByText('Ready in registry', { exact: true }).waitFor();
        for (const value of ['83.67%', '71.92%', '85.48%', '81.93%', '88.38%', '23 / 224', '10 / 337']) {
          await page.locator('.evaluation, .evidence-metric').getByText(value, { exact: true }).waitFor();
        }
      } else {
        await page.locator('.about-brain').evaluate(image => image.decode());
        assert.equal(await page.locator('.about-evidence canvas').count(), 0);
      }
      await page.evaluate(() => document.fonts.ready);
      const overflow = await page.evaluate(() => {
        const main = document.querySelector('.app-content');
        return document.documentElement.scrollWidth > innerWidth || main.scrollWidth > main.clientWidth + 1;
      });
      assert.equal(overflow, false, profile + ' ' + route);
      const before = await rail.boundingBox();
      await page.locator('.evidence-page > :last-child').scrollIntoViewIfNeeded();
      const after = await rail.boundingBox();
      assert.ok(Math.abs(before.y - after.y) < 1, 'Rail moved during scrolling');
      await page.evaluate(() => {
        document.querySelector('.app-content').scrollTop = 0;
        window.scrollTo(0, 0);
      });
      await shot(page, profile + '-' + route + '-viewport');
      // Expand the desktop scroll container for the archival capture only.
      const captureStyle = await page.addStyleTag({ content: '@media (min-width: 741px) { .app-shell { height: auto; min-height: 100dvh; } .app-rail { position: sticky; top: 0; height: 100dvh; align-self: start; } .app-content { overflow: visible; } }' });
      await shot(page, profile + '-' + route + '-full', true);
      await captureStyle.evaluate(style => style.remove());
    }
    await page.close();
  }

  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  await page.goto(base + '/about');
  await heading(page, 'About NeuroVision');
  const stop = await startCapture(page);
  const nav = page.locator('.app-nav');
  await nav.getByRole('link', { name: 'Model Intelligence' }).click();
  await heading(page, 'Model Intelligence');
  const encoder = page.getByRole('button', { name: 'Encoder', exact: true });
  await encoder.focus();
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  assert.equal(await page.getByRole('button', { name: 'Bottleneck' }).getAttribute('aria-pressed'), 'true');
  await page.getByText(/identity center/).waitFor();
  const skips = page.getByRole('button', { name: 'Skip connections' });
  await skips.hover();
  await page.getByText(/Four matching-resolution encoder features/).waitFor();
  await shot(page, 'architecture-interaction');
  const slider = page.getByRole('slider', { name: 'Dice epoch', exact: true });
  await slider.focus();
  await slider.press('ArrowLeft');
  assert.equal(await slider.getAttribute('aria-valuetext'), 'Epoch 13');
  const chart = page.locator('.evidence-chart').first();
  assert.match(await chart.locator('output').innerText(), /84\.08%/);
  await chart.locator('svg').hover({ position: { x: 25, y: 40 } });
  assert.equal(await slider.getAttribute('aria-valuetext'), 'Epoch 1');
  await shot(page, 'chart-interaction');
  await page.getByText('Learning rate schedule', { exact: true }).click();
  await page.getByText(/After epoch 22.*training ended/).waitFor();
  await nav.getByRole('link', { name: 'About' }).click();
  await heading(page, 'About NeuroVision');
  await settle(page);
  await saveCapture(browser, await stop(), new URL('interactions.webm', output));

  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.route('**/api/v1/models', route => route.fulfill({ json: [] }));
  await page.goto(base + '/models');
  await page.getByRole('heading', { name: 'Baseline V1 missing from registry' }).waitFor();
  await page.getByText('83.67%', { exact: true }).waitFor();
  assert.equal(await page.locator('.evidence-page').evaluate(el => el.getAnimations({ subtree: true }).length), 0);
  await page.unroute('**/api/v1/models');
  await page.route('**/api/v1/models', route => route.fulfill({ status: 503, json: {} }));
  await page.reload();
  await page.getByRole('heading', { name: 'Model registry unavailable' }).waitFor();
  await page.getByText('83.67%', { exact: true }).waitFor();
} finally {
  await browser.close();
}
console.log('Model and About routes passed on desktop, tablet and phone. Captures written to ' + fileURLToPath(output));
