import { Link } from 'react-router';
import { EmptyState, ModelMetadata, useAppBackend } from './AppShell';
import { Details, Metric, SectionHeader, percent } from './EvidenceUI';
import { ModelArchitecture } from './ModelArchitecture';
import { TrainingChart } from './TrainingChart';
import research from './baseline-research.v1.json';
import './evidence.css';

const { test, history, dataset, failures, runtime } = research;
const count = (value: number) => value.toLocaleString('en');
const datasetUrl = 'https://www.kaggle.com/datasets/mateuszbuda/lgg-mri-segmentation';

function Distribution({ label, parts }: { label: string; parts: { name: string; count: number }[] }) {
  return <figure className="distribution">
    <figcaption>{label}</figcaption>
    <div className="distribution-bar" aria-hidden="true">
      {parts.map(part => <span key={part.name} style={{ flexGrow: part.count }} />)}
    </div>
    <ul>{parts.map(part => <li key={part.name}>{part.name} <strong>{count(part.count)}</strong></li>)}</ul>
  </figure>;
}

function RegistryOverview() {
  const { discovery } = useAppBackend();
  const baseline = discovery.status === 'loaded' ? discovery.models.find(model => model.version === research.experiment) : undefined;

  return <section className="evidence-surface model-overview" aria-label="Active model overview">
    <div className="model-identity">
      <SectionHeader label="Active model overview" title="Baseline V1">
        {baseline?.architecture ?? 'U-Net with ResNet18 encoder'}
      </SectionHeader>
      {discovery.status === 'loading' && <p role="status">Loading model registry…</p>}
      {discovery.status === 'error' && <EmptyState title="Model registry unavailable">Use Refresh status to check the API again.</EmptyState>}
      {discovery.status === 'loaded' && !baseline && <EmptyState title="Baseline V1 missing from registry">Live Baseline V1 metadata is unavailable.</EmptyState>}
      {baseline && <article>
        <h3>{baseline.display_name}</h3>
        <p className="app-status" data-tone={baseline.status === 'ready' ? 'ready' : 'issue'}>
          {baseline.status === 'ready' ? 'Ready in registry' : 'Unavailable in registry'}
        </p>
        <dl className="model-facts">
          <Metric value={baseline.version}>Registry version</Metric>
          <Metric value={baseline.input_contract.shape.join(' × ') + ' TIFF'}>Input shape</Metric>
          <Metric value={baseline.checkpoint_epoch ?? 'Unavailable'}>Checkpoint epoch</Metric>
          <Metric value={baseline.threshold ?? 'Unavailable'}>Threshold</Metric>
        </dl>
      </article>}
      <dl className="model-facts"><Metric value={count(research.parameters)}>Total parameters · architecture record</Metric></dl>
    </div>
    <ModelArchitecture />
    <div className="model-details">
      <Details title="Technical specifications">
        {baseline ? <><ModelMetadata model={baseline} /><p>{baseline.research_use_limitation}</p></> :
          <p>Live version, checkpoint and input contract are unavailable.</p>}
        <p>Baseline preprocessing preserves OpenCV sequence order and scales uint8 values by 255 before CHW conversion.</p>
      </Details>
    </div>
  </section>;
}

export function Models() {
  return <div className="evidence-page">
    <header className="evidence-title">
      <span className="evidence-label">NeuroVision / Model observatory</span>
      <h1>Model Intelligence</h1>
      <p>Inspect the segmentation network, its held-out results, and the measurements behind Baseline V1.</p>
    </header>
    <RegistryOverview />
    <section className="evidence-surface">
      <SectionHeader label="Historical evaluation" title="Held-out test performance">
        {test.test_samples} slices from {dataset.splits[2].patients} held-out patients · checkpoint at epoch {test.checkpoint_epoch}
      </SectionHeader>
      <div className="evaluation">
        <div className="evaluation-lead">
          <dl><Metric value={percent(test.dice)}>Test Dice · micro</Metric></dl>
          <p>Overlap with reference FLAIR abnormality masks, pooled across test pixels.</p>
        </div>
        <dl className="evaluation-bars">
          {[['IoU', test.iou], ['Precision', test.precision], ['Recall', test.recall], ['Best validation Dice', test.best_validation_dice]].map(([label, value]) =>
            <div key={label}>
              <dt>{label}</dt><dd>{percent(Number(value))}</dd>
              <div aria-hidden="true"><i style={{ width: percent(Number(value)) }} /></div>
            </div>
          )}
        </dl>
      </div>
    </section>
    <section className="evidence-surface">
      <SectionHeader label="Historical training run" title="Training dynamics">
        Best validation checkpoint at epoch {test.checkpoint_epoch} · early stopping at epoch {research.earlyStop}
      </SectionHeader>
      <div className="evidence-grid">
        <TrainingChart title="Dice" rows={history} checkpoint={test.checkpoint_epoch} max={1} format={percent}
          series={[{ key: 'train_dice', name: 'Training' }, { key: 'val_dice', name: 'Validation' }]} />
        <TrainingChart title="Combined loss" rows={history} checkpoint={test.checkpoint_epoch} max={.6} format={value => value.toFixed(4)}
          series={[{ key: 'train_loss', name: 'Training' }, { key: 'val_loss', name: 'Validation' }]} />
      </div>
      <Details title="Learning rate schedule">
        <TrainingChart title="Learning rate" rows={history} checkpoint={test.checkpoint_epoch} max={.0001}
          format={value => value.toExponential(2)} series={[{ key: 'learning_rate', name: 'Rate used' }]} />
        <p>AdamW started at {history[0]?.learning_rate.toExponential() ?? 'unavailable'}. Recorded scheduler updates below show the rate scheduled for the next epoch.</p>
        <ul>{history.filter(row => row.learning_rate !== row.next_learning_rate).map(row =>
          <li key={row.epoch}>After epoch {row.epoch} · {row.next_learning_rate.toExponential()}{row.epoch === research.earlyStop && ' (training ended)'}</li>
        )}</ul>
      </Details>
    </section>
    <div className="evidence-grid">
      <section className="evidence-surface">
        <SectionHeader label="Dataset" title="Patient-level cohorts">LGG MRI Segmentation Dataset · TCIA / TCGA</SectionHeader>
        <dl className="evidence-grid compact"><Metric value={count(dataset.patients)}>Patients</Metric><Metric value={count(dataset.slices)}>Slices</Metric></dl>
        <Distribution label="Patients by split" parts={dataset.splits.map(split => ({ name: split.name, count: split.patients }))} />
        <Distribution label="Slices by split" parts={dataset.splits.map(split => ({ name: split.name, count: split.slices }))} />
        <Distribution label="Reference masks" parts={[{ name: 'Positive', count: dataset.positive }, { name: 'Empty', count: dataset.empty }]} />
        <p className="evidence-note">{dataset.foregroundPercent.toFixed(2)}% of dataset pixels are foreground.</p>
      </section>
      <section className="evidence-surface">
        <SectionHeader label="Held-out test cohort" title="Failure analysis">Completely missed slices and false positives on empty reference masks.</SectionHeader>
        <dl className="evidence-grid compact">
          <Metric value={failures.missed + ' / ' + test.positive_slices}>Positive slices missed</Metric>
          <Metric value={failures.falsePositive + ' / ' + test.negative_slices}>Negative slices flagged</Metric>
        </dl>
        <figure className="dice-range">
          <figcaption>Patient Dice range · {percent(failures.dice.min)} to {percent(failures.dice.max)}</figcaption>
          <div aria-hidden="true">
            <span style={{ left: percent(failures.dice.min), right: percent(1 - failures.dice.max) }} />
            <i style={{ left: percent(failures.dice.median) }} />
          </div>
          <small>0% <span>Median {percent(failures.dice.median)}</span> 100%</small>
        </figure>
        <p>Mean {percent(failures.dice.mean)} · standard deviation {(failures.dice.std * 100).toFixed(2)} percentage points.</p>
        <p className="evidence-note">{failures.patientsWithMisses} of {dataset.splits[2].patients} patients had at least one missed positive slice. Several misses had very low peak scores. Their causes remain undetermined.</p>
      </section>
    </div>
    <section className="evidence-surface">
      <SectionHeader label="Historical local benchmark" title="Runtime on CPU and CUDA">
        Windows 11 · a fresh process per device · one fixed synthetic TIFF · one first request, five warm-ups, then 50 serial measurements.
      </SectionHeader>
      <div className="evidence-grid">
        {runtime.map(item => <div className="runtime-device" key={item.device}>
          <h3>{item.device} <span>{item.hardware}</span></h3>
          <dl className="evidence-grid compact">
            <Metric value={item.inference[0] + ' ms'}>Inference median · P95 {item.inference[1]} ms</Metric>
            <Metric value={item.request[0] + ' ms'}>Request median · P95 {item.request[1]} ms</Metric>
          </dl>
        </div>)}
      </div>
      <p className="evidence-note">Wall-clock timings with one PyTorch intra-op thread. The end-to-end measurement used FastAPI’s in-process TestClient and excludes network transport.</p>
    </section>
    <p className="evidence-note">Research snapshot v{research.schemaVersion} · Baseline V1 · Aggregate historical measurements</p>
  </div>;
}

const flow = [
  ['React + TypeScript', 'Validate and upload TIFF'],
  ['FastAPI', 'Dispatch to the model registry'],
  ['PyTorch', 'Generate a binary mask'],
  ['MRI workspace', 'Review overlays and pixel measurements'],
];

export function About() {
  return <div className="evidence-page about-evidence">
    <header className="evidence-title about-hero evidence-surface">
      <div>
        <span className="evidence-label">NeuroVision / Project story</span>
        <h1>About NeuroVision</h1><p className="about-statement">From MRI slices to measurable masks.</p>
        <p>NeuroVision AI is an educational platform for studying MRI segmentation, computer vision, and quantitative image analysis.</p>
        <Link className="app-button" to="/workspace">Open MRI workspace <span aria-hidden="true">↗</span></Link>
      </div>
      <figure>
        <img className="about-mark" src="/brand/monogram.svg" alt="" width="38" height="38" />
        <img className="about-brain" src="/anatomy/brain.webp" alt="Rendered FreeSurfer fsaverage5 cortical surface" />
        <figcaption>FreeSurfer fsaverage5 cortical reference</figcaption>
      </figure>
    </header>
    <section className="evidence-surface about-foundation">
      <SectionHeader title="Research foundation">
        The baseline processes individual 2D slices and measures agreement with manual FLAIR abnormality masks. Whole patients were assigned to separate training, validation, and test cohorts.
      </SectionHeader>
      <dl className="evidence-grid compact">
        <Metric value={count(dataset.patients)}>Patients</Metric>
        <Metric value={count(dataset.slices)}>MRI slices</Metric>
        <Metric value={test.test_samples}>Held-out slices</Metric>
      </dl>
    </section>
    <section className="evidence-surface">
      <SectionHeader label="Implemented application" title="From upload to analysis" />
      <ol className="system-flow">{flow.map(([name, purpose]) => <li key={name}><strong>{name}</strong><span>{purpose}</span></li>)}</ol>
      <div className="tech-stack">
        <div><span className="evidence-label">Interface</span><p>React · TypeScript · Vite</p></div>
        <div><span className="evidence-label">Service</span><p>FastAPI · Pydantic</p></div>
        <div><span className="evidence-label">Imaging & inference</span><p>OpenCV · NumPy · PyTorch · segmentation_models_pytorch</p></div>
      </div>
    </section>
    <div className="evidence-grid editorial-grid">
      <section className="evidence-surface responsibility">
        <SectionHeader label="Education and research only" title="Research responsibility" />
        <p>NeuroVision has no clinical validation. The model can miss reference-positive slices and flag empty masks. An empty prediction cannot establish disease absence. Sigmoid scores are uncalibrated.</p>
        <p>Manual annotations mark FLAIR abnormalities. The workspace reports spatial measurements in pixels because physical scale requires reliable spatial metadata.</p>
        <p>Reference anatomy is derived from FreeSurfer fsaverage5. <a href="/anatomy/NOTICE.txt">Attribution</a> · <a href="/anatomy/FreeSurfer-LICENSE.txt">FreeSurfer license</a></p>
        <p>Mateusz Buda’s TCIA / TCGA dataset release lists CC BY-NC-SA 4.0. <a href={datasetUrl}>Dataset and license</a></p>
      </section>
      <section className="evidence-surface">
        <SectionHeader title="Project evolution" />
        <ol className="evolution">
          <li><span>Completed</span><strong>Baseline V1 evaluation</strong><p>Patient-level splits, held-out testing, and failure analysis.</p></li>
          <li><span>Completed</span><strong>Inference service and MRI workspace</strong><p>Model registry, TIFF validation, mask generation, and quantitative review.</p></li>
          <li><span>In review</span><strong>Model observatory and project story</strong><p>Interactive research evidence and an explanation of the system.</p></li>
          <li><span>Planned</span><strong>Protected case archive</strong><p>Authentication and PostgreSQL metadata storage.</p></li>
        </ol>
      </section>
    </div>
  </div>;
}
