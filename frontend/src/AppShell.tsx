import { MobileRail, NeuralRail, type RailRoute } from './NeuralRail';
import { useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { Outlet, useLocation, useMatch, useOutletContext } from 'react-router';
import { useBackendStatus, type BackendStatus } from './api/useBackendStatus';
import type { ModelStatus } from './api/contracts';

export const connectionLabels = {
  loading: 'Connecting to backend',
  connected: 'Backend connected',
  unreachable: 'Backend unreachable',
  unexpected: 'Unexpected API response',
};

export const readinessLabels = {
  loading: 'Checking model readiness',
  ready: 'Model ready',
  not_ready: 'Model unavailable',
  unknown: 'Model readiness unknown',
  unexpected: 'Unexpected readiness response',
};

export function StatusIndicator({ children, tone }: { children: string; tone: 'ready' | 'pending' | 'issue' }) {
  return <span className="app-status" data-tone={tone} title={children}>{children}</span>;
}

export function AppShell({ routes, renderWorkspace }: {
  routes: readonly RailRoute[];
  renderWorkspace: (status: BackendStatus) => ReactNode;
}) {
  const { status, refresh } = useBackendStatus();
  const { connection, readiness, discovery } = status;
  const checking = connection === 'loading' || discovery.status === 'loading';

  const [collapsed, setCollapsed] = useState(false);
  const { pathname } = useLocation();
  const workspaceActive = Boolean(useMatch('/workspace'));
  const previousPath = useRef(pathname);
  const content = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    if (previousPath.current === pathname || !content.current) return;
    previousPath.current = pathname;
    content.current.parentElement?.scrollTo(0, 0);
    const preference = matchMedia('(prefers-reduced-motion: reduce)');
    if (preference.matches) return;
    const tokens = getComputedStyle(content.current);
    const animation = content.current.animate(
      [{ opacity: .78, transform: 'translateY(4px)' }, { opacity: 1, transform: 'translateY(0)' }],
      {
        duration: Number(tokens.getPropertyValue('--rail-route-ms')),
        easing: tokens.getPropertyValue('--rail-ease').trim(),
      },
    );
    const reduce = () => { if (preference.matches) animation.cancel(); };
    preference.addEventListener('change', reduce);
    return () => {
      preference.removeEventListener('change', reduce);
      animation.cancel();
    };
  }, [pathname]);

  const service = (
    <div className="app-service">
      <div className="app-status-list" role="status" aria-live="polite">
        <StatusIndicator tone={connection === 'connected' ? 'ready' : connection === 'loading' ? 'pending' : 'issue'}>
          {connectionLabels[connection]}
        </StatusIndicator>
        <StatusIndicator tone={readiness === 'ready' ? 'ready' : readiness === 'loading' ? 'pending' : 'issue'}>
          {readinessLabels[readiness]}
        </StatusIndicator>
      </div>
      <button className="app-button" type="button" onClick={() => { if (!checking) refresh(); }} aria-disabled={checking}>
        Refresh status
      </button>
    </div>
  );

  return (
    <div className="app-shell" data-collapsed={collapsed} data-workspace={workspaceActive}>
      <a className="skip" href="#app-content">Skip to content</a>
      <NeuralRail utility={service} routes={routes} collapsed={collapsed} onToggle={() => setCollapsed(value => !value)} />
      <div className="app-body">
        <main className="app-content" id="app-content" tabIndex={-1}>
          <div ref={content} className="app-route-content">
            <div hidden={!workspaceActive}>{renderWorkspace(status)}</div>
            <Outlet context={status} />
          </div>
        </main>
        <footer className="app-footer"><div className="app-mobile-service">{service}</div>For education and research only. Do not use for clinical decisions.</footer>
      </div>
      <MobileRail routes={routes} />
    </div>
  );
}

export function useAppBackend() {
  return useOutletContext<BackendStatus>();
}

export function PageHeader({ title, children }: { title: string; children: ReactNode }) {
  return <header className="app-page-header"><span className="app-context">NeuroVision / Application</span><h1>{title}</h1><p>{children}</p></header>;
}

export function EmptyState({ title, children }: { title: string; children: ReactNode }) {
  return <div className="app-empty"><h2>{title}</h2><p>{children}</p></div>;
}

export function ModelMetadata({ model }: { model: ModelStatus }) {
  const contract = model.input_contract;
  return (
    <dl className="app-metadata">
      <div><dt>Version</dt><dd>{model.version}</dd></div>
      <div><dt>Architecture</dt><dd>{model.architecture}</dd></div>
      <div><dt>Slice input</dt><dd>{contract.shape.join(' x ')} {contract.dtype} {contract.file_format}</dd></div>
      <div><dt>Channel order</dt><dd>{contract.channel_order.join(' / ')}</dd></div>
      {model.checkpoint_epoch != null && <div><dt>Checkpoint epoch</dt><dd>{model.checkpoint_epoch}</dd></div>}
      {model.threshold != null && <div><dt>Segmentation threshold</dt><dd>{model.threshold}</dd></div>}
    </dl>
  );
}
