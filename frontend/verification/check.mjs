import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const url = process.env.OBSERVATORY_URL ?? 'http://127.0.0.1:4173';
const output = new URL('./fe-000r/', import.meta.url);
const saveArtifacts = !process.argv.includes('--no-artifacts');
const tabletCaptures = process.argv.includes('--tablet-captures');
const browser = await chromium.launch({
  executablePath: process.env.OBSERVATORY_CHROME,
  channel: process.env.OBSERVATORY_CHROME ? undefined : 'chrome',
  args: ['--enable-unsafe-swiftshader'],
});
const metrics = {};
const ready = 'canvas[data-model-ready="true"]';

async function capture(page, name) {
  if (saveArtifacts && (!tabletCaptures || name.startsWith('tablet-'))) {
    await page.screenshot({ path: fileURLToPath(new URL(name + '.png', output)) });
  }
}

async function silhouette(page, canvas) {
  const image = (await canvas.screenshot({ style: `
    .canvas-layer canvas { background: #ff00ff !important; }
    .arrival, body::before { visibility: hidden !important; }
  ` })).toString('base64');
  return page.evaluate(async encoded => {
    const bitmap = new Image();
    bitmap.src = 'data:image/png;base64,' + encoded;
    await bitmap.decode();
    const scratch = document.createElement('canvas');
    const width = scratch.width = bitmap.width;
    const height = scratch.height = bitmap.height;
    const context = scratch.getContext('2d');
    context.drawImage(bitmap, 0, 0);
    const { data } = context.getImageData(0, 0, width, height);
    let left = width, right = -1, top = height, bottom = -1;
    // Ignore fractional-pixel rasterization at the screenshot's CSS box edge.
    for (let y = 2; y < height - 2; y++) {
      for (let x = 2; x < width - 2; x++) {
        const offset = (y * width + x) * 4;
        if (data[offset] > 235 && data[offset + 1] < 25 && data[offset + 2] > 235) continue;
        left = Math.min(left, x);
        right = Math.max(right, x);
        top = Math.min(top, y);
        bottom = Math.max(bottom, y);
      }
    }
    return { left, right, top, bottom, width, height };
  }, image);
}

async function assertFraming(page, canvas, label) {
  const bounds = await silhouette(page, canvas);
  const { left, right, top, bottom, width, height } = bounds;
  assert.ok(right - left > width * .15, label + ' has a visible brain');
  assert.ok(Math.min(left, top, width - 1 - right, height - 1 - bottom) > 2, label + ' clips the brain: ' + JSON.stringify(bounds));
  const stage = await canvas.boundingBox();
  const model = { x: stage.x + left / width * stage.width, y: stage.y + top / height * stage.height,
    right: stage.x + right / width * stage.width, bottom: stage.y + bottom / height * stage.height };
  const textRects = await page.locator('.arrival h1, .arrival .intro, .arrival .primary').evaluateAll(elements =>
    elements.flatMap(element => {
      const range = document.createRange();
      range.selectNodeContents(element);
      return Array.from(range.getClientRects(), rect => rect.toJSON());
    }));
  assert.ok(textRects.every(rect => rect.right <= model.x || rect.left >= model.right ||
    rect.bottom <= model.y || rect.top >= model.bottom), label + ' overlaps the arrival copy');
  return bounds;
}

async function open(viewport, options = {}) {
  const page = await browser.newPage({ viewport, ...options });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.addInitScript(() => {
    window.observatoryDraws = 0;
    const prototype = WebGL2RenderingContext.prototype;
    const draw = prototype.drawElements;
    prototype.drawElements = function (...args) {
      window.observatoryDraws++;
      return draw.apply(this, args);
    };
  });
  await page.goto(url);
  return { page, errors };
}

async function waitForModel(page) {
  await page.locator(ready).waitFor({ timeout: 45000 });
  await page.getByText('LIVE 3D', { exact: true }).waitFor();
}

async function frameTiming(page) {
  return page.evaluate(() => new Promise((resolve, reject) => {
    const intervals = [];
    const deadline = performance.now() + 12000;
    let previous;
    let draws = window.observatoryDraws;
    function sample(now) {
      if (now > deadline) {
        reject(new Error('Timed out waiting for WebGL draws'));
        return;
      }
      if (window.observatoryDraws !== draws) {
        if (previous !== undefined) intervals.push(now - previous);
        previous = now;
        draws = window.observatoryDraws;
      }
      if (intervals.length < 65) requestAnimationFrame(sample);
      else {
        const sorted = [...intervals].sort((a, b) => a - b);
        resolve({
          medianFrameMs: Math.round(sorted[32] * 10) / 10,
          p95FrameMs: Math.round(sorted[61] * 10) / 10,
          averageFps: Math.round(65000 / intervals.reduce((sum, interval) => sum + interval, 0)),
        });
      }
    }
    requestAnimationFrame(sample);
  }));
}

try {
  if (saveArtifacts) await fs.mkdir(output, { recursive: true });
  for (const [name, viewport, touch] of [
    ['desktop', { width: 1440, height: 900 }, false],
    ['tablet-768x1024', { width: 768, height: 1024 }, true],
    ['tablet-820x1180', { width: 820, height: 1180 }, true],
    ['tablet-1024x768', { width: 1024, height: 768 }, true],
    ['tablet-1024x1366', { width: 1024, height: 1366 }, true],
    ['desktop-1280x800', { width: 1280, height: 800 }, false],
    ['mobile', { width: 390, height: 844 }, true],
  ]) {
    const { page, errors } = await open(viewport, { hasTouch: touch, isMobile: name === 'mobile' });
    await waitForModel(page);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), viewport.width);
    const loading = await page.evaluate(() => {
      const glb = performance.getEntriesByType('resource').find(entry => entry.name.endsWith('/brain.glb'));
      const canvas = document.querySelector('canvas[data-model-ready]');
      const ready = performance.getEntriesByName('observatory-model-ready').at(-1);
      return { readyMs: Math.round(ready.startTime), glbMs: Math.round(glb.duration), glbBytes: glb.decodedBodySize,
        backingScale: Math.round(canvas.width / canvas.clientWidth * 100) / 100 };
    });
    metrics[name] = { ...loading, ...await frameTiming(page) };
    await capture(page, name === 'tablet-820x1180' ? 'tablet-arrival' : name + '-arrival');
    const neural = page.locator('.neural-field');
    assert.equal(await neural.getAttribute('data-neural-mode'), touch ? 'static' : 'interactive');
    const canvasForFraming = page.locator(ready);
    const defaultBounds = await assertFraming(page, canvasForFraming, name + ' default');
    await page.waitForTimeout(350);
    await assertFraming(page, canvasForFraming, name + ' idle');
    if (touch) {
      const targets = await page.getByRole('group', { name: 'Camera controls' }).getByRole('button').evaluateAll(buttons =>
        buttons.map(button => ({ width: button.offsetWidth, height: button.offsetHeight })));
      assert.ok(targets.length > 0 && targets.every(target => target.width >= 44 && target.height >= 44), name + ' has undersized controls');
    }
    if (name.startsWith('tablet-')) {
      await page.getByRole('button', { name: 'Pause idle and scroll motion' }).tap();
      await page.getByRole('button', { name: 'Focus brain' }).tap();
      await page.waitForTimeout(1150);
      const focusBounds = await silhouette(page, canvasForFraming);
      assert.ok(focusBounds.right - focusBounds.left > defaultBounds.right - defaultBounds.left, name + ' touch focus should zoom');
      await page.getByRole('button', { name: 'Reset camera' }).tap();
      await page.waitForTimeout(1150);
      for (let quarter = 0; quarter < 3; quarter++) {
        for (let step = 0; step < 7; step++) await page.getByRole('button', { name: 'Orbit right' }).tap();
        await page.waitForTimeout(1150);
        await assertFraming(page, canvasForFraming, name + ' orbit quarter ' + (quarter + 1));
      }
      if (viewport.width === 820) {
        await page.setViewportSize({ width: 1024, height: 768 });
        await page.waitForTimeout(500);
        await assertFraming(page, canvasForFraming, name + ' rotated to landscape');
        await page.setViewportSize(viewport);
        await page.waitForTimeout(500);
        await assertFraming(page, canvasForFraming, name + ' rotated back to portrait');
      }
    }
    if (name === 'desktop') {
      await capture(page, 'desktop-dormant');
      const box = await neural.boundingBox();
      const x = box.width * .16;
      const y = box.y + box.height * .09;
      const dormant = await neural.evaluate(element => element.toDataURL());
      await page.mouse.move(x, y);
      await page.waitForFunction(() => Number(document.querySelector('.neural-field').dataset.pulses) > 0);
      assert.notEqual(await neural.evaluate(element => element.toDataURL()), dormant);
      const activated = await neural.evaluate(element => element.toDataURL());
      await page.waitForTimeout(160);
      assert.notEqual(await neural.evaluate(element => element.toDataURL()), activated);
      metrics.desktopActiveNeural = await frameTiming(page);
      await capture(page, 'desktop-awakening');
      // Compare camera frames against a fixed backdrop.
      const fixedBackdrop = await page.addStyleTag({ content: '.neural-field, body::before { visibility: hidden !important; }' });
      const canvas = page.locator(ready);
      const stage = page.getByRole('group', { name: 'Interactive brain model' });
      const screenshot = () => canvas.screenshot();
      await page.getByRole('button', { name: 'Pause idle and scroll motion' }).click();
      await page.waitForTimeout(350);
      const atRest = await screenshot();
      const pausedDraws = await page.evaluate(() => window.observatoryDraws);
      await page.waitForTimeout(200);
      assert.equal(await page.evaluate(() => window.observatoryDraws), pausedDraws, 'Paused camera stops submitting frames.');
      await stage.focus();
      await stage.press('ArrowLeft');
      await page.waitForTimeout(900);
      assert.ok(!atRest.equals(await screenshot()), 'Keyboard orbit moves camera.');
      await page.getByRole('button', { name: 'Reset camera' }).click();
      await page.waitForTimeout(1250);
      const reset = await screenshot();
      const resetDraws = await page.evaluate(() => window.observatoryDraws);
      await page.waitForTimeout(150);
      assert.equal(await page.evaluate(() => window.observatoryDraws), resetDraws, 'Reset settles.');
      const bounds = await canvas.boundingBox();
      await page.mouse.click(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
      await page.waitForTimeout(900);
      assert.ok(!reset.equals(await screenshot()), 'Clicking the brain focuses the camera.');
      await fixedBackdrop.evaluate(element => element.remove());
      await capture(page, 'desktop-cortex-closeup');
      await page.getByRole('button', { name: 'Fullscreen', exact: true }).click();
      await page.waitForFunction(() => Boolean(document.fullscreenElement));
      await page.getByRole('button', { name: 'Exit fullscreen' }).click();
      await page.waitForFunction(() => !document.fullscreenElement);
      await page.getByRole('button', { name: 'Reset camera' }).click();
      await page.getByRole('button', { name: 'Pause idle and scroll motion' }).click();
      await page.mouse.move(360, 390);
      await page.waitForFunction(() => document.documentElement.style.getPropertyValue('--light-opacity') === '1');
      await page.getByRole('link', { name: 'Enter the workspace' }).click();
      assert.equal(new URL(page.url()).hash, '#workspace');
      await page.waitForTimeout(180);
      assert.ok(await page.getByRole('heading', { name: 'MRI analysis workspace.' }).isVisible());
      await page.waitForFunction(() => document.querySelector('.neural-field').dataset.pulses === '0');
      await page.evaluate(() => scrollTo(0, 0));
      await page.mouse.move(2, box.y + 20);
      await page.mouse.click(2, box.y + 20);
      assert.equal(await page.evaluate(() => scrollY), 0);
    }
    if (name === 'desktop' || name === 'mobile') {
      for (const chapter of ['discovery', 'intelligence', 'workspace']) {
        await page.locator('#' + chapter).evaluate(element => element.scrollIntoView({ block: 'center' }));
        await page.waitForTimeout(500);
        await capture(page, name + '-' + chapter);
      }
      const comparison = page.getByRole('slider');
      await comparison.focus();
      await comparison.press('ArrowRight');
      assert.equal(await comparison.inputValue(), '53');
      assert.match(await page.locator('#intelligence .slice-overlay').getAttribute('style'), /53%/);
      await page.locator('#workspace-preview').evaluate(element => element.scrollIntoView({ block: 'center' }));
      await capture(page, name + '-workspace-preview');
    }
    assert.deepEqual(errors, []);
    await page.close();
  }

  const { page: failure } = await open({ width: 1000, height: 800 });
  await failure.route('**/anatomy/brain.glb', route => route.abort());
  await failure.reload();
  await failure.getByText('STATIC', { exact: true }).waitFor();
  assert.equal(await failure.getByRole('button', { name: 'Focus brain' }).count(), 0);
  assert.ok(await failure.locator('.brain-poster').evaluate(image => image.complete && image.naturalWidth > 0));
  await failure.close();

  const { page: reduced } = await open({ width: 1100, height: 850 }, { reducedMotion: 'reduce', deviceScaleFactor: 2 });
  await waitForModel(reduced);
  assert.equal(await reduced.locator('.neural-field').getAttribute('data-neural-mode'), 'static');
  const reducedCanvas = reduced.locator(ready);
  const still = await reducedCanvas.screenshot();
  await reduced.waitForTimeout(300);
  assert.ok(still.equals(await reducedCanvas.screenshot()), 'Reduced motion disables idle animation.');
  await reduced.mouse.move(300, 350);
  assert.equal(await reduced.evaluate(() => document.documentElement.style.getPropertyValue('--light-opacity')), '');
  await reduced.close();

  const { page: slow } = await open({ width: 1100, height: 850 }, { deviceScaleFactor: 2 });
  const cdp = await slow.context().newCDPSession(slow);
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  await slow.reload();
  await waitForModel(slow);
  metrics.cpuThrottled4x = await frameTiming(slow);
  metrics.cpuThrottled4x.backingScale = await slow.locator(ready).evaluate(canvas => Math.round(canvas.width / canvas.clientWidth * 100) / 100);
  await slow.close();

  if (saveArtifacts && !tabletCaptures) {
    await fs.writeFile(new URL('measurements.json', output), JSON.stringify(metrics, null, 2) + '\n');
  }
  console.log(JSON.stringify(metrics, null, 2));
} finally {
  await browser.close();
}
