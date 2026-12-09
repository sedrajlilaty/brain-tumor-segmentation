import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { chromium, devices } from 'playwright-core';

const online = process.env.OBSERVATORY_URL ?? 'http://127.0.0.1:4173';
const unconfigured = process.env.OBSERVATORY_NO_MODEL_URL ?? 'http://127.0.0.1:4174';
const offline = process.env.OBSERVATORY_OFFLINE_URL ?? 'http://127.0.0.1:4175';
const artifacts = new URL('./fe-001/', import.meta.url);
const browser = await chromium.launch({
  executablePath: process.env.OBSERVATORY_CHROME,
  channel: process.env.OBSERVATORY_CHROME ? undefined : 'chrome',
  args: ['--enable-unsafe-swiftshader'],
});
const routes = [
  ['/', 'The Neural Observatory.'],
  ['/workspace', 'MRI Analysis'],
  ['/anatomy', 'Anatomy Explorer'],
  ['/models', 'Model Intelligence'],
  ['/research', 'Research Lab'],
  ['/about', 'About NeuroVision'],
  ['/missing/deep-link', 'Page not found'],
];

async function heading(page, name) {
  await page.getByRole('heading', { name, exact: true, level: 1 }).waitFor();
}

async function status(page, label) {
  await page.getByRole('status').filter({ hasText: label }).waitFor();
}

async function checkOverflow(page) {
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    'Horizontal overflow at ' + page.url());
}

async function checkRoutes(page) {
  for (const [route, title] of routes) {
    assert.equal((await page.goto(online + route)).status(), 200);
    await heading(page, title);
    await checkOverflow(page);
    await page.reload();
    await heading(page, title);
    await checkOverflow(page);
  }
}

try {
  const desktop = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await checkRoutes(desktop);
  await desktop.getByRole('link', { name: 'Return to the Observatory' }).click();
  await heading(desktop, 'The Neural Observatory.');
  await desktop.getByRole('link', { name: 'Workspace', exact: true }).click();
  await heading(desktop, 'MRI Analysis');
  const nav = desktop.getByRole('navigation', { name: 'Application navigation' });
  assert.equal(await nav.getByRole('link', { name: 'Workspace' }).getAttribute('aria-current'), 'page');
  assert.equal(await desktop.evaluate(() => document.activeElement.id), 'app-content');
  await status(desktop, 'Backend connected');
  await status(desktop, 'Model ready');
  await desktop.getByRole('heading', { name: 'Load an MRI slice' }).waitFor();
  await desktop.getByText('baseline_resnet18_v1').waitFor();
  assert.equal(await desktop.locator('.neural-field').count(), 0);

  await nav.getByRole('link', { name: 'Model Intelligence' }).focus();
  await desktop.keyboard.press('Enter');
  await heading(desktop, 'Model Intelligence');
  const models = await desktop.request.get(online + '/api/v1/models');
  assert.equal(models.status(), 200);
  const [baseline] = await models.json();
  assert.equal(baseline.version, 'baseline_resnet18_v1');
  assert.equal(baseline.status, 'ready');
  await desktop.getByRole('heading', { name: baseline.display_name }).waitFor();
  await desktop.getByText('Technical specifications', { exact: true }).click();
  await desktop.getByText(baseline.input_contract.channel_order.join(' / ')).waitFor();
  await desktop.goBack();
  await heading(desktop, 'MRI Analysis');
  await desktop.goForward();
  await heading(desktop, 'Model Intelligence');

  await desktop.goto(online + '/workspace');
  await desktop.keyboard.press('Tab');
  assert.equal(await desktop.evaluate(() => document.activeElement.textContent), 'Skip to content');
  await desktop.keyboard.press('Enter');
  assert.equal(await desktop.evaluate(() => document.activeElement.id), 'app-content');
  const refresh = desktop.getByRole('button', { name: 'Refresh status' });
  await desktop.locator('.app-service button[aria-disabled="false"]').filter({ visible: true }).waitFor();
  await refresh.focus();
  const refreshed = desktop.waitForResponse(response => response.url().endsWith('/api/v1/health'));
  await desktop.keyboard.press('Enter');
  assert.equal((await refreshed).status(), 200);
  await status(desktop, 'Model ready');

  const mobile = await browser.newPage({ ...devices['Pixel 7'] });
  await checkRoutes(mobile);
  await mobile.getByRole('navigation', { name: 'Application navigation' }).getByRole('link', { name: 'Workspace' }).tap();
  await heading(mobile, 'MRI Analysis');
  await status(mobile, 'Model ready');
  await checkOverflow(mobile);

  if (!process.argv.includes('--no-artifacts')) {
    await fs.mkdir(artifacts, { recursive: true });
    for (const [profile, page] of [['desktop', desktop], ['mobile', mobile]]) {
      await page.goto(online + '/workspace');
      await page.getByText('baseline_resnet18_v1').waitFor();
      await page.screenshot({ path: fileURLToPath(new URL(profile + '-workspace.png', artifacts)), fullPage: true });
      await page.goto(online + '/about');
      await status(page, 'Model ready');
      await page.screenshot({ path: fileURLToPath(new URL(profile + '-shell.png', artifacts)), fullPage: true });
    }
  }
  await desktop.close();
  await mobile.close();

  const failures = await browser.newPage();
  await failures.goto(unconfigured + '/models');
  await status(failures, 'Backend connected');
  await status(failures, 'Model unavailable');
  await failures.getByText('Unavailable in registry').waitFor();
  assert.equal((await failures.request.get(unconfigured + '/api/v1/ready')).status(), 503);
  await failures.goto(offline + '/workspace');
  await status(failures, 'Backend unreachable');
  await status(failures, 'Model readiness unknown');
  await failures.goto(offline);
  await heading(failures, 'The Neural Observatory.');
  await failures.goto(offline + '/anatomy/');
  await heading(failures, 'Anatomy Explorer');
  await failures.locator('canvas[data-model-ready="true"]').waitFor();
  await failures.getByRole('button', { name: 'Orbit right' }).click();
  await failures.getByRole('button', { name: 'Reset camera' }).click();
  await checkOverflow(failures);
  await failures.close();

  // Interception is limited to failure-state tests. Successful requests use live FastAPI.
  const malformed = await browser.newPage();
  await malformed.route('**/api/v1/health', route => route.fulfill({ contentType: 'text/html', body: '<html>SPA fallback</html>' }));
  await malformed.goto(online + '/models');
  await status(malformed, 'Unexpected API response');
  await malformed.getByRole('heading', { name: 'Model registry unavailable' }).waitFor();
  await malformed.unroute('**/api/v1/health');
  await malformed.route('**/api/v1/ready', route => route.fulfill({ status: 503, json: { status: 'ready' } }));
  await malformed.route('**/api/v1/models', route => route.fulfill({ json: [{ status: 'ready' }] }));
  await malformed.reload();
  await status(malformed, 'Backend connected');
  await status(malformed, 'Unexpected readiness response');
  await malformed.getByRole('heading', { name: 'Model registry unavailable' }).waitFor();
  await malformed.close();

  const stalled = await browser.newPage();
  await stalled.route('**/api/v1/health', () => {});
  await stalled.goto(online + '/workspace');
  await status(stalled, 'Connecting to backend');
  const stalledRequest = stalled.waitForEvent('requestfailed', { predicate: req => req.url().endsWith('/api/v1/health') });
  await stalled.getByRole('link', { name: 'NeuroVision home' }).click();
  await heading(stalled, 'The Neural Observatory.');
  assert.match((await stalledRequest).failure().errorText, /ERR_ABORTED/);
  await stalled.goto(online + '/workspace');
  await status(stalled, 'Connecting to backend');
  await status(stalled, 'Backend unreachable');
  await stalled.close();
  console.log('Passed routing, responsive and keyboard navigation, live backend states, malformed responses, cancellation, and timeout.');
} finally {
  await browser.close();
}
