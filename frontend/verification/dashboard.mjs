import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { chromium, devices } from 'playwright-core';
import { saveCapture, startCapture } from './browser-capture.mjs';

const online = process.env.OBSERVATORY_URL ?? 'http://127.0.0.1:4173';
const unavailable = process.env.OBSERVATORY_NO_MODEL_URL ?? 'http://127.0.0.1:4174';
const offline = process.env.OBSERVATORY_OFFLINE_URL ?? 'http://127.0.0.1:4175';
const dev = process.env.OBSERVATORY_DEV_URL ?? 'http://127.0.0.1:5173';
const output = new URL('../../outputs/fe-003ar/after/', import.meta.url);
const artifacts = !process.argv.includes('--no-artifacts');
const browser = await chromium.launch({
  executablePath: process.env.OBSERVATORY_CHROME,
  channel: process.env.OBSERVATORY_CHROME ? undefined : 'chrome',
});

const dashboard = page => page.locator('.command');
const modelStatus = page => page.getByRole('region', { name: 'System status' }).getByRole('status');
const bars = page => page.getByRole('group', { name: /^Daily runs/ }).getByRole('button');
const readout = (page, text) => page.locator('.command-readout').filter({ hasText: text }).waitFor();
const commandLink = page => page.getByRole('navigation', { name: 'Application navigation' })
  .getByRole('link', { name: 'Command Center', exact: true });

async function noOverflow(page) {
  const dimensions = await page.evaluate(() => {
    const main = document.getElementById('app-content');
    return { document: document.documentElement.scrollWidth - innerWidth, main: main.scrollWidth - main.clientWidth };
  });
  assert.ok(dimensions.document <= 0 && dimensions.main <= 0, JSON.stringify(dimensions));
}

async function openDashboard(page, url, expectedStatus) {
  assert.equal((await page.goto(url + '/dashboard')).status(), 200);
  await page.getByRole('heading', { level: 1, name: 'Research Command Center' }).waitFor();
  await dashboard(page).getByText('Synthetic research data', { exact: true }).waitFor();
  await dashboard(page).getByText('Fixed demo snapshot · Simulated activity only').waitFor();
  await modelStatus(page).filter({ hasText: expectedStatus }).waitFor();
  await noOverflow(page);
}

async function checkRepositoryStates() {
  const page = await browser.newPage();
  let attempts = 0;
  let releaseFirst;
  let releaseSecond;
  const first = new Promise(resolve => { releaseFirst = resolve; });
  const second = new Promise(resolve => { releaseSecond = resolve; });
  await page.exposeFunction('loadTestOverview', async () => {
    attempts += 1;
    if (attempts === 1) return first;
    if (attempts === 2) return second;
    return { participantCount: 0, caseCount: 0, analysis: [], cases: [], activity: [] };
  });
  await page.route('**/src/dashboard/repository.ts*', route => route.fulfill({
    contentType: 'text/javascript',
    body: `export const researchRepository = {
      async loadOverview(signal) {
        const result = await window.loadTestOverview();
        signal.throwIfAborted();
        if (result === false) throw new Error('Test failure');
        return result;
      }
    };`,
  }));
  await openDashboard(page, dev, 'Model ready');
  await dashboard(page).getByRole('status').filter({ hasText: 'Loading the synthetic research snapshot' }).waitFor();
  releaseFirst(false);
  await dashboard(page).getByRole('alert').filter({ hasText: 'could not be loaded' }).waitFor();
  await page.getByRole('button', { name: 'Retry overview' }).press('Enter');
  await dashboard(page).getByRole('status').filter({ hasText: 'Loading the synthetic research snapshot' }).waitFor();
  releaseSecond(null);
  await dashboard(page).getByRole('status').filter({ hasText: 'No research snapshot is available' }).waitFor();
  await page.getByRole('link', { name: 'Open MRI Workspace' }).click();
  await page.getByRole('heading', { level: 1, name: 'MRI Analysis' }).waitFor();
  await commandLink(page).click();
  for (const label of ['No simulated runs', 'No imaging cases', 'No research activity']) {
    await dashboard(page).getByText(label, { exact: false }).waitFor();
  }
  assert.equal(attempts, 3);
  await page.close();
}

try {
  if (artifacts) await fs.mkdir(output, { recursive: true });
  const profiles = [
    ...[[1280, 720], [1366, 768], [1440, 900], [1920, 1080]].map(([width, height]) =>
      [`desktop-${width}x${height}`, { viewport: { width, height } }]),
    ['tablet', devices['iPad (gen 7)']],
    ['mobile', devices['Pixel 7']],
    ['mobile-320', { ...devices['Pixel 7'], viewport: { width: 320, height: 568 } }],
  ];
  for (const [name, options] of profiles) {
    const page = await browser.newPage(options);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await openDashboard(page, online, 'Model ready');
    await modelStatus(page).getByText('Available', { exact: true }).waitFor();
    assert.equal(await bars(page).count(), 14);
    assert.deepEqual(await dashboard(page).locator('img').evaluateAll(images => images.map(image => [image.getAttribute('src'), image.alt])),
      Array.from({ length: 3 }, () => ['/illustrations/synthetic-slice.webp', 'Illustrative synthetic MRI']));
    await dashboard(page).getByText('Synthetic activity', { exact: true }).waitFor();
    await dashboard(page).getByText('Historical model evidence', { exact: true }).waitFor();
    await modelStatus(page).getByText(/TIFF.*uint8/i).waitFor();
    if (!options.isMobile) {
      for (const selector of ['.command-intro', '.command-overview', '.command-chart', '.command-system']) {
        const box = await dashboard(page).locator(selector).boundingBox();
        const footer = await page.locator('.app-footer').boundingBox();
        assert.ok(box.y + box.height <= footer.y, `${name}: ${selector} extends below the initial content viewport`);
      }
    }
    if (artifacts) {
      await page.screenshot({ path: fileURLToPath(new URL(name + '.png', output)), animations: 'disabled' });
      if (name === 'desktop-1440x900') {
        await dashboard(page).locator('.command-timeline li').last().scrollIntoViewIfNeeded();
        await dashboard(page).locator('.command-case-icon').first().evaluate(image => image.decode());
        await page.screenshot({ path: fileURLToPath(new URL('desktop-ledgers.png', output)), animations: 'disabled' });
      }
      if (name === 'mobile') {
        await page.screenshot({ path: fileURLToPath(new URL('mobile-full.png', output)), fullPage: true, animations: 'disabled' });
      }
    }
    if (options.isMobile && options.viewport.width <= 740) {
      await page.getByRole('button', { name: 'More', exact: true }).tap();
      assert.equal(await commandLink(page).getAttribute('aria-current'), 'page');
      await page.keyboard.press('Escape');
      await page.getByRole('button', { name: '7 days' }).tap();
      await bars(page).first().tap();
      await readout(page, /24 Nov\s*10 runs/);
    } else {
      assert.equal(await commandLink(page).getAttribute('aria-current'), 'page');
    }
    await noOverflow(page);
    assert.deepEqual(errors, []);
    await page.close();
  }

  const desktop = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await openDashboard(desktop, online, 'Model ready');
  const stop = artifacts ? await startCapture(desktop) : null;
  const holdFrame = () => artifacts ? new Promise(resolve => setTimeout(resolve, 750)) : Promise.resolve();
  await holdFrame();
  const plot = await dashboard(desktop).locator('.command-bars').boundingBox();
  await desktop.mouse.move(plot.x + plot.width * .85, plot.y + plot.height / 2);
  await desktop.mouse.move(plot.x + plot.width * .06, plot.y + plot.height / 2, { steps: 22 });
  await readout(desktop, /17 Nov\s*4 runs/);
  await holdFrame();
  assert.match(await dashboard(desktop).locator('.command-chart').evaluate(node => getComputedStyle(node).backgroundImage), /radial-gradient/);
  await desktop.getByRole('button', { name: '7 days' }).click();
  assert.equal(await bars(desktop).count(), 7);
  await desktop.keyboard.press('Tab');
  await desktop.keyboard.press('Tab');
  assert.equal(await bars(desktop).last().evaluate(node => node === document.activeElement), true);
  await desktop.keyboard.press('ArrowLeft');
  await readout(desktop, /29 Nov\s*6 runs/);
  await holdFrame();
  await desktop.keyboard.press('Home');
  await readout(desktop, /24 Nov\s*10 runs/);
  await holdFrame();
  await desktop.keyboard.press('End');
  await readout(desktop, /30 Nov\s*11 runs/);
  await desktop.getByRole('link', { name: 'Open MRI Workspace' }).click();
  await desktop.getByRole('heading', { level: 1, name: 'MRI Analysis' }).waitFor();
  if (stop) {
    await holdFrame();
    await saveCapture(browser, await stop(), new URL('command-center.webm', output));
  }

  const fixture = await fs.readFile(new URL('../../outputs/fe-002/synthetic-positive.tiff', import.meta.url));
  await desktop.locator('input[type=file]').setInputFiles({ name: 'synthetic-positive.tiff', mimeType: 'image/tiff', buffer: fixture });
  await desktop.getByRole('status').filter({ hasText: 'TIFF structure validated' }).waitFor();
  const predictFailures = [];
  desktop.on('requestfailed', request => {
    if (request.url().endsWith('/segmentation/predict')) predictFailures.push(request.failure()?.errorText);
  });
  const started = Date.now();
  const [prediction] = await Promise.all([
    desktop.waitForResponse(response => response.url().endsWith('/segmentation/predict')),
    desktop.getByRole('button', { name: 'Analyze', exact: true }).click(),
  ]).catch(error => {
    throw new Error(`Prediction response missing after ${Date.now() - started} ms. Browser failures: ${predictFailures.join(', ') || 'none reported'}.`, { cause: error });
  });
  assert.equal(prediction.status(), 200, `Live prediction at ${prediction.url()} returned ${prediction.status()}.`);
  console.log(`Dashboard prediction returned HTTP 200 in ${Date.now() - started} ms.`);
  await desktop.getByRole('status').filter({ hasText: 'Analysis complete' }).waitFor();
  const measured = await desktop.locator('meter').getAttribute('value');
  assert.ok(Number(measured) > 0);
  await commandLink(desktop).press('Enter');
  await dashboard(desktop).getByRole('heading', { name: 'Analysis activity' }).waitFor();
  assert.equal(await desktop.evaluate(() => document.activeElement.id), 'app-content');
  await desktop.getByRole('link', { name: 'Open MRI Workspace' }).click();
  assert.equal(await desktop.locator('meter').getAttribute('value'), measured);
  await desktop.getByText('synthetic-positive.tiff', { exact: true }).waitFor();
  await desktop.goBack();
  await dashboard(desktop).getByRole('heading', { name: 'Analysis activity' }).waitFor();

  for (const [shortcut, title] of [
    ['Inspect model evidence', 'Model Intelligence'],
    ['Explore teaching overlays', 'Research Lab'],
    ['Open anatomy reference', 'Anatomy Explorer'],
  ]) {
    await dashboard(desktop).getByRole('link', { name: shortcut }).click();
    await desktop.getByRole('heading', { level: 1, name: title }).waitFor();
    await desktop.goBack();
    await dashboard(desktop).getByRole('heading', { name: 'Analysis activity' }).waitFor();
  }

  await dashboard(desktop).getByRole('link', { name: /Model Intelligence/ }).click();
  await desktop.getByRole('heading', { level: 1, name: 'Model Intelligence' }).waitFor();

  await desktop.emulateMedia({ reducedMotion: 'reduce' });
  await openDashboard(desktop, online, 'Model ready');
  await bars(desktop).first().hover();
  assert.equal(await dashboard(desktop).locator('.command-chart').evaluate(node => getComputedStyle(node).backgroundImage), 'none');
  assert.equal(await dashboard(desktop).evaluate(node => node.getAnimations({ subtree: true }).length), 0);
  await desktop.getByRole('button', { name: 'Collapse sidebar' }).click();
  await noOverflow(desktop);
  await openDashboard(desktop, unavailable, 'Model unavailable');
  await modelStatus(desktop).getByText('Unavailable', { exact: true }).waitFor();
  await openDashboard(desktop, offline, 'Backend unreachable');
  await modelStatus(desktop).getByText('Model readiness unknown').waitFor();
  await modelStatus(desktop).getByText('Model registry unavailable.').waitFor();
  assert.equal(await bars(desktop).count(), 14);
  await desktop.close();

  await checkRepositoryStates();
  console.log('Passed dashboard viewport, overflow, live status, repository states, chart, keyboard, motion, routing and retained MRI analysis checks.');
} finally {
  await browser.close();
}
