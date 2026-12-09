import { useRef, useState, type KeyboardEvent, type PointerEvent } from 'react';
import type { ComponentMeasurement, PredictionResponse } from './api/contracts';

const png = (data: string) => 'data:image/png;base64,' + data;

export function resultImages(result: PredictionResponse) {
  return [
    { id: 'flair', label: 'FLAIR', src: png(result.flair_image.data) },
    { id: 'mask', label: 'Mask', src: png(result.binary_mask.data) },
    { id: 'overlay', label: 'Overlay', src: png(result.overlay_image.data) },
    { id: 'probability', label: 'Probability map', src: png(result.probability_map_visualization.data) },
  ] as const;
}

export function ImageStage({ result, component }: { result: PredictionResponse; component?: ComponentMeasurement }) {
  const images = resultImages(result);
  const panel = useRef<HTMLDivElement>(null);
  const [layout, setLayout] = useState(1);
  const drag = useRef<{ id: number; x: number; y: number } | null>(null);
  const [mode, setMode] = useState(2);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [opacity, setOpacity] = useState(100);
  const [comparison, setComparison] = useState(false);
  const [split, setSplit] = useState(50);
  const [fullscreenError, setFullscreenError] = useState('');
  const modes = layout === 4 ? [0, 1, 2, 3] : layout === 2 ? [0, mode || 2] : [mode];
  const hasOverlay = modes.includes(2);
  const comparing = hasOverlay && comparison;

  function resetView() {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }

  function changeZoom(factor: number) {
    const value = Math.min(5, Math.max(1, Math.round(100 * zoom * factor) / 100));
    setZoom(value);
    if (value === 1) setPan({ x: 0, y: 0 });
  }

  function translate(x: number, y: number, viewport: HTMLElement) {
    const fit = Math.min(viewport.clientWidth / result.width, viewport.clientHeight / result.height) * .94;
    if (!fit) return;
    const limit = zoom * .47;
    setPan(value => ({
      x: Math.min(limit, Math.max(-limit, value.x + x / (fit * result.width))),
      y: Math.min(limit, Math.max(-limit, value.y + y / (fit * result.height))),
    }));
  }

  async function toggleFullscreen() {
    setFullscreenError('');
    try {
      if (document.fullscreenElement === panel.current) await document.exitFullscreen();
      else await panel.current?.requestFullscreen();
    } catch {
      setFullscreenError('Fullscreen is unavailable on this device.');
    }
  }

  function startPan(event: PointerEvent<HTMLDivElement>) {
    if (zoom === 1 || event.button !== 0 || drag.current) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY };
  }

  function movePan(event: PointerEvent<HTMLDivElement>) {
    const start = drag.current;
    if (!start || start.id !== event.pointerId) return;
    const x = event.clientX - start.x;
    const y = event.clientY - start.y;
    drag.current = { id: start.id, x: event.clientX, y: event.clientY };
    translate(x, y, event.currentTarget);
  }

  function keyView(event: KeyboardEvent<HTMLDivElement>) {
    const movement: Record<string, [number, number]> = {
      ArrowLeft: [-24, 0], ArrowRight: [24, 0], ArrowUp: [0, -24], ArrowDown: [0, 24],
    };
    const step = movement[event.key];
    if (step && zoom > 1) {
      event.preventDefault();
      translate(...step, event.currentTarget);
    } else if (['+', '=', '-', 'Home'].includes(event.key)) {
      event.preventDefault();
      if (event.key === 'Home') resetView();
      else changeZoom(event.key === '-' ? 1 / 1.25 : 1.25);
    }
  }

  return (
    <div className="mri-image-panel" ref={panel}>
      <div className="mri-image-toolbar">
        <div className="mri-layout-options" role="group" aria-label="Imaging layout">
          {([[1, 'Single'], [2, 'Dual'], [4, 'Quad']] as const).map(([count, label]) =>
            <button className="mri-button" key={count} type="button" aria-pressed={layout === count}
              onClick={() => setLayout(count)}>{label}</button>)}
        </div>
        {layout !== 4 && <div className="mri-segments" role="group" aria-label="Image representation"
          style={{ gridTemplateColumns: `repeat(${layout === 2 ? 3 : 4}, minmax(0, 1fr))` }}>
          <span aria-hidden="true" className="mri-segment-indicator" style={{
            width: layout === 2 ? '33.333%' : '25%',
            transform: `translateX(${(layout === 2 ? (mode || 2) - 1 : mode) * 100}%)`,
          }} />
          {images.map((item, index) => (layout !== 2 || index !== 0) && <button key={item.id} type="button"
            aria-pressed={index === (layout === 2 ? mode || 2 : mode)} onClick={() => setMode(index)}>{item.label}</button>)}
        </div>}
        <div className="mri-tools" role="group" aria-label="Viewer controls">
          <button className="mri-button" type="button" aria-label="Zoom out" title="Zoom out (-)" disabled={zoom === 1} onClick={() => changeZoom(1 / 1.25)}>−</button>
          <button className="mri-button" type="button" aria-label="Zoom in" title="Zoom in (+)" disabled={zoom === 5} onClick={() => changeZoom(1.25)}>+</button>
          <button className="mri-button" type="button" aria-label="Reset view" title="Reset view (Home)" onClick={resetView}>
            <svg className="mri-icon" viewBox="0 0 20 20" aria-hidden="true"><path d="M4 9a6 6 0 1 1 1 5m-2-9v5h5" /></svg>
          </button>
          <button className="mri-button" type="button" aria-label="Fullscreen" title="Toggle fullscreen" onClick={() => void toggleFullscreen()}>
            <svg className="mri-icon" viewBox="0 0 20 20" aria-hidden="true"><path d="M7 3H3v4m10-4h4v4M3 13v4h4m10-4v4h-4" /></svg>
          </button>
        </div>
      </div>
      <div className="mri-view-grid" data-layout={layout}>
        {modes.map(index => {
          const image = images[index];
          const splitActive = index === 2 && comparing;
          return <div className="mri-view" key={image.id}>
            <div className="mri-view-label">{image.label}{splitActive && ' / Original left'}{index === 3 && ' / Sigmoid 0-1'}</div>
            <div className="mri-image-window" tabIndex={0} role="region" aria-label={`Image viewport: ${image.label}. Plus and minus zoom, arrow keys pan, Home resets.`}
              data-zoomed={zoom > 1} onKeyDown={keyView} onPointerDown={startPan} onPointerMove={movePan}
              onLostPointerCapture={() => { drag.current = null; }}>
              <div className="mri-image-transform" style={{ transform: `translate(${pan.x * 100}%, ${pan.y * 100}%) scale(${zoom})`,
                width: `min(94cqw, ${94 * result.width / result.height}cqh)`, aspectRatio: `${result.width} / ${result.height}` }}>
                <div className="mri-image-layers" key={image.id}>
                  {index === 2 ? <>
                    <img src={images[0].src} alt={splitActive ? 'Original FLAIR' : ''} draggable={false} />
                    <img className="mri-image-overlay" src={image.src} alt="Predicted mask overlay on FLAIR" draggable={false}
                      style={{ opacity: opacity / 100, clipPath: splitActive ? `inset(0 0 0 ${split}%)` : undefined }} />
                    {splitActive && <span className="mri-image-divider" aria-hidden="true" style={{ left: `${split}%` }} />}
                  </> : <img src={image.src} draggable={false} alt={index === 1 ? 'Predicted binary mask' : index === 3 ? 'Grayscale sigmoid score map' : 'Original FLAIR'} />}
                  {component && <span className="mri-component-bounds" aria-hidden="true" style={{
                    left: `${100 * component.x / result.width}%`, top: `${100 * component.y / result.height}%`,
                    width: `${100 * component.width / result.width}%`, height: `${100 * component.height / result.height}%`,
                  }} />}
                </div>
              </div>
            </div>
          </div>;
        })}
      </div>
      <div className="mri-image-caption"><span>{component ? 'Selected component bounds' : 'Image coordinates'}</span>
        <span>{result.width} x {result.height} px / {Math.round(zoom * 100)}% view scale</span></div>
      {hasOverlay && <div className="mri-adjust">
        <label>Overlay opacity <output>{opacity}%</output>
          <input type="range" aria-label="Overlay opacity" min="0" max="100" value={opacity} onChange={event => setOpacity(Number(event.target.value))} />
        </label>
        <button className="mri-button" type="button" aria-pressed={comparison} onClick={() => setComparison(value => !value)}>Compare original</button>
        {comparing && <label>Comparison split
          <input type="range" aria-label="Comparison split" min="0" max="100" value={split} onChange={event => setSplit(Number(event.target.value))} />
        </label>}
      </div>}
      {fullscreenError && <p className="mri-feedback" role="alert">{fullscreenError}</p>}
    </div>
  );
}
