import { useId, useState } from 'react';
import { percent } from './EvidenceUI';
import snapshot from './baseline-research.v1.json';

type Epoch = typeof snapshot.history[number];
type Series = { key: keyof Epoch; name: string };

export function TrainingChart({ title, rows, series, max, checkpoint, format }: {
  title: string; rows: Epoch[]; series: Series[]; max: number; checkpoint: number; format: (value: number) => string;
}) {
  const id = useId();
  const [index, setIndex] = useState(Math.max(0, rows.findIndex(row => row.epoch === checkpoint)));
  if (!rows.length) return <figure className="evidence-chart"><h3>{title}</h3><p>Training records unavailable.</p></figure>;

  const current = rows[index];
  const first = rows[0].epoch;
  const last = rows[rows.length - 1].epoch;
  const x = (epoch: number) => 40 + (epoch - first) / Math.max(1, last - first) * 334;
  const y = (value: number) => 132 - value / max * 116;

  return <figure className="evidence-chart">
    <h3>{title}</h3>
    <svg viewBox="0 0 390 158" aria-hidden="true" onPointerMove={event => {
      if (event.pointerType !== 'mouse') return;
      const bounds = event.currentTarget.getBoundingClientRect();
      const plotX = (event.clientX - bounds.left) / bounds.width * 390;
      const nearest = rows.reduce((closest, row, i) =>
        Math.abs(x(row.epoch) - plotX) < Math.abs(x(rows[closest].epoch) - plotX) ? i : closest, 0);
      setIndex(nearest);
    }}>
      {[max, max / 2, 0].map(tick => <g key={tick}>
        <line className="chart-gridline" x1="40" x2="374" y1={y(tick)} y2={y(tick)} />
        <text x="34" y={y(tick) + 4} textAnchor="end">{format === percent ? Math.round(tick * 100) + '%' : tick > 0 && tick < .001 ? tick.toExponential() : Number(tick.toPrecision(2))}</text>
      </g>)}
      {rows.some(row => row.epoch === checkpoint) &&
        <line className="chart-checkpoint" x1={x(checkpoint)} x2={x(checkpoint)} y1="16" y2="132" />}
      <line className="chart-cursor" x1={x(current.epoch)} x2={x(current.epoch)} y1="16" y2="132" />
      {series.map(({ key }) => <g className="chart-series" data-training={key.startsWith('train_')} key={key}>
        <path d={rows.map((row, i) => {
          const previous = rows[i - 1];
          const segment = previous && row.epoch === previous.epoch + 1;
          return (segment ? 'L' : 'M') + x(row.epoch) + ' ' + y(row[key]);
        }).join(' ')} />
        {rows.map(row => <circle key={row.epoch} cx={x(row.epoch)} cy={y(row[key])} r={row === current ? 4 : 1.4} />)}
      </g>)}
      <text x="40" y="152">Epoch {first}</text><text x="374" y="152" textAnchor="end">Epoch {last}</text>
    </svg>
    <figcaption>
      <label htmlFor={id}>{title} epoch</label>
      <input id={id} aria-valuetext={'Epoch ' + current.epoch} type="range" min={0} max={rows.length - 1} value={index}
        onChange={event => setIndex(Number(event.target.value))} />
      <output className="chart-tooltip" htmlFor={id}>Epoch {current.epoch}{current.epoch === checkpoint && ' · Best checkpoint'}
        {series.map(item => <span key={item.key}>{item.name} <strong>{format(current[item.key])}</strong></span>)}
      </output>
    </figcaption>
  </figure>;
}
