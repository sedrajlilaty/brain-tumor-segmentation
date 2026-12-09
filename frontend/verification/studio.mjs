import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { chromium, devices } from 'playwright-core';

const base = process.env.OBSERVATORY_URL ?? 'http://127.0.0.1:4173';
const output = new URL('../../outputs/fe-002r/after/', import.meta.url);
const fixture = fileURLToPath(new URL('../../outputs/fe-002/synthetic-positive.tiff', import.meta.url));
const browser = await chromium.launch({
  executablePath: process.env.OBSERVATORY_CHROME,
  channel: process.env.OBSERVATORY_CHROME ? undefined : 'chrome',
  args: ['--enable-unsafe-swiftshader'],
});
const matrix = [[1366, 768], [1440, 900], [1920, 1080], [1024, 768], [390, 844]];
const metrics = {};

function measure(page) {
  return page.evaluate(() => {
    const box = selector => {
      const element = document.querySelector(selector);
      const { clientWidth, clientHeight, scrollWidth, scrollHeight } = element;
      return { clientWidth, clientHeight, scrollWidth, scrollHeight };
    };
    return {
      document: box('html'), workspace: box('.app-content'), rail: box('.app-rail'),
      inspector: box('.mri-inspector'),
      viewports: [...document.querySelectorAll('.mri-image-window')].map(view => {
        const bounds = view.getBoundingClientRect();
        const frame = view.querySelector('.mri-image-transform').getBoundingClientRect();
        return {
          width: bounds.width, height: bounds.height,
          imageWidth: frame.width, imageHeight: frame.height,
          fits: frame.left >= bounds.left - 1 && frame.top >= bounds.top - 1
            && frame.right <= bounds.right + 1 && frame.bottom <= bounds.bottom + 1,
        };
      }),
    };
  });
}

function withinScreen(sizes) {
  assert.ok(sizes.document.scrollHeight <= sizes.document.clientHeight + 1, 'Document scrolls');
  assert.ok(sizes.workspace.scrollHeight <= sizes.workspace.clientHeight + 1, 'Workspace scrolls');
  assert.ok(sizes.workspace.scrollWidth <= sizes.workspace.clientWidth + 1, 'Workspace overflows horizontally');
  assert.ok(sizes.document.scrollWidth <= sizes.document.clientWidth + 1, 'Document overflows horizontally');
  for (const view of sizes.viewports) {
    assert.ok(view.height > 60, 'Viewer is too short');
    assert.ok(view.fits && view.imageWidth > 50, 'Default fit lost the image');
    assert.ok(Math.abs(view.imageWidth - view.imageHeight) < 1, 'Square image is distorted');
  }
}

async function screenshot(page, name) {
  await page.evaluate(() => document.fonts.ready.then(() => true));
  await page.screenshot({ path: fileURLToPath(new URL(name + '.png', output)) });
}

try {
  await fs.mkdir(output, { recursive: true });
  for (const [width, height] of matrix) {
    const size = width + 'x' + height;
    const desktop = width >= 1366;
    const profile = width === 390 ? devices['Pixel 7'] : width === 1024 ? devices['iPad (gen 7) landscape'] : {};
    const page = await browser.newPage({ ...profile, viewport: { width, height }, reducedMotion: 'reduce' });
    page.setDefaultTimeout(15_000);
    const errors = [];
    let requests = 0;
    page.on('pageerror', error => errors.push(error.message));
    page.on('request', request => { if (request.url().endsWith('/segmentation/predict')) requests++; });
    for (const route of ['workspace', 'anatomy', 'models', 'research', 'about']) {
      await page.goto(base + '/' + route);
      if (route === 'anatomy') await page.locator('canvas[data-model-ready]').waitFor();
      if (route === 'models') await page.getByText('Ready in registry', { exact: true }).waitFor();
      if (route === 'research') {
        await page.getByText('Mean luminance').waitFor();
        assert.equal(await page.locator('.research-bars span').count(), 16);
      }
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), size + ' ' + route);
      await screenshot(page, size + '-' + route);
    }
    if (width === 1440) {
      await page.goto(base + '/research?brand=monogram');
      const brand = page.getByLabel('Brand concept');
      for (const concept of ['monogram', 'lens', 'signature']) {
        await brand.selectOption(concept);
        await page.locator('.rail-brand-art img').evaluate(img => img.decode());
        await screenshot(page, 'brand-' + concept);
      }
      const rail = page.locator('.app-rail');
      const initial = await rail.boundingBox();
      await page.locator('.app-content').evaluate(el => {
        el.style.setProperty('padding-bottom', '120vh');
        el.scrollTop = 400;
      });
      assert.equal(await page.locator('.app-content').evaluate(el => el.scrollTop), 400);
      assert.deepEqual(await rail.boundingBox(), initial);
      await page.locator('.app-content').evaluate(el => {
        el.style.removeProperty('padding-bottom');
        el.scrollTop = 0;
      });
      await page.setViewportSize({ width, height: 380 });
      const destinations = page.locator('.rail-navigation');
      await page.locator('.rail-navigation[data-overflow]').waitFor();
      const brandTop = (await page.locator('.rail-brand').boundingBox()).y;
      const utilityTop = (await page.locator('.rail-utility').boundingBox()).y;
      assert.ok(await destinations.evaluate(el => {
        el.scrollTop = el.scrollHeight;
        return el.scrollTop > 0;
      }));
      assert.equal((await page.locator('.rail-brand').boundingBox()).y, brandTop);
      assert.equal((await page.locator('.rail-utility').boundingBox()).y, utilityTop);
      await page.setViewportSize({ width, height });
      const slider = page.getByRole('slider', { name: /Compare synthetic/ });
      await slider.focus();
      await slider.press('ArrowLeft');
      assert.equal(await slider.inputValue(), '51');
      await page.getByRole('button', { name: 'Original', exact: true }).click();
      assert.equal(await slider.count(), 0);
      await page.getByRole('button', { name: 'Teaching outline', exact: true }).click();
      await page.getByRole('slider', { name: 'Teaching outline opacity' }).fill('45');
      await page.getByRole('button', { name: '2× zoom', exact: true }).click();
      assert.equal(await page.getByRole('button', { name: '2× zoom' }).getAttribute('aria-pressed'), 'true');
    }
    await page.goto(base + '/workspace');
    const upload = await page.getByRole('button', { name: /Choose TIFF/ }).boundingBox();
    assert.ok(upload.y + upload.height < height, size + ' initial upload below fold');
    if (!desktop) {
      await page.close();
      continue;
    }
    withinScreen(await measure(page));
    await page.locator('input[type=file]').setInputFiles(fixture);
    await page.getByText(/TIFF structure validated/).waitFor();
    await page.getByRole('button', { name: 'Analyze', exact: true }).click();
    await page.getByText('Analysis complete.', { exact: true }).waitFor();
    await page.locator('summary').filter({ hasText: 'Connected regions' }).click();
    const inspector = page.getByRole('button', { name: 'Inspector' });
    for (const [layout, count] of [['Single', 1], ['Dual', 2], ['Quad', 4]]) {
      await page.getByRole('button', { name: layout, exact: true }).click();
      assert.equal(await page.locator('.mri-image-window').count(), count);
      for (const state of ['expanded', 'collapsed']) {
        if (state === 'collapsed') await inspector.click();
        const sizes = await measure(page);
        withinScreen(sizes);
        metrics[size + '-' + layout + '-' + state] = sizes;
        await screenshot(page, size + '-' + layout + '-' + state);
      }
      await inspector.click();
    }
    if (width === 1366) {
      const panel = page.locator('.mri-inspector');
      await panel.locator('details').evaluateAll(nodes => nodes.forEach(node => { node.open = true; }));
      assert.ok(await panel.evaluate(el => {
        el.scrollTop = el.scrollHeight;
        return el.scrollTop > 0;
      }), 'Expanded inspector details must scroll locally');
      withinScreen(await measure(page));
      const fullscreen = page.getByRole('button', { name: 'Fullscreen' });
      await fullscreen.click();
      await page.waitForFunction(() => document.fullscreenElement?.classList.contains('mri-image-panel'));
      assert.equal((await measure(page)).viewports.filter(view => view.fits).length, 4);
      await fullscreen.click();
      await page.waitForFunction(() => !document.fullscreenElement);
    }
    const frame = page.locator('.mri-image-transform');
    const zoom = page.getByRole('button', { name: 'Zoom in' });
    await zoom.click();
    const view = page.locator('.mri-image-window').first();
    const bounds = await view.boundingBox();
    await page.mouse.move(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
    await page.mouse.down();
    await page.mouse.move(bounds.x + bounds.width / 2 + 20, bounds.y + bounds.height / 2 + 10);
    await page.mouse.up();
    const transforms = await frame.evaluateAll(nodes => nodes.map(node => node.style.transform));
    assert.equal(new Set(transforms).size, 1);
    assert.doesNotMatch(transforms[0], /translate\(0%, 0%\)/);
    await page.getByRole('button', { name: 'Reset view' }).click();
    await page.getByRole('button', { name: 'Collapse sidebar' }).click();
    withinScreen(await measure(page));
    await screenshot(page, size + '-collapsed-rail');
    await page.getByRole('button', { name: 'Expand sidebar' }).click();
    await page.setViewportSize({ width: 1280, height: 720 });
    withinScreen(await measure(page));
    await page.setViewportSize({ width: Math.floor(width / 2), height: Math.floor(height / 2) });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Overflow at 200% equivalent CSS viewport');
    await page.getByRole('button', { name: 'Single', exact: true }).click();
    assert.equal(requests, 1, 'Layout or resize accidentally repeated inference');
    assert.deepEqual(errors, []);
    await page.close();
  }
  await fs.writeFile(new URL('measurements.json', output), JSON.stringify(metrics, null, 2));
  console.log('Passed studio capture matrix, one-screen sizing, synchronized transforms, rail anchoring, and Research Lab controls.');
} finally {
  await browser.close();
}
