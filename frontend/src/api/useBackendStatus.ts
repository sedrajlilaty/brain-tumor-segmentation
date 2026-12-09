import { useEffect, useState } from 'react';
import { api, ApiError } from './client';
import type { ModelStatus, ReadinessResponse } from './contracts';

type Connection = 'loading' | 'connected' | 'unreachable' | 'unexpected';
type Readiness = 'loading' | 'ready' | 'not_ready' | 'unknown' | 'unexpected';
type Discovery =
  | { status: 'loading' | 'error' }
  | { status: 'loaded'; models: ModelStatus[] };

export interface BackendStatus {
  connection: Connection;
  readiness: Readiness;
  discovery: Discovery;
}

const loading: BackendStatus = {
  connection: 'loading',
  readiness: 'loading',
  discovery: { status: 'loading' },
};

function unreachable(error: unknown) {
  return error instanceof ApiError
    && (error.kind === 'network' || error.kind === 'timeout' || [502, 504].includes(error.status ?? 0));
}

function readinessStatus(result: PromiseSettledResult<ReadinessResponse>): Readiness {
  if (result.status === 'fulfilled') return result.value.status;
  return unreachable(result.reason) ? 'unknown' : 'unexpected';
}

export function useBackendStatus() {
  const [attempt, setAttempt] = useState(0);
  const [status, setStatus] = useState(loading);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;

    async function check() {
      try {
        await api.health(signal);
      } catch (error) {
        if (!signal.aborted) setStatus({
          connection: unreachable(error) ? 'unreachable' : 'unexpected',
          readiness: 'unknown',
          discovery: { status: 'error' },
        });
        return;
      }
      if (signal.aborted) return;
      setStatus({ ...loading, connection: 'connected' });

      const [ready, models] = await Promise.allSettled([api.readiness(signal), api.models(signal)]);
      if (signal.aborted) return;
      setStatus({
        connection: 'connected',
        readiness: readinessStatus(ready),
        discovery: models.status === 'fulfilled'
          ? { status: 'loaded', models: models.value }
          : { status: 'error' },
      });
    }

    void check();
    return () => controller.abort();
  }, [attempt]);

  function refresh() {
    setStatus(loading);
    setAttempt(value => value + 1);
  }

  return { status, refresh };
}
