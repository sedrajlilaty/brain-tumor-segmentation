import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import http from 'node:http';
import { fileURLToPath } from 'node:url';
import { chromium, devices } from 'playwright-core';

const online = process.env.OBSERVATORY_URL ?? 'http://127.0.0.1:5173';
const noModel = process.env.OBSERVATORY_NO_MODEL_URL ?? 'http://127.0.0.1:5174';
const backend = process.env.NEUROVISION_TEST_BACKEND ?? 'http://127.0.0.1:8000';
const fixtures = new URL('../../outputs/fe-002/', import.meta.url);
const output = new URL('../../outputs/fe-002r/workflow/', import.meta.url);
await fs.mkdir(output, { recursive: true });
const positive = await fs.readFile(new URL('synthetic-positive.tiff', fixtures));
const empty = await fs.readFile(new URL('synthetic-empty.tiff', fixtures));
const browser = await chromium.launch({
  executablePath: process.env.OBSERVATORY_CHROME,
  channel: process.env.OBSERVATORY_CHROME ? undefined : 'chrome',
  args: ['--enable-unsafe-swiftshader'],
});

const profiles = [
  ['desktop', { viewport: { width: 1440, height: 1000 } }],
  ['tablet', { ...devices['iPad (gen 7)'] }],
  ['mobile', { ...devices['Pixel 7'] }],
];
const picker = page => page.locator('input[type=file]');
const analyze = page => page.getByRole('button', { name: 'Analyze', exact: true });
const inspector = page => page.getByRole('button', { name: 'Inspector' });
const status = (page, label) => page.getByRole('status').filter({ hasText: label }).waitFor();
const choose = (page, buffer, name) => picker(page).setInputFiles({ name, mimeType: 'image/tiff', buffer });
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

async function capture(page, profile, state) {
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), profile + ' ' + state);
  await page.screenshot({ path: fileURLToPath(new URL(profile + '-' + state + '.png', output)), fullPage: true });
}

async function load(page, buffer, name) {
  await choose(page, buffer, name);
  await status(page, 'TIFF structure validated');
}

async function prediction(page, expectPositive) {
  const response = page.waitForResponse(reply => reply.url().endsWith('/segmentation/predict'));
  await analyze(page).click();
  const reply = await response;
  assert.equal(reply.status(), 200);
  const result = await reply.json();
  assert.equal(result.quantitative_analysis.positive_pixels > 0, expectPositive);
  await status(page, 'Analysis complete');
  assert.equal(await page.locator('meter').getAttribute('value'), String(result.quantitative_analysis.positive_area_percentage));
  return result;
}

async function record(page) {
  const session = await page.context().newCDPSession(page);
  const frames = [];
  session.on('Page.screencastFrame', frame => {
    frames.push({ data: frame.data, time: frame.metadata.timestamp });
    void session.send('Page.screencastFrameAck', { sessionId: frame.sessionId }).catch(() => {});
  });
  await session.send('Page.startScreencast', { format: 'jpeg', quality: 85, maxWidth: 1280, maxHeight: 900 });
  return async () => {
    await session.send('Page.stopScreencast');
    assert.ok(frames.length > 8);
    const encoder = await browser.newPage();
    const base64 = await encoder.evaluate(async frames => {
      const canvas = Object.assign(document.createElement('canvas'), { width: 1280, height: 900 });
      const ctx = canvas.getContext('2d');
      const recorder = new MediaRecorder(canvas.captureStream(30), { mimeType: 'video/webm;codecs=vp8' });
      const chunks = [];
      const video = new Promise(resolve => {
        recorder.ondataavailable = event => chunks.push(event.data);
        recorder.onstop = () => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result.split(',')[1]);
          reader.readAsDataURL(new Blob(chunks, { type: recorder.mimeType }));
        };
      });
      recorder.start();
      for (const [index, frame] of frames.entries()) {
        const image = new Image();
        image.src = 'data:image/jpeg;base64,' + frame.data;
        await image.decode();
        const scale = Math.min(canvas.width / image.width, canvas.height / image.height);
        ctx.fillStyle = '#101411';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(image, (canvas.width - image.width * scale) / 2, (canvas.height - image.height * scale) / 2,
          image.width * scale, image.height * scale);
        const gap = ((frames[index + 1]?.time ?? frame.time + 1) - frame.time) * 1000;
        await new Promise(resolve => setTimeout(resolve, Math.min(1600, Math.max(16, gap))));
      }
      recorder.stop();
      return video;
    }, frames);
    await fs.writeFile(new URL('upload-to-analysis.webm', output), Buffer.from(base64, 'base64'));
    await encoder.close();
  };
}

try {
  for (const [profile, options] of profiles) {
    const page = await browser.newPage(options);
    page.setDefaultTimeout(15_000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(online + '/workspace');
    await status(page, 'Model ready');
    const stopRecording = profile === 'desktop' ? await record(page) : null;
    await capture(page, profile, 'empty');
    const dataTransfer = await page.evaluateHandle(bytes => {
      const dt = new DataTransfer();
      dt.items.add(new File([new Uint8Array(bytes)], 'synthetic-positive.tiff', { type: 'image/tiff' }));
      return dt;
    }, Array.from(positive));
    const instrument = page.getByRole('region', { name: 'MRI image viewer' });
    await instrument.dispatchEvent('dragenter', { dataTransfer });
    await page.getByRole('heading', { name: 'Drop TIFF to validate' }).waitFor();
    await capture(page, profile, 'drag-over');
    await instrument.dispatchEvent('drop', { dataTransfer });
    await status(page, 'TIFF structure validated');
    await capture(page, profile, 'validated');
    // Hold delivery briefly to capture the genuine pending state on fast CPUs.
    await page.route('**/segmentation/predict', async route => {
      await pause(1800);
      await route.continue();
    });
    const payloadPromise = prediction(page, true);
    await status(page, 'Running baseline segmentation');
    await capture(page, profile, 'running');
    const result = await payloadPromise;
    await page.unroute('**/segmentation/predict');
    await page.getByAltText('Predicted mask overlay on FLAIR').waitFor();
    await capture(page, profile, 'positive');
    assert.equal(await page.getByRole('button', { name: 'Overlay', exact: true }).getAttribute('aria-pressed'), 'true');
    for (const [mode, alt] of [['FLAIR', 'Original FLAIR'], ['Mask', 'Predicted binary mask'], ['Probability map', 'Grayscale sigmoid score map']]) {
      await page.getByRole('button', { name: mode, exact: true }).click();
      const image = page.getByAltText(alt);
      await image.waitFor();
      await image.evaluate(el => el.decode());
      assert.equal(await image.evaluate(el => el.naturalWidth), result.width);
    }
    await page.getByRole('button', { name: 'Overlay', exact: true }).click();
    await page.getByRole('button', { name: 'Compare original' }).click();
    await page.getByRole('slider', { name: 'Comparison split' }).fill('42');
    await page.getByRole('slider', { name: 'Overlay opacity' }).fill('75');
    await capture(page, profile, 'comparison');
    const viewport = page.getByRole('region', { name: /Image viewport/ });
    await viewport.focus();
    await page.keyboard.press('+');
    await page.keyboard.press('ArrowRight');
    assert.match(await page.locator('.mri-image-transform').getAttribute('style'), /translate\([1-9][\d.]*%, 0%\)/);
    await page.keyboard.press('Home');
    assert.match(await page.locator('.mri-image-transform').getAttribute('style'), /scale\(1\)/);
    if (profile === 'desktop') {
      await page.getByRole('button', { name: 'Fullscreen', exact: true }).click();
      await page.waitForFunction(() => Boolean(document.fullscreenElement));
      await page.getByRole('button', { name: 'Fullscreen', exact: true }).click();
      await page.waitForFunction(() => !document.fullscreenElement);
    }
    await page.locator('summary').filter({ hasText: 'Connected regions' }).click();
    assert.ok(await page.getByText(/^Centroid/).count());
    await page.getByRole('button', { name: /^Component 1 ·/ }).click();
    await page.locator('.mri-component-bounds').waitFor();
    await capture(page, profile, 'expanded');
    await page.getByText('Export PNG').click();
    for (const [name, key] of [['FLAIR', 'flair_image'], ['Mask', 'binary_mask'], ['Overlay', 'overlay_image'], ['Probability map', 'probability_map_visualization']]) {
      const saved = page.waitForEvent('download');
      await page.getByRole('link', { name, exact: true }).click();
      assert.deepEqual(await fs.readFile(await (await saved).path()), Buffer.from(result[key].data, 'base64'));
    }
    await page.getByRole('link', { name: 'FLAIR', exact: true }).press('Escape');
    assert.equal(await page.locator('.mri-export').getAttribute('open'), null);
    await inspector(page).click();
    assert.equal(await inspector(page).getAttribute('aria-expanded'), 'false');
    await page.waitForFunction(() => {
      const box = document.querySelector('.mri-inspector').getBoundingClientRect();
      return box.width < 2 || box.height < 2;
    });
    await capture(page, profile, 'collapsed');
    await page.getByRole('button', { name: 'Dual', exact: true }).click();
    assert.equal(await page.locator('.mri-image-window').count(), 2);
    await capture(page, profile, 'dual');
    await page.getByRole('button', { name: 'Quad', exact: true }).click();
    assert.equal(await page.locator('.mri-image-window').count(), 4);
    await capture(page, profile, 'quad');
    await page.getByRole('button', { name: 'Single', exact: true }).click();
    await inspector(page).click();
    if (stopRecording) await stopRecording();
    if (profile === 'desktop') {
      const rail = page.getByRole('navigation', { name: 'Application navigation' });
      await rail.getByRole('link', { name: 'Research Lab' }).click();
      await rail.getByRole('link', { name: 'Workspace', exact: true }).click();
      await status(page, 'Analysis complete');
      assert.equal(await page.getByRole('slider', { name: 'Comparison split' }).inputValue(), '42');
    }
    await page.getByRole('button', { name: 'New analysis' }).click();
    await load(page, empty, 'synthetic-empty.tiff');
    const blank = await prediction(page, false);
    assert.equal(blank.quantitative_analysis.connected_component_count, 0);
    await page.getByText('The predicted mask is empty at this threshold.').waitFor();
    await capture(page, profile, 'empty-mask');
    await page.getByRole('button', { name: 'New analysis' }).click();
    await choose(page, Buffer.from('invalid TIFF'), 'invalid.tiff');
    await page.getByRole('alert').waitFor();
    assert.equal(await analyze(page).getAttribute('aria-disabled'), 'true');
    await capture(page, profile, 'error');
    assert.deepEqual(errors, []);
    console.log(profile, 'synthetic positive pixels:', result.quantitative_analysis.positive_pixels, 'empty:', blank.quantitative_analysis.positive_pixels);
    await page.close();
  }

  const page = await browser.newPage({ reducedMotion: 'reduce' });
  await page.goto(online + '/workspace');
  assert.equal(await page.locator('.mri-scan').evaluate(el => getComputedStyle(el, '::after').animationName), 'none');
  await load(page, positive, 'synthetic-positive.tiff');

  // Hold an admitted upload open to exercise the real worker's capacity limit.
  const hold = http.request(new URL('/api/v1/segmentation/predict', backend), {
    method: 'POST', headers: { 'Content-Type': 'multipart/form-data; boundary=test', 'Content-Length': 2048 },
  });
  hold.on('error', () => {});
  hold.write('--test\r\n');
  try {
    await pause(250);
    await analyze(page).click();
    await page.getByRole('alert').filter({ hasText: /capacity exhausted.+Try again/i }).waitFor();
  } finally {
    hold.destroy();
  }

  let release;
  const gate = new Promise(resolve => { release = resolve; });
  const entered = new Promise(resolve => {
    void page.route('**/segmentation/predict', async route => {
      const response = await route.fetch();
      resolve();
      await gate;
      await route.fulfill({ response }).catch(() => {});
    });
  });
  await analyze(page).click();
  await entered;
  await page.getByRole('button', { name: 'Cancel', exact: true }).click();
  await status(page, 'Analysis cancelled');
  await load(page, empty, 'replacement.tiff');
  release();
  await page.unrouteAll({ behavior: 'wait' });
  assert.equal(await page.locator('meter').count(), 0);
  await prediction(page, false);

  // Optional private dataset paths supplied from the local manifest. No visual artifacts.
  const privatePaths = JSON.parse(process.env.NEUROVISION_PRIVATE_TEST_FILES ?? '[]');
  for (const [index, path] of privatePaths.entries()) {
    await page.getByRole('button', { name: 'New analysis' }).click();
    await load(page, await fs.readFile(path), `authorized-local-slice-${index + 1}.tiff`);
    const result = await prediction(page, index === 0);
    console.log('Local slice', index + 1, 'positive pixels:', result.quantitative_analysis.positive_pixels,
      'components:', result.quantitative_analysis.connected_component_count);
  }

  await page.goto(noModel + '/workspace');
  await status(page, 'Model unavailable');
  await load(page, positive, 'synthetic-positive.tiff');
  await analyze(page).click();
  await page.getByRole('alert').filter({ hasText: 'Baseline model unavailable' }).waitFor();
  console.log('Passed real capacity and unavailable responses, cancellation and stale-result protection, reduced motion, downloads and keyboard controls.');
} finally {
  await browser.close();
}
