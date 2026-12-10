import { useEffect, useState } from 'react';
import type { ResearchOverview, ResearchRepository } from './repository';

type OverviewState =
  | { status: 'loading' | 'error' | 'empty' }
  | { status: 'loaded'; data: ResearchOverview };

export function useResearchOverview(repository: ResearchRepository) {
  const [state, setState] = useState<OverviewState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    async function load() {
      try {
        const data = await repository.loadOverview(signal);
        if (!signal.aborted) setState(data ? { status: 'loaded', data } : { status: 'empty' });
      } catch {
        if (!signal.aborted) setState({ status: 'error' });
      }
    }
    void load();
    return () => controller.abort();
  }, [repository, attempt]);

  function retry() {
    setState({ status: 'loading' });
    setAttempt(value => value + 1);
  }

  return { state, retry };
}
