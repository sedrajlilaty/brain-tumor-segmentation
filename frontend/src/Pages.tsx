import { lazy } from 'react';
import { Link } from 'react-router';
import { PageHeader } from './AppShell';
export const Models = lazy(() => import('./EvidencePages').then(module => ({ default: module.Models })));
export const About = lazy(() => import('./EvidencePages').then(module => ({ default: module.About })));
export { Workspace } from './Workspace';
import { BrainViewer } from './BrainViewer';
import { ResearchStudio } from './ResearchStudio';

export function Anatomy() {
  return (
    <>
      <PageHeader title="Anatomy Explorer">Orbit and zoom a reference model of the cerebral surface.</PageHeader>
      <div className="app-anatomy"><BrainViewer scrollLinked={false} /></div>
    </>
  );
}

export function Research() {
  return (
    <>
      <PageHeader title="Research Lab">Explore how a segmentation overlay relates to image structure using a synthetic teaching slice.</PageHeader>
      <ResearchStudio />
    </>
  );
}

export function NotFound() {
  return (
    <>
      <PageHeader title="Page not found">This address does not match a NeuroVision page.</PageHeader>
      <Link className="app-button" to="/">Return to the Observatory</Link>
    </>
  );
}
