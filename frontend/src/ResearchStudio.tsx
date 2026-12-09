import { useState } from 'react';

type Statistics = { width: number; height: number; mean: number; bins: number[] };

function measure(image: HTMLImageElement): Statistics | undefined {
  const { naturalWidth: width, naturalHeight: height } = image;
  const canvas = Object.assign(document.createElement('canvas'), { width, height });
  const context = canvas.getContext('2d');
  if (!context) return;
  context.drawImage(image, 0, 0);
  const { data } = context.getImageData(0, 0, width, height);
  const bins = Array<number>(16).fill(0);
  let sum = 0;
  for (let index = 0; index < data.length; index += 4) {
    const luma = Math.round(.2126 * data[index] + .7152 * data[index + 1] + .0722 * data[index + 2]);
    bins[Math.floor(luma / 16)]++;
    sum += luma;
  }
  return { width, height, mean: sum / (width * height), bins };
}

const views = ['Original', 'Comparison', 'Teaching outline'] as const;

export function ResearchStudio() {
  const [view, setView] = useState<typeof views[number]>('Comparison');
  const [split, setSplit] = useState(52);
  const [opacity, setOpacity] = useState(100);
  const [magnified, setMagnified] = useState(false);
  const [stats, setStats] = useState<Statistics>();
  const [unavailable, setUnavailable] = useState(false);

  return <div className="research-studio">
    <section className="research-instrument" aria-label="Teaching slice viewer">
      <div className="research-toolbar" role="group" aria-label="Teaching visualization">
        {views.map(item => <button className="mri-button" key={item} type="button" aria-pressed={view === item}
          onClick={() => setView(item)}>{item}</button>)}
        <button className="mri-button" type="button" aria-pressed={magnified}
          onClick={() => setMagnified(value => !value)}>2× zoom</button>
      </div>
      <div className="research-viewport">
        <div className="research-slice" style={{ transform: magnified ? 'scale(2)' : undefined }}>
          <img src="/illustrations/synthetic-slice.webp" alt="Synthetic teaching slice with an embedded bright region"
            onLoad={event => {
              const values = measure(event.currentTarget);
              setStats(values);
              if (!values) setUnavailable(true);
            }} onError={() => setUnavailable(true)} />
          {view !== 'Original' && <img src="/illustrations/synthetic-overlay.webp" alt="Hand-defined teaching outline"
            style={{ opacity: opacity / 100, clipPath: view === 'Comparison' ? `inset(0 0 0 ${split}%)` : undefined }} />}
          {view === 'Comparison' && <span className="mri-image-divider" style={{ left: `${split}%` }} aria-hidden="true" />}
        </div>
      </div>
      <div className="mri-adjust">
        {view === 'Comparison' && <label>Original / Teaching outline
          <input type="range" aria-label="Compare synthetic image with teaching outline" value={split}
            onChange={event => setSplit(Number(event.target.value))} />
        </label>}
        {view !== 'Original' && <label>Outline opacity <output>{opacity}%</output>
          <input type="range" aria-label="Teaching outline opacity" value={opacity}
            onChange={event => setOpacity(Number(event.target.value))} />
        </label>}
      </div>
    </section>
    <aside className="research-inspector">
      <h2>Teaching fixture</h2>
      <p>A generated slice with an embedded bright region and a hand-defined outline. Use the comparison to inspect how the outline matches the underlying image.</p>
      <h2>Original image intensity</h2>
      {stats ? <>
        <dl className="mri-metrics">
          <div><dt>Dimensions</dt><dd>{stats.width} × {stats.height} px</dd></div>
          <div><dt>Mean luminance</dt><dd>{stats.mean.toFixed(1)} / 255</dd></div>
        </dl>
        <figure className="research-histogram">
          <div role="img" aria-label="Luminance histogram in 16 bins. Lower intensities are on the left."
            className="research-bars">
            {stats.bins.map((count, index) => <span key={index} title={`${index * 16}–${index * 16 + 15}: ${count.toLocaleString()} pixels`}
              style={{ height: `${count / Math.max(...stats.bins) * 100}%` }} />)}
          </div>
          <figcaption><span>0</span><span>255</span></figcaption>
        </figure>
      </> : <p role="status">{unavailable ? 'Image statistics unavailable.' : 'Measuring image intensity…'}</p>}
      <h2>Limitations</h2>
      <p>The outline illustrates segmentation display. The fixture contains synthetic anatomy and provides no model evaluation or clinical evidence.</p>
    </aside>
  </div>;
}
