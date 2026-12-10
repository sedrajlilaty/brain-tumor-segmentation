export interface AnalysisDay {
  date: string;
  runs: number;
}

export interface ResearchOverview {
  participantCount: number;
  caseCount: number;
  analysis: readonly AnalysisDay[];
  cases: readonly {
    code: string;
    date: string;
    status: 'Ready for review' | 'In preparation';
    sliceCount: number;
  }[];
  activity: readonly {
    id: string;
    date: string;
    action: string;
    detail: string;
  }[];
}

export interface ResearchRepository {
  loadOverview(signal: AbortSignal): Promise<ResearchOverview | null>;
}

// Fixture dates describe a fixed demonstration window, independent of the local clock.
const overview: ResearchOverview = {
  participantCount: 24,
  caseCount: 38,
  analysis: [4, 7, 5, 10, 8, 3, 5, 10, 8, 14, 9, 12, 6, 11].map((runs, index) => ({
    date: `2026-11-${String(17 + index)}`,
    runs,
  })),
  cases: [
    { code: 'DEMO-038', date: '2026-11-30', status: 'Ready for review', sliceCount: 18 },
    { code: 'DEMO-037', date: '2026-11-29', status: 'In preparation', sliceCount: 12 },
    { code: 'DEMO-036', date: '2026-11-28', status: 'Ready for review', sliceCount: 24 },
  ],
  activity: [
    { id: 'review', date: '2026-11-30', action: 'Case queued for review', detail: 'DEMO-038 · Slice segmentation' },
    { id: 'batch', date: '2026-11-29', action: 'Analysis batch completed', detail: '6 runs · Slice segmentation' },
    { id: 'intake', date: '2026-11-28', action: 'Case preparation completed', detail: 'DEMO-036 · 24 slices' },
  ],
};

export const researchRepository: ResearchRepository = {
  async loadOverview(signal) {
    signal.throwIfAborted();
    return overview;
  },
};
