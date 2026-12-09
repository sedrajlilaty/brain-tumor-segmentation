import { useEffect, useRef } from 'react';

type Point = { x: number; y: number };
type Cell = Point & { body: Path2D; branches: Path2D; depth: number; energy: number };
type Link = { from: Cell; to: Cell; a: Point; b: Point; path: Path2D };
const anchors = [[.05,.25],[.16,.09],[.31,.12],[.49,.04],[.66,.17],[.84,.07],[.97,.24],[.91,.42],[.98,.64],[.85,.83],[.67,.92],[.54,.77],[.38,.9],[.2,.79],[.05,.67],[.19,.45],[.42,.52],[.72,.56],[.59,.35],[.31,.31]];

function tissue(width: number, height: number, sparse: boolean) {
  let seed = 3881;
  const random = () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296);
  const cells = anchors.filter((_, index) => !sparse || index % 2 === 0).map(([nx, ny], index): Cell => {
    const x = nx * width, y = ny * height, depth = index % 3 === 0 ? 1 : .66;
    const body = new Path2D(), branches = new Path2D();
    const tips = Array.from({ length: 12 }, (_, i) => {
      const angle = i * Math.PI / 6, radius = (i % 2 === 0 ? 8 : 4) + random() * 3;
      return { x: x + Math.cos(angle) * radius * depth, y: y + Math.sin(angle) * radius * depth };
    });
    body.moveTo((tips[0].x + tips[11].x) / 2, (tips[0].y + tips[11].y) / 2);
    tips.forEach((tip, i) => {
      const next = tips[(i + 1) % tips.length];
      body.quadraticCurveTo(tip.x, tip.y, (tip.x + next.x) / 2, (tip.y + next.y) / 2);
    });
    body.closePath();
    for (let arm = 0; arm < 6; arm++) {
      const angle = arm * Math.PI / 3 + (random() - .5) * 1.05;
      const length = (34 + random() * 85) * depth * (sparse ? .65 : 1);
      const end = { x:x + Math.cos(angle) * length, y:y + Math.sin(angle) * length };
      const fork = { x:x + Math.cos(angle + .25) * length * .52, y:y + Math.sin(angle + .25) * length * .52 };
      branches.moveTo(x, y);
      branches.bezierCurveTo(fork.x, fork.y, end.x + Math.sin(angle) * length * .29, end.y - Math.cos(angle) * length * .29, end.x, end.y);
      for (const turn of [-.75,.58]) {
        branches.moveTo((x + 2 * fork.x + end.x) / 4, (y + 2 * fork.y + end.y) / 4);
        branches.quadraticCurveTo(fork.x, fork.y, fork.x + Math.cos(angle + turn) * length * .58, fork.y + Math.sin(angle + turn) * length * .58);
      }
    }
    return { x, y, body, branches, depth, energy: 0 };
  });
  const links: Link[] = [];
  cells.forEach((from, index) => {
    const neighbors = cells.slice(index + 1).map(to => ({to, distance:Math.hypot(from.x - to.x, from.y - to.y)}))
      .filter(({distance}) => distance < Math.max(width, height) * .42).sort((a,b) => a.distance - b.distance).slice(0, 2);
    for (const {to} of neighbors) {
      const dx = to.x - from.x, dy = to.y - from.y, curl = (random() - .5) * .95;
      const a = {x:from.x + dx * .28 - dy * curl, y:from.y + dy * .28 + dx * curl};
      const b = {x:from.x + dx * .70 + dy * curl, y:from.y + dy * .70 - dx * curl};
      const path = new Path2D();
      path.moveTo(from.x, from.y);
      path.bezierCurveTo(a.x,a.y,b.x,b.y,to.x,to.y);
      links.push({from,to,a,b,path});
    }
  });
  return { cells, links };
}

export function NeuralField() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current!;
    const section = canvas.parentElement!;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const media = matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)');
    const dormant = document.createElement('canvas');
    const base = dormant.getContext('2d')!;
    let graph: ReturnType<typeof tissue>;
    let width = 0, height = 0, scale = 1, frame = 0, previous = 0;
    let visible = false;
    let pointer: Point | null = null, glow: Point | null = null;
    let ripple: (Point & { time: number }) | null = null;

    function still() {
      ctx!.setTransform(scale,0,0,scale,0,0);
      ctx!.clearRect(0,0,width,height);
      ctx!.drawImage(dormant,0,0,width,height);
    }

    function resize() {
      width = canvas.clientWidth;
      height = canvas.clientHeight;
      scale = Math.min(devicePixelRatio, media.matches ? 1.2 : 1, Math.sqrt(1800000 / Math.max(1,width * height)));
      canvas.width = dormant.width = Math.max(1, Math.round(width * scale));
      canvas.height = dormant.height = Math.max(1, Math.round(height * scale));
      canvas.dataset.neuralMode = media.matches ? 'interactive' : 'static';
      graph = tissue(width, height, !media.matches || width < 760);
      base.setTransform(scale,0,0,scale,0,0);
      graph.links.forEach(link => {
        base.strokeStyle = '#76ba9c28';
        base.lineWidth = .62;
        base.stroke(link.path);
      });
      graph.cells.forEach(cell => {
        base.fillStyle = cell.depth === 1 ? '#8ac8aa48' : '#6ba08d30';
        base.fill(cell.body);
        base.strokeStyle = cell.depth === 1 ? '#70ad9150' : '#70ad913a';
        base.lineWidth = cell.depth;
        base.stroke(cell.branches);
      });
      still();
    }

    function draw(now: number) {
      frame = 0;
      if (!visible || document.hidden || !media.matches) return;
      const step = previous ? Math.min(50, now - previous) : 16;
      previous = now;
      still();
      if (pointer) {
        glow ??= { ...pointer };
        const ease = 1 - Math.exp(-step / 75);
        glow.x += (pointer.x - glow.x) * ease;
        glow.y += (pointer.y - glow.y) * ease;
        const light = ctx!.createRadialGradient(glow.x,glow.y,3,glow.x,glow.y,235);
        light.addColorStop(0,'#75c89c28');
        light.addColorStop(1,'#75c89c00');
        ctx!.fillStyle = light;
        ctx!.fillRect(glow.x - 235,glow.y - 235,470,470);
      }
      const rippleAge = ripple ? now - ripple.time : Infinity;
      if (rippleAge > 750) ripple = null;
      const radius = Math.min(220, width * .19);
      for (const cell of graph.cells) {
        const distance = pointer && glow ? Math.hypot(cell.x - glow.x, cell.y - glow.y) : Infinity;
        const local = Math.max(0,1 - distance / radius);
        const wave = ripple ? Math.max(0,1 - Math.abs(Math.hypot(cell.x - ripple.x,cell.y - ripple.y) - rippleAge * .31) / 65) * (1 - rippleAge / 750) : 0;
        cell.energy = Math.max(local, wave, cell.energy * Math.exp(-step / 285));
      }
      for (const cell of graph.cells) {
        if (cell.energy < .012) continue;
        ctx!.fillStyle = 'rgba(156,232,188,' + cell.energy * .88 + ')';
        ctx!.fill(cell.body);
        ctx!.strokeStyle = 'rgba(142,219,178,' + cell.energy * .78 + ')';
        ctx!.lineWidth = .9 + cell.energy;
        ctx!.setLineDash([35 + cell.energy * 110, 240]);
        ctx!.stroke(cell.branches);
        ctx!.setLineDash([]);
      }
      let pulses = 0;
      graph.links.forEach(({from,to,a,b,path}, index) => {
        const energy = Math.max(from.energy,to.energy);
        if (energy < .12) return;
        ctx!.strokeStyle = 'rgba(143,221,184,' + energy * .42 + ')';
        ctx!.lineWidth = .85;
        ctx!.stroke(path);
        if (index % 2 || pulses >= 9) return;
        const t = ((now / 1550 + index * .37) % 1), s = 1 - t;
        const x = s ** 3 * from.x + 3 * s * s * t * a.x + 3 * s * t * t * b.x + t ** 3 * to.x;
        const y = s ** 3 * from.y + 3 * s * s * t * a.y + 3 * s * t * t * b.y + t ** 3 * to.y;
        ctx!.beginPath();
        ctx!.arc(x,y,1.4 + energy * 1.8,0,Math.PI * 2);
        ctx!.fillStyle = 'rgba(194,255,221,' + energy * .9 + ')';
        ctx!.fill();
        pulses++;
      });
      canvas.dataset.pulses = String(pulses);
      const energized = graph.cells.some(cell => cell.energy > .012);
      const settling = pointer && glow && Math.hypot(pointer.x - glow.x,pointer.y - glow.y) > .25;
      if (energized || settling || ripple) requestFrame();
      else previous = 0;
    }

    function requestFrame() {
      if (!frame && visible && !document.hidden && media.matches) frame = requestAnimationFrame(draw);
    }

    function locate(event: PointerEvent | MouseEvent) {
      const box = canvas.getBoundingClientRect();
      const x = event.clientX - box.left, y = event.clientY - box.top;
      return x >= 0 && x <= width && y >= 0 && y <= height ? {x,y} : null;
    }

    function move(event: PointerEvent) {
      if (!media.matches || event.pointerType !== 'mouse' || !visible) return;
      pointer = locate(event);
      requestFrame();
    }
    function click(event: MouseEvent) {
      if (!visible || !media.matches || event.detail === 0 || !(event.target instanceof Element)) return;
      if (event.target.closest('a,button,input,canvas,.stage,[contenteditable]') || getSelection()?.toString()) return;
      if (event.target !== section && event.target !== section.querySelector('.opening')) return;
      const at = locate(event);
      if (at) { ripple = { ...at, time: performance.now() }; requestFrame(); }
    }
    function reset() {
      cancelAnimationFrame(frame);
      frame = 0; previous = 0; pointer = glow = ripple = null;
      graph?.cells.forEach(cell => { cell.energy = 0; });
      canvas.dataset.pulses = '0';
      still();
    }
    function visibility() { if (document.hidden) reset(); }
    function leave() { pointer = null; requestFrame(); }
    function motion() { reset(); resize(); }

    const view = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (!visible) reset();
    });
    const size = new ResizeObserver(resize);
    resize();
    view.observe(canvas);
    size.observe(canvas);
    window.addEventListener('pointermove', move, { passive:true });
    section.addEventListener('pointerleave', leave);
    section.addEventListener('click', click);
    window.addEventListener('blur', reset);
    document.addEventListener('visibilitychange', visibility);
    media.addEventListener('change', motion);
    return () => {
      view.disconnect(); size.disconnect(); reset();
      window.removeEventListener('pointermove',move);
      section.removeEventListener('pointerleave',leave);
      section.removeEventListener('click',click);
      window.removeEventListener('blur',reset);
      document.removeEventListener('visibilitychange',visibility);
      media.removeEventListener('change',motion);
    };
  }, []);
  return <canvas className="neural-field" ref={ref} aria-hidden="true" />;
}
