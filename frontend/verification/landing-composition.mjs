import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { assertFraming } from './framing.mjs';
import { saveCapture, startCapture } from './browser-capture.mjs';

const baseline = process.argv.includes('--baseline');
const output = new URL('../../outputs/fe-000r2/' + (baseline ? 'before/' : 'after/'), import.meta.url);
const url = process.env.OBSERVATORY_URL ?? 'http://127.0.0.1:4173';
const ready = 'canvas[data-model-ready="true"]';
const chapters = ['arrival', 'discovery', 'intelligence', 'workspace'];
const profiles = [
  [1280, 720], [1366, 768], [1440, 900], [1536, 864], [1920, 1080],
  [768, 1024, 'tablet'], [1024, 768, 'tablet'],
  [360, 800, 'mobile'], [390, 844, 'mobile'], [430, 932, 'mobile'],
  [1152, 720, 'zoom-125', 1.25], [960, 600, 'zoom-150', 1.5],
];
const browserOptions = {
  executablePath: process.env.OBSERVATORY_CHROME,
  channel: process.env.OBSERVATORY_CHROME ? undefined : 'chrome',
  args: ['--enable-unsafe-swiftshader'],
};
const browser = await chromium.launch(browserOptions);
const measurements = {};

async function capture(page, name, fullPage = false) {
  await page.screenshot({ path: fileURLToPath(new URL(name + '.png', output)), fullPage });
}

try {
  await fs.mkdir(output, { recursive: true });
  for (const [width, height, profile = 'desktop', deviceScaleFactor = 1] of profiles) {
    const name = profile + '-' + width + 'x' + height;
    const touch = profile === 'tablet' || profile === 'mobile';
    const nativeZoom = !baseline && deviceScaleFactor !== 1;
    const zoomContext = nativeZoom ? await chromium.launchPersistentContext('', {
      ...browserOptions, viewport: { width: 1440, height: 900 },
    }) : null;
    if (zoomContext) {
      const settings = zoomContext.pages()[0];
      await settings.goto('chrome://settings/appearance');
      await settings.locator('select#zoomLevel').selectOption(String(deviceScaleFactor));
    }
    const page = zoomContext ? await zoomContext.newPage() : await browser.newPage({
      viewport: { width, height }, hasTouch: touch, isMobile: profile === 'mobile', deviceScaleFactor,
    });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(url);
    await page.locator(ready).waitFor({ timeout: 45000 });
    await page.getByRole('button', { name: 'Pause idle and scroll motion' }).evaluate(button => button.click());
    measurements[name] = await page.evaluate(() => {
      const selectors = {
        navbar: '.masthead', label: '#arrival .eyebrow', headline: '#arrival h1', description: '#arrival .intro',
        cta: '#arrival .primary', brain: 'canvas[data-model-ready]', instructions: '.view-bottom > p',
        controls: '.controls', credit: '.viewer-wrap figcaption', comparison: '#intelligence .slice-image',
      };
      const rectangles = Object.fromEntries(Object.entries(selectors).map(([key, selector]) => {
        const { x, y, width, height, right, bottom } = document.querySelector(selector).getBoundingClientRect();
        return [key, { x, y, width, height, right, bottom }];
      }));
      return { viewport: [innerWidth, innerHeight], devicePixelRatio, documentWidth: document.documentElement.scrollWidth, rectangles };
    });
    await capture(page, name + '-initial');
    if (!baseline) {
      const { documentWidth, rectangles, viewport } = measurements[name];
      assert.deepEqual(viewport, [width, height]);
      if (nativeZoom) assert.equal(measurements[name].devicePixelRatio, deviceScaleFactor);
      assert.equal(documentWidth, width, name + ' horizontal overflow');
      if (profile === 'desktop') {
        const { comparison, ...hero } = rectangles;
        for (const [part, rect] of Object.entries(hero)) {
          assert.ok(rect.x >= 0 && rect.right <= width && rect.y >= 0 && rect.bottom <= height, name + ' ' + part);
        }
        assert.ok(hero.headline.right <= hero.brain.x, name + ' headline overlaps canvas');
        assert.equal(comparison.width, comparison.height);
          assert.ok(comparison.width >= 420 && comparison.width <= 560, name + ' comparison size');
          assert.ok(await page.locator('#intelligence').evaluate(section => section.offsetHeight <= innerHeight),
            name + ' fits the comparison and its explanation in one viewport');
        await assertFraming(page, page.locator(ready), name);
      }
      assert.deepEqual(errors, []);
    }
    if (profile === 'desktop' || (width === 390 && touch) || (width === 1024 && touch)) {
      for (const chapter of chapters.slice(1)) {
        await page.locator('#' + chapter).evaluate(element => element.scrollIntoView({ block: 'start' }));
        await page.locator('#' + chapter + ' img:visible').evaluateAll(images => Promise.all(images.map(image => image.decode())));
        if (width === 1440 || width === 390 || width === 1024) await capture(page, name + '-' + chapter);
      }
      await page.evaluate(() => scrollTo(0, 0));
      await capture(page, name + '-full', true);
    }
    if (!baseline && width === 390) {
      await page.keyboard.press('Tab');
      assert.equal(await page.evaluate(() => document.activeElement.textContent), 'Skip to content');
      await page.keyboard.press('Enter');
      assert.equal(await page.evaluate(() => document.activeElement.id), 'arrival');
      const navigation = page.getByRole('navigation', { name: 'Main navigation' });
      await navigation.getByRole('link', { name: 'Anatomy' }).tap();
      assert.equal(new URL(page.url()).hash, '#discovery');
      await navigation.getByRole('link', { name: 'Research' }).tap();
      assert.equal(new URL(page.url()).hash, '#intelligence');
      const slider = page.getByRole('slider');
      for (const [key, value] of [['Home', '1'], ['End', '99']]) {
        await slider.press(key);
        assert.equal(await slider.inputValue(), value);
        const comparison = page.locator('#intelligence .slice-image');
        assert.match(await comparison.locator('.slice-overlay').getAttribute('style'), new RegExp(value + '%'));
        const image = await comparison.boundingBox();
        const grip = await comparison.locator('.slice-grip').boundingBox();
        assert.ok(grip.x >= image.x && grip.x + grip.width <= image.x + image.width);
      }
      await page.getByRole('link', { name: 'Enter the workspace' }).tap();
      assert.equal(new URL(page.url()).hash, '#workspace');
      await page.getByRole('link', { name: 'Open MRI workspace' }).tap();
      assert.equal(new URL(page.url()).pathname, '/workspace');
      await page.getByRole('heading', { name: 'MRI Analysis', exact: true }).waitFor();
    }
    if (zoomContext) await zoomContext.close();
    else await page.close();
  }
  await fs.writeFile(new URL('measurements.json', output), JSON.stringify(measurements, null, 2) + '\n');
  if (!baseline) {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    await page.goto(url);
    await page.locator(ready).waitFor({ timeout: 45000 });
    const stop = await startCapture(page);
    await page.waitForTimeout(700);
    for (const chapter of chapters.slice(1)) {
      await page.locator('#' + chapter).evaluate(element => element.scrollIntoView({ behavior: 'smooth', block: 'start' }));
      await page.waitForTimeout(1400);
    }
    await saveCapture(browser, await stop(), new URL('landing-scroll.webm', output));
    await page.close();
  }
  console.log('Captured ' + profiles.length + ' viewport profiles in ' + fileURLToPath(output));
} finally {
  await browser.close();
}
