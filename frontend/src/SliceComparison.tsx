import { useState } from 'react';

export function SliceComparison({ preview = false }: { preview?: boolean }) {
  const [boundary, setBoundary] = useState(52);
  return (
    <figure className={preview ? 'slice-figure workspace-slice' : 'slice-figure'}>
      <div className="slice-header"><span>Synthetic MRI</span><span>{preview ? 'Workspace concept' : 'Illustrative comparison'}</span></div>
      <div className="slice-image">
        <img src="/illustrations/synthetic-slice.webp" alt="Synthetic grayscale teaching slice with an embedded bright region" width="420" height="420" loading="lazy" />
        <img className="slice-overlay" src="/illustrations/synthetic-overlay.webp" alt="" width="420" height="420" loading="lazy"
          style={preview ? undefined : { clipPath: 'inset(0 0 0 ' + boundary + '%)' }} />
        {!preview && <>
          <span className="slice-divider" style={{ left: boundary + '%' }} aria-hidden="true" />
          <span className="slice-grip" style={{ left: `clamp(1.25rem, ${boundary}%, 100% - 1.25rem)` }} aria-hidden="true">‹ ›</span>
        </>}
      </div>
      {!preview && <label className="slice-control"><span>Image</span><input type="range" min="1" max="99" value={boundary} onChange={event => setBoundary(Number(event.target.value))} aria-label="Compare synthetic image with teaching outline" /><span>Outline</span></label>}
      <figcaption>Synthetic slice with a hand-defined teaching outline.</figcaption>
    </figure>
  );
}
