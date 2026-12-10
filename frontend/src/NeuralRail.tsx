import { useEffect, useRef, useState, type CSSProperties, type ReactNode, type PointerEvent as ReactPointerEvent } from 'react';
import { Link, matchPath, NavLink, useLocation } from 'react-router';

const icons: Record<string, string> = {
  '/dashboard': 'M3 3h18v18H3zM3 9h18M9 9v12m3-4 2-3 2 2 3-4',
  '/workspace': 'M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5M7 12h3l2-3 2 6 2-3h1',
  '/anatomy': 'M12 20v-4m0-2V4m0 11c-3 2-7 0-7-3a4 4 0 0 1 1-7c1-2 4-3 6-1 2-2 5-1 6 1a4 4 0 0 1 1 7c0 3-4 5-7 3Z',
  '/models': 'm12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5m-18 4 9 5 9-5',
  '/research': 'M9 3h6m-5 0v7L5 18a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-8V3M8 15h8',
  '/about': 'M12 11v6m0-10v1m9 4a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z',
  more: 'M5 12h1m5 0h2m5 0h1',
  collapse: 'M4 4h16v16H4zM9 4v16m7-11-3 3 3 3',
};

export type RailRoute = { path: string; label: string; mobileLabel?: string };

function RailIcon({ name }: { name: string }) {
  return <svg className="rail-icon" aria-hidden="true" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" strokeWidth="1.45" strokeLinecap="round" strokeLinejoin="round">
    <path d={icons[name]} />
  </svg>;
}

function moveLight(event: ReactPointerEvent<HTMLAnchorElement>) {
  if (event.pointerType !== 'mouse' ||
      !matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)').matches) return;
  const { currentTarget: item, clientX, clientY } = event;
  const { left, top } = item.getBoundingClientRect();
  item.style.setProperty('--rail-light-x', `${clientX - left}px`);
  item.style.setProperty('--rail-light-y', `${clientY - top}px`);
  item.dataset.lit = '';
}

function clearLight(event: ReactPointerEvent<HTMLAnchorElement>) {
  delete event.currentTarget.dataset.lit;
}

function RailLink({ route, compact = false }: { route: RailRoute; compact?: boolean }) {
  return <NavLink to={route.path} end className="rail-link" aria-label={route.label}
    onPointerEnter={moveLight} onPointerMove={moveLight} onPointerLeave={clearLight} onPointerCancel={clearLight}>
    <RailIcon name={route.path} />
    <span className="rail-label">{compact ? route.mobileLabel ?? route.label : route.label}</span>
    {!compact && <span aria-hidden="true" className="rail-tooltip">{route.label}</span>}
  </NavLink>;
}

const concepts = {
  monogram: 'Neural Monogram',
  lens: 'Cortical Lens',
  signature: 'Neural Signature',
} as const;

function BrandPreview() {
  const [concept, setConcept] = useState<keyof typeof concepts>(() => {
    const requested = new URLSearchParams(location.search).get('brand');
    return requested === 'lens' || requested === 'signature' ? requested : 'monogram';
  });
  const [review] = useState(() => new URLSearchParams(location.search).has('brand'));

  function move(event: ReactPointerEvent<HTMLAnchorElement>) {
    if (event.pointerType !== 'mouse' ||
      !matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)').matches) return;
    const anchor = event.currentTarget;
    const mark = anchor.querySelector('.rail-brand-anchor');
    if (!mark) return;
    const bounds = mark.getBoundingClientRect();
    const x = event.clientX - bounds.left - bounds.width / 2;
    const y = event.clientY - bounds.top - bounds.height / 2;
    const strength = Math.max(0, 1 - Math.hypot(x, y) / 66);
    anchor.style.setProperty('--brand-scale', String(1 + strength * .25));
    anchor.style.setProperty('--brand-x', `${x * strength * .14}px`);
    anchor.style.setProperty('--brand-y', `${y * strength * .14}px`);
    anchor.style.setProperty('--brand-light', String(strength));
    anchor.toggleAttribute('data-activated', strength > .38);
  }

  function reset(event: ReactPointerEvent<HTMLAnchorElement>) {
    for (const name of ['scale', 'x', 'y', 'light']) event.currentTarget.style.removeProperty(`--brand-${name}`);
    event.currentTarget.removeAttribute('data-activated');
  }

  return <div className="rail-brand">
    <Link className="brand" to="/" aria-label="NeuroVision home"
      onPointerMove={move} onPointerLeave={reset} onPointerCancel={reset}>
      <span className="rail-brand-anchor" aria-hidden="true">
        <span className="rail-brand-art"><img src={`/brand/${concept}.svg`} alt="" /></span>
      </span>
      <span className="rail-wordmark">Neuro<span>Vision</span></span>
    </Link>
    {review && <select className="rail-brand-picker" aria-label="Brand concept" title="Brand concept" value={concept}
      onChange={event => setConcept(event.target.value as keyof typeof concepts)}>
      {Object.entries(concepts).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
    </select>}
  </div>;
}

export function NeuralRail({ routes, collapsed, onToggle, utility }: {
  routes: readonly RailRoute[];
  collapsed: boolean;
  onToggle: () => void;
  utility: ReactNode;
}) {
  const navigation = useRef<HTMLDivElement>(null);
  const destinations = useRef<HTMLElement>(null);
  useEffect(() => {
    const frame = navigation.current;
    const list = destinations.current;
    if (!frame || !list) return;
    const observer = new ResizeObserver(() =>
      frame.toggleAttribute('data-overflow', list.offsetHeight > frame.clientHeight));
    observer.observe(frame);
    observer.observe(list);
    return () => observer.disconnect();
  }, []);
  const { pathname } = useLocation();
  const active = routes.findIndex(route => matchPath({ path: route.path, end: true }, pathname));

  return <aside className="app-rail">
    <BrandPreview />
    <button type="button" className="rail-toggle" aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
      aria-expanded={!collapsed} aria-controls="desktop-navigation" onClick={onToggle}>
      <RailIcon name="collapse" />
    </button>
    <div className="rail-navigation" ref={navigation}><nav ref={destinations} id="desktop-navigation" className="app-nav" aria-label="Application navigation">
      <span aria-hidden="true" className="rail-indicator" data-active={active >= 0}
        style={{ '--rail-index': Math.max(0, active) } as CSSProperties} />
      {routes.map(route => <RailLink key={route.path} route={route} />)}
    </nav></div>
    <div className="rail-utility">{utility}</div>
  </aside>;
}

export function MobileRail({ routes }: { routes: readonly RailRoute[] }) {
  const location = useLocation();
  const [openOn, setOpenOn] = useState<typeof location | null>(null);
  const open = openOn === location;
  const nav = useRef<HTMLElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const active = routes.findIndex(route => matchPath({ path: route.path, end: true }, location.pathname));
  const primary = routes.filter(route => route.mobileLabel);
  const extra = routes.filter(route => !route.mobileLabel);
  const primaryIndex = primary.indexOf(routes[active]);

  useEffect(() => {
    if (!open) return;
    function dismissOutside(event: PointerEvent) {
      if (!nav.current?.contains(event.target as Node)) setOpenOn(null);
    }
    function dismissWithEscape(event: KeyboardEvent) {
      if (event.key !== 'Escape') return;
      setOpenOn(null);
      trigger.current?.focus();
    }
    const desktop = matchMedia('(width > 740px)');
    function dismissOnDesktop() {
      if (desktop.matches) setOpenOn(null);
    }
    document.addEventListener('pointerdown', dismissOutside);
    document.addEventListener('keydown', dismissWithEscape);
    desktop.addEventListener('change', dismissOnDesktop);
    return () => {
      document.removeEventListener('pointerdown', dismissOutside);
      document.removeEventListener('keydown', dismissWithEscape);
      desktop.removeEventListener('change', dismissOnDesktop);
    };
  }, [open]);

  return <nav ref={nav} className="mobile-rail" aria-label="Application navigation">
    <div className="mobile-destinations" style={{ '--rail-columns': primary.length + 1 } as CSSProperties}>
      <span aria-hidden="true" className="rail-indicator" data-active={active >= 0}
        style={{ '--rail-index': primaryIndex < 0 ? primary.length : primaryIndex } as CSSProperties} />
      {primary.map(route => <RailLink key={route.path} route={route} compact />)}
      <button className="rail-link mobile-more" ref={trigger} type="button" data-current={active >= 0 && primaryIndex < 0}
        aria-expanded={open} aria-controls="mobile-more-destinations" onClick={() => setOpenOn(open ? null : location)}>
        <RailIcon name="more" /><span className="rail-label">More</span>
      </button>
    </div>
    <div id="mobile-more-destinations" className="mobile-menu" data-open={open} inert={!open}
      onClick={event => {
        if (!(event.target as Element).closest('a')) return;
        setOpenOn(null);
        trigger.current?.focus();
      }}>
      {extra.map(route => <RailLink key={route.path} route={route} />)}
    </div>
  </nav>;
}
