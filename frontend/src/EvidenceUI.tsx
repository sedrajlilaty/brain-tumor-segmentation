import { type PointerEvent, type ReactNode } from 'react';

export const percent = (value: number) => new Intl.NumberFormat('en', {
  style: 'percent', minimumFractionDigits: 2, maximumFractionDigits: 2,
}).format(value);

export function SectionHeader({ label, title, children }: {
  label?: string; title: string; children?: ReactNode;
}) {
  return <header className="evidence-heading">
    {label && <span className="evidence-label">{label}</span>}
    <h2>{title}</h2>
    {children && <p>{children}</p>}
  </header>;
}

export function Metric({ value, children }: { value: ReactNode; children: ReactNode }) {
  return <div className="evidence-metric"><dt>{children}</dt><dd>{value}</dd></div>;
}

export function Details({ title, children }: { title: string; children: ReactNode }) {
  return <details className="evidence-details"><summary>{title}</summary><div>{children}</div></details>;
}

export function illuminate(event: PointerEvent<HTMLElement>) {
  if (event.pointerType !== 'mouse') return;
  const bounds = event.currentTarget.getBoundingClientRect();
  event.currentTarget.style.setProperty('--light-x', (event.clientX - bounds.left) + 'px');
  event.currentTarget.style.setProperty('--light-y', (event.clientY - bounds.top) + 'px');
}
