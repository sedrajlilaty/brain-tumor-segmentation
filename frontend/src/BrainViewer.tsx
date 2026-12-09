import { Component, lazy, Suspense, useCallback, useEffect, useRef, useState, type ReactNode } from 'react';

const Scene = lazy(() => import('./BrainScene'));
export type ViewAction = 'focus' | 'reset' | 'in' | 'out' | 'left' | 'right' | 'up' | 'down';
export const anatomyPath = '/anatomy/';

class SceneBoundary extends Component<{ children: ReactNode; onFailure: () => void }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch() { this.props.onFailure(); }
  render() { return this.state.failed ? null : this.props.children; }
}

export function BrainViewer({ scrollLinked = true }: { scrollLinked?: boolean }) {
  const viewer = useRef<HTMLElement>(null);
  const command = useRef<ViewAction[]>([]);
  const requestFrame = useRef<(() => void) | null>(null);
  const [visible, setVisible] = useState(false);
  const [mounted, setMounted] = useState(false);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);
  const [notice, setNotice] = useState('');
  const [paused, setPaused] = useState(false);
  const [reduce, setReduce] = useState(() => matchMedia('(prefers-reduced-motion: reduce)').matches);
  const handleReady = useCallback(() => setReady(true), []);
  const handleFailure = useCallback(() => setFailed(true), []);

  useEffect(() => {
    const media = matchMedia('(prefers-reduced-motion: reduce)');
    const updateMotion = () => setReduce(media.matches);
    const updateFullscreen = () => setFullscreen(document.fullscreenElement === viewer.current);
    let inView = false;
    const updateVisibility = () => setVisible(inView && !document.hidden);
    const observer = new IntersectionObserver(([entry]) => {
      inView = entry.isIntersecting;
      if (inView) {
        const probe = document.createElement('canvas').getContext('webgl2');
        if (probe) {
          probe.getExtension('WEBGL_lose_context')?.loseContext();
          setMounted(true);
        } else {
          handleFailure();
        }
        observer.unobserve(entry.target);
        visibilityObserver.observe(entry.target);
      }
      updateVisibility();
    });
    const visibilityObserver = new IntersectionObserver(([entry]) => {
      inView = entry.isIntersecting;
      updateVisibility();
    });
    if (viewer.current) observer.observe(viewer.current);
    media.addEventListener('change', updateMotion);
    document.addEventListener('fullscreenchange', updateFullscreen);
    document.addEventListener('visibilitychange', updateVisibility);
    return () => {
      observer.disconnect();
      visibilityObserver.disconnect();
      media.removeEventListener('change', updateMotion);
      document.removeEventListener('fullscreenchange', updateFullscreen);
      document.removeEventListener('visibilitychange', updateVisibility);
    };
  }, [handleFailure]);

  const invoke = (action: ViewAction) => {
    command.current.push(action);
    requestFrame.current?.();
  };
  const controls: [ViewAction, string, string][] = [
    ['left', 'Orbit left', '←'], ['right', 'Orbit right', '→'],
    ['in', 'Zoom in', '+'], ['out', 'Zoom out', '−'],
    ['focus', 'Focus brain', 'Focus'], ['reset', 'Reset camera', 'Reset'],
  ];

  async function toggleFullscreen() {
    try {
      if (fullscreen) await document.exitFullscreen();
      else await viewer.current?.requestFullscreen();
      setNotice('');
    } catch {
      setNotice('Fullscreen is unavailable in this browser.');
    }
  }

  return (
    <figure className="viewer-wrap">
      <section className="viewer" ref={viewer} aria-label="Brain reference viewer" aria-describedby="brain-caption">
        <div className="view-caption"><span className="status-dot" /> HUMAN BRAIN <span className="view-mode">{failed ? 'STATIC' : ready ? 'LIVE 3D' : 'REFERENCE'}</span></div>
        <div className="stage" tabIndex={ready && !failed ? 0 : undefined} role="group" aria-label="Interactive brain model"
          onKeyDown={event => {
            const keys: Partial<Record<string, ViewAction>> = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down', '+': 'in', '=': 'in', '-': 'out', Enter: 'focus', Home: 'reset' };
            const action = keys[event.key];
            if (action && ready && !failed) {
              event.preventDefault();
              invoke(action);
            }
          }}>
          <img className={'brain-poster' + (ready && !failed ? ' hidden' : '')} src={anatomyPath + 'brain.webp'} alt="Jade-lit view of the folds on the human reference brain" width="720" height="640" />
          {mounted && !failed && (
            <SceneBoundary onFailure={handleFailure}>
              <Suspense fallback={null}>
                <Scene scrollLinked={scrollLinked} command={command} requestFrame={requestFrame} visible={visible} reducedMotion={reduce} paused={paused} onReady={handleReady} onFailure={handleFailure} />
              </Suspense>
            </SceneBoundary>
          )}
        </div>
        <div className="view-bottom">
          <p>{failed ? 'Static reference view' : ready ? 'Drag to orbit · Pinch, Ctrl + wheel or use +/−' : 'Loading interactive view'}</p>
          {ready && !failed && (
            <div className="controls" role="group" aria-label="Camera controls">
              {controls.map(([action, label, content]) => <button key={action} type="button" onClick={() => invoke(action)} aria-label={label} title={label}>{content}</button>)}
              {!reduce && <button type="button" aria-label="Pause idle and scroll motion" aria-pressed={paused} onClick={() => setPaused(value => !value)}>{paused ? 'Play' : 'Pause'}</button>}
              {document.fullscreenEnabled && <button type="button" aria-label={fullscreen ? 'Exit fullscreen' : 'Fullscreen'} onClick={toggleFullscreen}>{fullscreen ? 'Exit' : '⛶'}</button>}
            </div>
          )}
          {notice && <p role="status">{notice}</p>}
        </div>
      </section>
      <figcaption id="brain-caption">FreeSurfer fsaverage5 reference cortex · Neural field is illustrative</figcaption>
    </figure>
  );
}
