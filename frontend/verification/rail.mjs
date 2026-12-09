import assert from 'node:assert/strict';
import { saveCapture, startCapture } from './browser-capture.mjs';
import { chromium, devices } from 'playwright-core';

const base = process.env.OBSERVATORY_URL ?? 'http://127.0.0.1:4173';
const browser = await chromium.launch({
  executablePath: process.env.OBSERVATORY_CHROME,
  channel: process.env.OBSERVATORY_CHROME ? undefined : 'chrome',
});
const recording = process.argv.includes('--record');

async function noOverflow(page) {
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
}

async function indicatorAligned(page, selector, target, axis) {
  await page.waitForFunction(({ selector, target, axis }) => {
    const rectangle = document.querySelector(selector).getBoundingClientRect();
    const destination = document.querySelector(target).getBoundingClientRect();
    return Math.abs(rectangle[axis] - destination[axis]) < 1;
  }, { selector, target, axis });
}


try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  await page.goto(base + '/workspace');
  const stopDesktop = recording ? await startCapture(page) : null;
  const nav = page.locator('.app-nav');
  const research = nav.getByRole('link', { name: 'Research Lab' });
  const viewer = page.getByRole('region', { name: 'MRI image viewer' });
  const viewerNode = await viewer.elementHandle();
  const width = (await viewer.boundingBox()).width;
  const toggle = page.locator('.rail-toggle');
  await indicatorAligned(page, '.app-nav .rail-indicator', '.app-nav [aria-current="page"]', 'top');
  await research.hover({ position: { x: 14, y: 12 } });
  const lightPosition = () => research.evaluate(node => node.style.getPropertyValue('--rail-light-x'));
  assert.equal(await lightPosition(), '14px');
  const bounds = await research.boundingBox();
  await page.mouse.move(bounds.x + 115, bounds.y + 25, { steps: 12 });
  assert.equal(await lightPosition(), '115px');
  assert.equal(await research.getAttribute('data-lit'), '');
  const iconScale = () => research.locator('svg').evaluate(el => new DOMMatrix(getComputedStyle(el).transform).a);
  await page.waitForTimeout(200);
  assert.ok(await iconScale() > 1.05);
  await page.mouse.down();
  await page.waitForTimeout(90);
  assert.ok(await iconScale() < .96);
  await page.mouse.move(bounds.x + bounds.width + 40, bounds.y);
  await page.mouse.up();
  assert.equal(await research.getAttribute('data-lit'), null);
  await page.waitForFunction(() => getComputedStyle(document.querySelector('.app-nav a[href="/research"]'), '::before').opacity === '0');
  const mark = page.locator('.rail-brand-anchor');
  const originalMark = await mark.boundingBox();
  await mark.hover();
  await page.waitForFunction(() =>
    new DOMMatrix(getComputedStyle(document.querySelector('.rail-brand-art')).transform).a > 1.22);
  assert.deepEqual(await mark.boundingBox(), originalMark);
  await page.mouse.move(400, 55);
  await page.waitForFunction(() =>
    new DOMMatrix(getComputedStyle(document.querySelector('.rail-brand-art')).transform).a === 1);

  await toggle.evaluate(button => {
    window.railResizeSamples = new Promise(resolve => button.addEventListener('click', () => {
      const samples = [];
      const deadline = performance.now() + 350;
      function capture() {
        samples.push({
          width: document.querySelector('.mri-instrument').getBoundingClientRect().width,
          overflow: document.documentElement.scrollWidth > innerWidth,
        });
        if (performance.now() < deadline) requestAnimationFrame(capture);
        else resolve(samples);
      }
      requestAnimationFrame(capture);
    }, { once: true }));
  });
  await toggle.focus();
  await page.keyboard.press('Enter');
  assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
  assert.equal(await page.getByRole('button', { name: 'Expand sidebar' }).evaluate(el => el === document.activeElement), true);
  const resizeSamples = await page.evaluate(() => window.railResizeSamples);
  assert.ok(resizeSamples.some(sample => sample.width > width + 4 && sample.width < width + 80));
  assert.ok(resizeSamples.every(sample => !sample.overflow));
  assert.ok((await viewer.boundingBox()).width > width + 80);
  await research.focus();
  const tooltip = research.locator('.rail-tooltip');
  await tooltip.waitFor({ state: 'visible' });
  await page.waitForFunction(() =>
    getComputedStyle(document.querySelector('.app-nav a:focus-visible .rail-tooltip')).opacity === '1');
  const tooltipBox = await tooltip.boundingBox();
  assert.ok(tooltipBox.x > 72 && tooltipBox.x + tooltipBox.width < 1280 && tooltipBox.y > 0);
  await page.evaluate(() => {
    document.querySelector('.app-nav .rail-indicator').addEventListener('transitionrun', event => {
      if (event.propertyName === 'transform') event.target.dataset.sliding = '';
    });
  });
  await page.keyboard.press('Enter');
  await page.getByRole('heading', { name: 'Research Lab', level: 1 }).waitFor();
  await page.locator('.app-nav .rail-indicator[data-sliding]').waitFor();
  await indicatorAligned(page, '.app-nav .rail-indicator', '.app-nav [aria-current="page"]', 'top');
  await page.goBack();
  await viewer.waitFor();
  assert.ok(await viewer.evaluate((node, original) => node === original, viewerNode));
  await page.goForward();
  await indicatorAligned(page, '.app-nav .rail-indicator', '.app-nav [aria-current="page"]', 'top');
  await page.getByRole('button', { name: 'Expand sidebar' }).click();
  await page.setViewportSize({ width: 768, height: 1024 });
  await noOverflow(page);
  await indicatorAligned(page, '.app-nav .rail-indicator', '.app-nav [aria-current="page"]', 'top');
  await page.goto(base + '/missing/deep-link');
  assert.equal(await nav.locator('.rail-indicator').getAttribute('data-active'), 'false');
  const desktopFrames = stopDesktop ? await stopDesktop() : [];

  const mobile = await browser.newPage({ ...devices['Pixel 7'] });
  await mobile.goto(base + '/about');
  const stopMobile = recording ? await startCapture(mobile) : null;
  const more = mobile.getByRole('button', { name: 'More' });
  const menu = mobile.locator('.mobile-menu');
  await indicatorAligned(mobile, '.mobile-rail .rail-indicator', '.mobile-more', 'left');
  await more.tap();
  await menu.waitFor({ state: 'visible' });
  assert.equal(await menu.getAttribute('inert'), null);
  await mobile.keyboard.press('Escape');
  assert.equal(await more.getAttribute('aria-expanded'), 'false');
  assert.equal(await more.evaluate(el => el === document.activeElement), true);
  assert.notEqual(await menu.getAttribute('inert'), null);
  await menu.waitFor({ state: 'hidden' });
  await more.tap();
  await menu.getByRole('link', { name: 'Research Lab' }).tap();
  await mobile.getByRole('heading', { name: 'Research Lab', level: 1 }).waitFor();
  await menu.waitFor({ state: 'hidden' });
  const workspace = mobile.getByRole('link', { name: 'Workspace', exact: true });
  await workspace.tap();
  assert.equal(await workspace.getAttribute('data-lit'), null);
  await indicatorAligned(mobile, '.mobile-rail .rail-indicator', '.mobile-rail [aria-current="page"]', 'left');
  await noOverflow(mobile);
  await mobile.setViewportSize({ width: 320, height: 568 });
  await noOverflow(mobile);
  if (stopMobile) await saveCapture(browser, [...desktopFrames, ...await stopMobile()], new URL('../../outputs/fe-002r/neural-rail.webm', import.meta.url));

  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto(base + '/workspace');
  await research.hover();
  assert.equal(await research.getAttribute('data-lit'), null);
  assert.equal(await iconScale(), 1);
  await page.getByRole('button', { name: 'Collapse sidebar' }).click();
  assert.equal(await page.locator('.app-shell').evaluate(el => getComputedStyle(el).transitionDuration), '0s');
  await research.click();
  assert.equal(await page.locator('.app-route-content').evaluate(el => el.getAnimations().length), 0);
  await noOverflow(page);
  console.log('Passed Neural Rail desktop, tablet, touch, history, workspace identity, and reduced-motion checks.');
} finally {
  await browser.close();
}
