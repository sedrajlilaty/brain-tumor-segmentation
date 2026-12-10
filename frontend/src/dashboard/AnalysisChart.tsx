import { useRef, useState, type CSSProperties, type KeyboardEvent } from 'react';
import { illuminate } from '../EvidenceUI';
import type { AnalysisDay } from './repository';

const dateFormatter = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
export const shortDate = (date: string) => dateFormatter.format(new Date(date));

export function AnalysisChart({ analysis }: { analysis: readonly AnalysisDay[] }) {
  const [range, setRange] = useState(14);
  const [selection, setSelection] = useState<string>();
  const [hovered, setHovered] = useState<string>();
  const bars = useRef<HTMLDivElement>(null);
  const days = analysis.slice(-range);
  const active = days.findIndex(day => day.date === selection);
  const index = active < 0 ? days.length - 1 : active;
  const hoverIndex = days.findIndex(day => day.date === hovered);
  const inspectedIndex = hoverIndex < 0 ? index : hoverIndex;
  const selected = days[inspectedIndex];
  const step = Math.max(1, Math.ceil(Math.max(0, ...days.map(day => day.runs)) / 4));
  const maximum = step * 4;

  function navigate(event: KeyboardEvent<HTMLButtonElement>, position: number) {
    const targets: Record<string, number> = {
      ArrowLeft: Math.max(0, position - 1),
      ArrowRight: Math.min(days.length - 1, position + 1),
      Home: 0,
      End: days.length - 1,
    };
    if (!Object.hasOwn(targets, event.key)) return;
    event.preventDefault();
    setHovered(undefined);
    bars.current?.querySelectorAll('button')[targets[event.key]]?.focus();
  }

  return <section className="command-chart command-light" aria-labelledby="command-analysis" onPointerMove={illuminate}>
    <div className="command-chart-heading">
      <div><h2 id="command-analysis">Analysis activity</h2><p>Synthetic · Runs per day</p></div>
      {selected && <div className="command-ranges" role="group" aria-label="Fixture date range">
        {[7, 14].map(value => <button type="button" key={value} aria-pressed={range === value}
          onClick={() => { setRange(value); setSelection(undefined); setHovered(undefined); }}>{value} days</button>)}
      </div>}
    </div>
    {selected ? <figure className="command-figure" style={{ '--inspected-position': `${(inspectedIndex + .5) / days.length * 100}%` } as CSSProperties}>
      <figcaption className="command-readout" role="status">
        <time dateTime={selected.date}>{shortDate(selected.date)}</time>
        <strong>{selected.runs} {selected.runs === 1 ? 'run' : 'runs'}</strong>
      </figcaption>
      <div className="command-plot" style={{ '--day-count': days.length } as CSSProperties}>
        <div className="command-scale" aria-hidden="true">{[4, 3, 2, 1, 0].map(tick => <span key={tick}>{tick * step}</span>)}</div>
        <div className="command-bars" key={range} ref={bars} role="group" aria-label="Daily runs. Use left and right arrows to inspect days."
          onPointerLeave={() => setHovered(undefined)} onPointerCancel={() => setHovered(undefined)}>
          {days.map((day, position) => <button type="button" key={day.date}
            tabIndex={position === index ? 0 : -1} aria-pressed={position === index} data-inspected={position === inspectedIndex}
            aria-label={`${shortDate(day.date)}, ${day.runs} ${day.runs === 1 ? 'run' : 'runs'}`}
            onPointerEnter={event => { if (event.pointerType === 'mouse') setHovered(day.date); }}
            onFocus={() => setSelection(day.date)} onClick={() => setSelection(day.date)}
            onKeyDown={event => navigate(event, position)}
            style={{ '--bar-height': `${day.runs / maximum * 100}%` } as CSSProperties}><span /></button>)}
        </div>
        <div className="command-dates" aria-hidden="true">
          <span>{shortDate(days[0].date)}</span>{days.length > 1 && <span>{shortDate(days[days.length - 1].date)}</span>}
        </div>
      </div>
    </figure> : <p className="command-empty">No simulated runs in this snapshot.</p>}
  </section>;
}
