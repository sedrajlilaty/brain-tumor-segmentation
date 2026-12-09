import { useState } from 'react';
import { illuminate } from './EvidenceUI';

const stages = [
  { name: 'Encoder', detail: 'The ResNet18 stem and residual stages progressively reduce spatial resolution and extract features.' },
  { name: 'Bottleneck', detail: 'The deepest ResNet18 feature map seeds the decoder through an identity center in the configured U-Net.' },
  { name: 'Decoder', detail: 'Five decoder blocks progressively restore resolution. Four blocks concatenate encoder skips; the final block upsamples without a skip.' },
  { name: 'Skip connections', detail: 'Four matching-resolution encoder features feed the decoder. The original full-resolution input is excluded from the skips.' },
  { name: 'Logits', detail: 'The segmentation head returns one 256 × 256 logit map per slice. Inference applies sigmoid and the configured threshold outside the network.' },
];

const columns = [70, 120, 170, 220];
const levels = [44, 80, 116, 152];

export function ModelArchitecture() {
  const [selected, setSelected] = useState(0);
  const [preview, setPreview] = useState<number>();
  const active = preview ?? selected;
  return <figure className="architecture evidence-lit" onPointerMove={illuminate}>
    <svg viewBox="0 0 600 228" role="img" aria-label="U-Net schematic showing four skip connections across the encoder and decoder">
      <path className="architecture-flow" d="M24 22L70 44L120 80L170 116L220 152L300 195L380 152L430 116L480 80L530 44L553 22H576" />
      <g data-active={active === 3} className="architecture-skips">
        {columns.map((x, i) => <path key={x} d={'M' + x + ' ' + levels[i] + 'H' + (600 - x)} />)}
      </g>
      {columns.map((x, i) => <rect className="architecture-node" data-active={active === 0} key={x} x={x - 9} y={levels[i] - 9} width="18" height="18" rx="3" />)}
      {columns.map((x, i) => <rect className="architecture-node" data-active={active === 2} key={x} x={591 - x} y={levels[i] - 9} width="18" height="18" rx="3" />)}
      <rect className="architecture-node" data-active={active === 1} x="288" y="183" width="24" height="24" rx="4" />
      <rect className="architecture-node" data-active={active === 2} x="545" y="14" width="16" height="16" rx="3" />
      <circle className="architecture-node" cx="24" cy="22" r="6" />
      <circle className="architecture-node" data-active={active === 4} cx="576" cy="22" r="6" />
      <text x="26" y="55">Input</text><text x="567" y="55">Logits</text>
      <text x="300" y="67">Skip connections</text>
    </svg>
    <figcaption>
      <div className="evidence-controls" aria-label="Architecture stages" role="group">
        {stages.map((stage, index) =>
          <button type="button" key={stage.name} aria-pressed={selected === index}
            onClick={() => setSelected(index)} onPointerEnter={() => setPreview(index)}
            onPointerLeave={() => setPreview(undefined)} onFocus={() => setPreview(index)} onBlur={() => setPreview(undefined)}>
            {stage.name}
          </button>
        )}
      </div>
      <p aria-live="polite">{stages[active].detail}</p>
      <small>Schematic feature stages · tensor sizes and internal convolutions omitted</small>
    </figcaption>
  </figure>;
}
