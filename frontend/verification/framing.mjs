import assert from 'node:assert/strict';

export async function silhouette(page, canvas) {
  const image = (await canvas.screenshot({ style: `
    .canvas-layer canvas { background: #ff00ff !important; }
    .arrival, .discovery, body::before { visibility: hidden !important; }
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

export async function assertFraming(page, canvas, label) {
  const bounds = await silhouette(page, canvas);
  const { left, right, top, bottom, width, height } = bounds;
  assert.ok(right - left > width * .15, label + ' has a visible brain');
  assert.ok(Math.min(left, top, width - 1 - right, height - 1 - bottom) > 2, label + ' clips the brain: ' + JSON.stringify(bounds));
  if (await page.evaluate(() => Boolean(document.fullscreenElement))) return bounds;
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
