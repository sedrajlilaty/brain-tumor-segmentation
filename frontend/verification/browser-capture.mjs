import assert from 'node:assert/strict';
import fs from 'node:fs/promises';

export async function startCapture(page) {
  const session = await page.context().newCDPSession(page);
  const frames = [];
  session.on('Page.screencastFrame', frame => {
    frames.push({ data: frame.data, time: frame.metadata.timestamp });
    void session.send('Page.screencastFrameAck', { sessionId: frame.sessionId }).catch(() => {});
  });
  await session.send('Page.startScreencast', { format: 'jpeg', quality: 85, maxWidth: 1280, maxHeight: 800 });
  return async () => {
    await session.send('Page.stopScreencast');
    return frames;
  };
}

export async function saveCapture(browser, frames, destination) {
  assert.ok(frames.length > 15, 'Expected enough rendered frames');
  const encoder = await browser.newPage();
  const video = await encoder.evaluate(async frames => {
    const canvas = Object.assign(document.createElement('canvas'), { width: 1280, height: 800 });
    const context = canvas.getContext('2d');
    const recorder = new MediaRecorder(canvas.captureStream(30), { mimeType: 'video/webm;codecs=vp8' });
    const chunks = [];
    const result = new Promise(resolve => {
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
      context.fillStyle = '#0c110e';
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, (canvas.width - image.width * scale) / 2,
        (canvas.height - image.height * scale) / 2, image.width * scale, image.height * scale);
      const gap = ((frames[index + 1]?.time ?? frame.time + .6) - frame.time) * 1000;
      await new Promise(resolve => setTimeout(resolve, Math.min(850, Math.max(16, gap))));
    }
    recorder.stop();
    return result;
  }, frames);
  await fs.mkdir(new URL('.', destination), { recursive: true });
  await fs.writeFile(destination, Buffer.from(video, 'base64'));
  await encoder.close();
}
