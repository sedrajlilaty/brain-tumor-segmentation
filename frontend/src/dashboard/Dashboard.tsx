import { useRef } from 'react';
import { Link } from 'react-router';
import { connectionLabels, readinessLabels, StatusIndicator, useAppBackend } from '../AppShell';
import { AnalysisChart, shortDate } from './AnalysisChart';
import { researchRepository, type ResearchOverview, type ResearchRepository } from './repository';
import { useResearchOverview } from './useResearchOverview';
import './dashboard.css';

function Arrow() {
  return <span aria-hidden="true">↗</span>;
}

const icons = {
  people: 'M3 13v-2a3 3 0 0 1 3-3h4a3 3 0 0 1 3 3v2 M10 4a2 2 0 1 1-4 0 2 2 0 0 1 4 0Z',
  scan: 'M2 4h12v9H2z M5 2h6 M5 8h6m-3-2v4',
  activity: 'M1 8h3l2-4 3 8 2-4h4',
  model: 'M8 1l6 3.5v7L8 15l-6-3.5v-7L8 1Zm0 7 6-3.5M8 8 2 4.5M8 8v7',
  anatomy: 'M8 3C5 0 2 3 3 5c-3 2-2 6 1 7 1 3 4 2 4 0 0 2 3 3 4 0 3-1 4-5 1-7 1-2-2-5-5-2Zm0 0v9',
};

function Icon({ name }: { name: keyof typeof icons }) {
  return <svg aria-hidden="true" width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round"><path d={icons[name]} /></svg>;
}

function LiveSystem() {
  const { connection, readiness, discovery } = useAppBackend();

  return <aside className="command-side" aria-label="System and workflows">
    <section className="command-system" aria-labelledby="command-system">
      <div className="command-panel-heading"><h2 id="command-system">System status</h2><span className="command-label">Live backend</span></div>
      <div className="command-status" role="status">
        {connection !== 'connected' && <StatusIndicator tone={connection === 'loading' ? 'pending' : 'issue'}>
          {connectionLabels[connection]}
        </StatusIndicator>}
        <StatusIndicator tone={readiness === 'ready' ? 'ready' : readiness === 'loading' ? 'pending' : 'issue'}>
          {readinessLabels[readiness]}
        </StatusIndicator>
        {discovery.status === 'loading' && <p>Checking model registry…</p>}
        {discovery.status === 'error' && <p>Model registry unavailable.</p>}
        {discovery.status === 'loaded' && (discovery.models.length ? <ul className="command-models">
          {discovery.models.map(model => <li key={model.model_id}>
            <div className="command-model-name">
              <strong>{model.display_name}</strong>
              <span data-ready={model.status === 'ready'}>{model.status === 'ready' ? 'Available' : 'Unavailable'}</span>
            </div>
            <dl className="command-model-spec">
              <div><dt>Version</dt><dd>{model.version}</dd></div>
              <div><dt>Input</dt><dd>{model.input_contract.file_format.toUpperCase()} · {model.input_contract.shape.join(' × ')} · {model.input_contract.dtype}</dd></div>
              <div><dt>Channels</dt><dd>{model.input_contract.channel_order.join(' / ')}</dd></div>
            </dl>
          </li>)}
        </ul> : <p>No models registered.</p>)}
      </div>
      <Link className="command-evidence-link" to="/models">Model Intelligence <Arrow /><small>Historical model evidence</small></Link>
    </section>
    <section className="command-shortcuts" aria-labelledby="command-shortcuts">
      <h2 id="command-shortcuts">Research workflows</h2>
      <Link to="/models"><Icon name="model" />Inspect model evidence<Arrow /></Link>
      <Link to="/research"><Icon name="activity" />Explore teaching overlays<Arrow /></Link>
      <Link to="/anatomy"><Icon name="anatomy" />Open anatomy reference<Arrow /></Link>
    </section>
  </aside>;
}

function RecentCases({ cases }: Pick<ResearchOverview, 'cases'>) {
  return <section className="command-ledger" aria-labelledby="command-cases">
    <div className="command-panel-heading"><h2 id="command-cases">Recent imaging cases</h2><span className="command-label command-source">Synthetic MRI previews</span></div>
    {cases.length ? <ul className="command-cases">
      {cases.map(item => <li key={item.code}>
        <img className="command-case-icon" src="/illustrations/synthetic-slice.webp" alt="Illustrative synthetic MRI" width="42" height="42" loading="lazy" decoding="async" />
        <div><strong>{item.code}</strong><p>MRI · {item.sliceCount} slices · <time dateTime={item.date}>{shortDate(item.date)}</time></p></div>
        <span className="command-case-status">{item.status}</span>
      </li>)}
    </ul> : <p className="command-empty">No imaging cases in this snapshot.</p>}
  </section>;
}

function ActivityTimeline({ activity }: Pick<ResearchOverview, 'activity'>) {
  return <section className="command-ledger command-timeline" aria-labelledby="command-timeline">
    <div className="command-panel-heading"><h2 id="command-timeline">Research timeline</h2><span className="command-label command-source">Synthetic activity</span></div>
    {activity.length ? <ol>
      {activity.map(item => <li key={item.id}>
        <div><strong>{item.action}</strong><time dateTime={item.date}>{shortDate(item.date)}</time></div>
        <p>{item.detail}</p>
      </li>)}
    </ol> : <p className="command-empty">No research activity in this snapshot.</p>}
  </section>;
}

export default function Dashboard({ repository = researchRepository }: { repository?: ResearchRepository }) {
  const { state, retry } = useResearchOverview(repository);
  const data = state.status === 'loaded' ? state.data : null;
  const overviewHeading = useRef<HTMLHeadingElement>(null);

  return <div className="command">
    <header className="command-intro">
      <div>
        <span className="command-label command-eyebrow">NeuroVision / Research operations</span>
        <h1>Research Command Center</h1>
        <p>Review imaging cases, analysis activity and model availability.</p>
      </div>
      <Link className="command-launch" to="/workspace">Open MRI Workspace <Arrow /></Link>
    </header>
    <div className="command-overview">
      <div><span className="command-fixture">Synthetic research data</span><p>Fixed demo snapshot · Simulated activity only</p></div>
      {data && <dl className="command-metrics">
        <div><dt><Icon name="people" />Participants</dt><dd>{data.participantCount}</dd></div>
        <div><dt><Icon name="scan" />Imaging cases</dt><dd>{data.caseCount}</dd></div>
        <div><dt><Icon name="activity" />14-day runs</dt><dd>{data.analysis.slice(-14).reduce((total, day) => total + day.runs, 0)}</dd></div>
      </dl>}
    </div>
    <div className="command-layout">
      {data ? <AnalysisChart analysis={data.analysis} /> : <section className="command-chart command-state" aria-labelledby="command-research">
        <h2 id="command-research" tabIndex={-1} ref={overviewHeading}>Research overview</h2>
        {state.status === 'loading' && <p role="status">Loading the synthetic research snapshot…</p>}
        {state.status === 'empty' && <p role="status">No research snapshot is available. You can still open MRI Workspace or browse research workflows.</p>}
        {state.status === 'error' && <>
          <p role="alert">The research snapshot could not be loaded.</p>
          <button className="app-button" type="button" onClick={() => { overviewHeading.current?.focus(); retry(); }}>Retry overview</button>
        </>}
      </section>}
      <LiveSystem />
      {data && <><RecentCases cases={data.cases} /><ActivityTimeline activity={data.activity} /></>}
    </div>
  </div>;
}
