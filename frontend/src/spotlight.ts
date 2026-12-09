import { useEffect } from 'react';

export function useSpotlight() {
  useEffect(() => {
    const media = window.matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)');
    const style = document.documentElement.style;
    let frame = 0;
    let x = 0;
    let y = 0;
    let targetX = 0;
    let targetY = 0;
    let visible = false;
    let magnetic: HTMLElement | null = null;

    function resetAction() {
      magnetic?.style.removeProperty('--magnet-x');
      magnetic?.style.removeProperty('--magnet-y');
      magnetic = null;
    }

    function draw() {
      x += (targetX - x) * 0.18;
      y += (targetY - y) * 0.18;
      style.setProperty('--light-x', x + 'px');
      style.setProperty('--light-y', y + 'px');
      frame = Math.hypot(targetX - x, targetY - y) > 0.2 ? requestAnimationFrame(draw) : 0;
    }

    function move(event: PointerEvent) {
      if (!media.matches || event.pointerType !== 'mouse') return;
      targetX = event.clientX;
      targetY = event.clientY;
      if (!visible) {
        x = targetX;
        y = targetY;
        visible = true;
        style.setProperty('--light-opacity', '1');
      }
      if (!frame) frame = requestAnimationFrame(draw);
      const action = (event.target as Element | null)?.closest<HTMLElement>('.primary') ?? null;
      if (action !== magnetic) resetAction();
      if (!action) return;
      magnetic = action;
      const bounds = action.getBoundingClientRect();
      action.style.setProperty('--magnet-x', ((targetX - bounds.left) / bounds.width - 0.5) * 8 + 'px');
      action.style.setProperty('--magnet-y', ((targetY - bounds.top) / bounds.height - 0.5) * 6 + 'px');
    }

    function hide() {
      visible = false;
      cancelAnimationFrame(frame);
      frame = 0;
      style.removeProperty('--light-opacity');
      resetAction();
    }

    window.addEventListener('pointermove', move, { passive: true });
    window.addEventListener('blur', hide);
    window.addEventListener('scroll', resetAction, { passive: true });
    document.documentElement.addEventListener('pointerleave', hide);
    media.addEventListener('change', hide);
    return () => {
      hide();
      window.removeEventListener('pointermove', move);
      window.removeEventListener('blur', hide);
      window.removeEventListener('scroll', resetAction);
      document.documentElement.removeEventListener('pointerleave', hide);
      media.removeEventListener('change', hide);
    };
  }, []);
}
