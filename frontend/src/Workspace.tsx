import { useEffect, useRef, useState, type DragEvent, type PointerEvent } from 'react';
import { api, ApiError } from './api/client';
import type { ComponentMeasurement, PredictionResponse, ValidationResponse } from './api/contracts';
import type { BackendStatus } from './api/useBackendStatus';
import { ImageStage, resultImages } from './ImageStage';
import './workspace.css';

type Selection = { file: File; validated?: ValidationResponse };
type Pending = 'validation' | 'prediction';

function illuminate(event: PointerEvent<HTMLElement>) {
  if (event.pointerType !== 'mouse') return;
  const { left, top } = event.currentTarget.getBoundingClientRect();
  event.currentTarget.style.setProperty('--mri-x', `${event.clientX - left}px`);
  event.currentTarget.style.setProperty('--mri-y', `${event.clientY - top}px`);
}

export function Workspace({ status }: { status: BackendStatus }) {
  const picker = useRef<HTMLInputElement>(null);
  const chooser = useRef<HTMLButtonElement>(null);
  const analyzeAction = useRef<HTMLButtonElement>(null);
  const resultHeading = useRef<HTMLHeadingElement>(null);
  const request = useRef<AbortController | null>(null);
  const dragDepth = useRef(0);
  const [dragging, setDragging] = useState(false);
  const [selection, setSelection] = useState<Selection>();
  const [pending, setPending] = useState<Pending>();
  const [result, setResult] = useState<PredictionResponse>();
  const [component, setComponent] = useState<ComponentMeasurement>();
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [inspector, setInspector] = useState(true);

  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => {
    if (result && resultHeading.current?.offsetParent) resultHeading.current.focus({ preventScroll: true });
  }, [result]);

  function cancel() {
    request.current?.abort();
    request.current = null;
    setPending(undefined);
  }

  function reset() {
    cancel();
    setError('');
    setNotice('');
    setSelection(undefined);
    setResult(undefined);
    setComponent(undefined);
  }

  function resetAndFocus() {
    reset();
    requestAnimationFrame(() => chooser.current?.focus());
  }

  async function run<T>(operation: Pending, call: (signal: AbortSignal) => Promise<T>, receive: (value: T) => void) {
    cancel();
    const controller = new AbortController();
    request.current = controller;
    setPending(operation);
    setError('');
    setNotice('');
    try {
      const value = await call(controller.signal);
      if (request.current === controller) receive(value);
    } catch (failure) {
      if (request.current !== controller) return;
      const message = failure instanceof ApiError ? failure.message : 'The request failed.';
      setError(failure instanceof ApiError && failure.status === 429
        ? `${message}. Try again${failure.retryAfter && /^\d+$/.test(failure.retryAfter) ? ` in ${failure.retryAfter} seconds` : ' shortly'}.`
        : message);
    } finally {
      if (request.current === controller) {
        request.current = null;
        setPending(undefined);
      }
    }
  }

  function select(files: FileList) {
    reset();
    if (files.length !== 1) {
      setError('Choose exactly one TIFF slice.');
      return;
    }
    const file = files[0];
    setSelection({ file });
    requestAnimationFrame(() => analyzeAction.current?.focus({ preventScroll: true }));
    void run('validation', signal => api.validate(file, signal), validated => {
      setSelection({ file, validated });
      setNotice('TIFF structure validated. Ready to analyze.');
    });
  }

  function drop(event: DragEvent) {
    if (!event.dataTransfer.types.includes('Files')) return;
    event.preventDefault();
    dragDepth.current = 0;
    setDragging(false);
    select(event.dataTransfer.files);
  }

  function analyze() {
    if (!selection?.validated || pending) return;
    void run('prediction', signal => api.predict(selection.file, signal), response => {
      setComponent(undefined);
      setResult(response);
      setNotice('Analysis complete.');
    });
  }

  const baseline = status.discovery.status === 'loaded'
    ? status.discovery.models.find(model => model.model_id === 'lgg_segmentation') : undefined;
  const feedback = <span role="status" className="mri-status">{pending && <i aria-hidden="true" />}
    {pending === 'validation' ? 'Validating TIFF…' : pending === 'prediction' ? 'Running baseline segmentation…' : notice}
  </span>;

  return (
    <div className="mri-workspace">
      <header className="mri-header">
        <div><span className="app-context">Workspace</span><h1>MRI Analysis</h1></div>
        {selection && <div className="mri-file">
          <strong title={selection.file.name}>{selection.file.name}</strong>
          <span>{(selection.file.size / 1024).toFixed(1)} KiB{selection.validated && ` / ${selection.validated.width} x ${selection.validated.height} px`}</span>
        </div>}
        {selection && <div className="mri-actions">
          <button className="mri-button" type="button" onClick={() => picker.current?.click()}>Replace image</button>
          <button ref={analyzeAction} className="mri-button mri-primary" type="button"
            aria-disabled={!selection.validated || Boolean(pending)} onClick={analyze}>{result ? 'Re-analyze' : 'Analyze'}</button>
          {pending && <button className="mri-button" type="button" onClick={() => {
            cancel();
            setNotice(pending === 'prediction' ? 'Analysis cancelled in this workspace.' : 'Validation cancelled. Replace the file to validate again.');
            analyzeAction.current?.focus();
          }}>Cancel</button>}
          <button className="mri-button" type="button" onClick={resetAndFocus}>{result ? 'New analysis' : 'Remove'}</button>
          {result && <details className="mri-export" onKeyDown={event => {
            if (event.key === 'Escape') {
              event.currentTarget.open = false;
              event.currentTarget.querySelector('summary')?.focus();
            }
          }}>
            <summary className="mri-button">Export PNG <span aria-hidden="true">&darr;</span></summary>
            <div>{resultImages(result).map(image => (
              <a className="mri-button" key={image.id} href={image.src} download={`neurovision-${image.id}.png`}>{image.label}</a>
            ))}</div>
          </details>}
        </div>}
      </header>
      <div className="mri-message">{feedback}{error && <p className="mri-error" role="alert">{error}</p>}</div>
      {result && <AnalysisSummary result={result} />}
      <input ref={picker} type="file" accept=".tif,.tiff,image/tiff" hidden aria-label="MRI TIFF file"
        onChange={event => {
          if (event.currentTarget.files?.length) select(event.currentTarget.files);
          event.currentTarget.value = '';
        }} />
      <div className="mri-layout" data-inspector={inspector}>
        <section className="mri-instrument" aria-label="MRI image viewer" data-dragging={dragging}
          onDragEnter={event => {
            if (!event.dataTransfer.types.includes('Files')) return;
            event.preventDefault();
            dragDepth.current++;
            setDragging(true);
          }}
          onDragOver={event => { if (event.dataTransfer.types.includes('Files')) event.preventDefault(); }}
          onDragLeave={() => {
            dragDepth.current = Math.max(0, dragDepth.current - 1);
            if (!dragDepth.current) setDragging(false);
          }} onDrop={drop}>
          <div className="mri-topbar">
            <h2 ref={resultHeading} tabIndex={-1}>Slice viewer</h2>
            <button className="mri-button" type="button" aria-controls="mri-inspector" aria-expanded={inspector}
              onClick={() => setInspector(value => !value)}>Inspector <span aria-hidden="true">{inspector ? '−' : '+'}</span></button>
          </div>
          {result ? <ImageStage key={result.request_id} result={result} component={component} /> :
            <div className="mri-acquisition">
              <div className="mri-drop" onPointerMove={illuminate}>
                <div className="mri-scan" aria-hidden="true"><span /></div>
                <h3>{dragging ? 'Drop TIFF to validate' : selection ? 'Slice acquisition' : 'Load an MRI slice'}</h3>
                <p>One dataset-compatible TIFF · 256 × 256 · 3 channels · 8-bit</p>
                {!selection && <button ref={chooser} className="mri-button mri-primary" onPointerMove={illuminate} type="button"
                  onClick={() => picker.current?.click()}>Choose TIFF <span aria-hidden="true">↗</span></button>}
                {!selection && <p className="mri-hint">Or drop it anywhere in the viewer.</p>}
                {selection && <p>{selection.validated ? 'Use Analyze to run Baseline V1.' : 'Select a compatible TIFF to continue.'}</p>}
              </div>
            </div>}
          {dragging && result && <div className="mri-drop-message">Drop TIFF to start a new analysis</div>}
        </section>
        <aside className="mri-inspector" data-open={inspector} aria-label="Quantitative analysis" id="mri-inspector" inert={!inspector}>
          <div className="mri-inspector-inner">
            <h2>Analysis inspector</h2>
            {result ? <AnalysisInspector result={result} selected={component} onSelect={setComponent} /> : <>
              <p className="mri-inspector-note">Run an analysis to review mask measurements and download image outputs.</p>
              <div className="mri-model">
                <h3>Segmentation model</h3>
                <p>{baseline?.display_name ?? 'Model metadata unavailable'}</p>
                {baseline && <dl className="mri-metrics">
                  <div><dt>Version</dt><dd>{baseline.version}</dd></div>
                  {baseline.threshold != null && <div><dt>Threshold</dt><dd>{baseline.threshold}</dd></div>}
                </dl>}
              </div>
            </>}
          </div>
        </aside>
      </div>
    </div>
  );
}

function AnalysisSummary({ result }: { result: PredictionResponse }) {
  const data = result.quantitative_analysis;
  return <dl className="mri-summary" aria-label="Analysis summary">
    <div><dt>Positive mask area</dt><dd>{data.positive_area_percentage.toLocaleString(undefined, { maximumFractionDigits: 3 })}%</dd></div>
    <div><dt>Positive pixels</dt><dd>{data.positive_pixels.toLocaleString()}</dd></div>
    <div><dt>Connected components</dt><dd>{data.connected_component_count}</dd></div>
    <div><dt>Inference duration</dt><dd>{result.inference_time_ms.toFixed(1)} <small>ms</small></dd></div>
  </dl>;
}

function AnalysisInspector({ result, selected, onSelect }: {
  result: PredictionResponse;
  selected?: ComponentMeasurement;
  onSelect: (component: ComponentMeasurement | undefined) => void;
}) {
  const measurements = result.quantitative_analysis;
  return (
    <div className="mri-results">
      <section className="mri-area">
        <h3>Mask distribution</h3>
        <meter aria-label="Positive mask area as a percentage of image pixels" min={0} max={100} value={measurements.positive_area_percentage} />
        <p>{measurements.positive_pixels.toLocaleString()} of {measurements.total_image_pixels.toLocaleString()} pixels</p>
        {measurements.positive_pixels === 0 && <p>The predicted mask is empty at this threshold.</p>}
      </section>
      <details className="mri-components">
        <summary>Connected regions <span className="app-context">({measurements.connected_component_count})</span></summary>
        {measurements.components_truncated && <p>Showing the {measurements.components.length} largest components.</p>}
        {measurements.components.length === 0 ? <p className="mri-inspector-note">No connected regions at this threshold.</p> : <ol>{measurements.components.map((component, index) => (
          <li key={index}>
            <button className="mri-button" type="button" aria-pressed={selected === component}
              onClick={() => onSelect(selected === component ? undefined : component)}>
              Component {index + 1} · {component.area_pixels.toLocaleString()} px
            </button>
            <span>Bounds ({component.x}, {component.y}) · {component.width} × {component.height} px</span>
            <span>Centroid ({component.centroid_x.toFixed(1)}, {component.centroid_y.toFixed(1)})</span>
          </li>
        ))}</ol>}
      </details>
      <details className="mri-components">
        <summary>Model scores</summary>
        <p className="mri-inspector-note">Uncalibrated sigmoid scores</p>
        <dl className="mri-metrics">
          <div><dt>Maximum</dt><dd>{measurements.maximum_model_score.toFixed(4)}</dd></div>
          <div><dt>Mean positive</dt><dd>{measurements.mean_positive_model_score?.toFixed(4) ?? '—'}</dd></div>
        </dl>
      </details>
      <details className="mri-components">
        <summary>Execution details</summary>
        <dl className="mri-metrics">
          <div><dt>Version</dt><dd>{result.model_version}</dd></div>
          <div><dt>Threshold</dt><dd>{result.threshold}</dd></div>
          <div><dt>Checkpoint epoch</dt><dd>{result.checkpoint_epoch}</dd></div>
          <div><dt>Inference</dt><dd>{result.inference_time_ms.toFixed(1)} ms</dd></div>
        </dl>
      </details>
      <p className="mri-inspector-note">{result.research_use_disclaimer}</p>
    </div>
  );
}
