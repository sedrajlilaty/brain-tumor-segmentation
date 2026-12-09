import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  channel: process.env.OBSERVATORY_CHROME ? undefined : 'chrome',
  executablePath: process.env.OBSERVATORY_CHROME,
  args: ['--enable-unsafe-swiftshader'],
});
const base = process.env.OBSERVATORY_URL ?? 'http://127.0.0.1:4173';
const page = await browser.newPage({ viewport: { width: 1280, height: 820 } });
const cdp = await page.context().newCDPSession(page);
const frames = [];
try {
  await page.goto(base);
  await page.getByText('LIVE 3D', { exact: true }).waitFor({ timeout: 45000 });
  cdp.on('Page.screencastFrame', frame => {
    frames.push({ image: frame.data, time: frame.metadata.timestamp });
    void cdp.send('Page.screencastFrameAck', { sessionId: frame.sessionId }).catch(() => {});
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 83, maxWidth: 1280, maxHeight: 820 });
  const field = await page.locator('.neural-field').boundingBox();
  assert.ok(field);
  await page.mouse.move(50, 250);
  await page.mouse.move(field.width * .16, field.y + field.height * .09, { steps: 28 });
  await page.waitForFunction(() => Number(document.querySelector('.neural-field').dataset.pulses) > 0);
  await page.waitForTimeout(500);
  const canvas = page.locator('canvas[data-model-ready="true"]');
  const bounds = await canvas.boundingBox();
  assert.ok(bounds);
  const x = bounds.x + bounds.width / 2;
  const y = bounds.y + bounds.height / 2;
  await page.mouse.move(x, y, { steps: 32 });
  await page.mouse.down();
  await page.mouse.move(x + 106, y - 12, { steps: 30 });
  await page.mouse.up();
  await page.waitForTimeout(280);
  await page.mouse.click(x, y);
  await page.waitForTimeout(1000);
  await page.getByRole('button', { name: 'Reset camera' }).click();
  await page.waitForTimeout(700);
  for (let step = 0; step < 12; step++) {
    await page.mouse.wheel(0, 61);
    await page.waitForTimeout(75);
  }
  await page.waitForTimeout(420);
  await page.setViewportSize({ width: 390, height: 820 });
  await page.evaluate(() => scrollTo(0, 0));
  await page.waitForTimeout(1000);
  await page.evaluate(() => document.querySelector('.viewer').scrollIntoView({ block: 'center' }));
  await page.waitForTimeout(850);
  await cdp.send('Page.stopScreencast');
  assert.ok(frames.length >= 20, 'Expected enough frames to record the interactions.');

  const encoder = await browser.newPage();
  const video = await encoder.evaluate(async frames => {
    const width = 1280;
    const height = 820;
    const canvas = Object.assign(document.createElement('canvas'), { width, height });
    const context = canvas.getContext('2d');
    const recorder = new MediaRecorder(canvas.captureStream(30), { mimeType: 'video/webm;codecs=vp8', videoBitsPerSecond: 2_200_000 });
    const parts = [];
    const finished = new Promise(resolve => {
      recorder.ondataavailable = event => parts.push(event.data);
      recorder.onstop = () => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(',')[1]);
        reader.readAsDataURL(new Blob(parts, { type: 'video/webm' }));
      };
    });
    recorder.start();
    for (let index = 0; index < frames.length; index++) {
      const frame = frames[index];
      const image = new Image();
      image.src = 'data:image/jpeg;base64,' + frame.image;
      await image.decode();
      const scale = Math.min(width / image.width, height / image.height);
      context.fillStyle = '#101411';
      context.fillRect(0, 0, width, height);
      context.drawImage(image, (width - image.width * scale) / 2, (height - image.height * scale) / 2, image.width * scale, image.height * scale);
      const duration = (frames[index + 1]?.time - frame.time) * 1000;
      await new Promise(resolve => setTimeout(resolve, Math.min(1000, Math.max(25, duration || 100))));
    }
    recorder.stop();
    return finished;
  }, frames);
  await fs.mkdir(new URL('fe-000r/', import.meta.url), { recursive: true });
  const path = new URL('fe-000r/observatory.webm', import.meta.url);
  await fs.writeFile(path, Buffer.from(video, 'base64'));
  console.log('Recorded', frames.length, 'frames.');
} finally {
  await browser.close();
}
