import { Link } from 'react-router';
import { anatomyPath, BrainViewer } from './BrainViewer';
import { useSpotlight } from './spotlight';
import { NeuralField } from './NeuralField';
import { SliceComparison } from './SliceComparison';
import './landing.css';

function ChapterLabel({ number, children }: { number: string; children: string }) {
  return <p className="eyebrow"><span>{number}</span> {children}</p>;
}

export function Landing() {
  useSpotlight();
  return (
    <div className="landing">
      <a className="skip" href="#arrival">Skip to content</a>
      <header className="shell masthead">
        <a className="brand" href="/" aria-label="NeuroVision home"><span className="brand-mark" aria-hidden="true" />NEUROVISION</a>
        <nav aria-label="Main navigation">
          <a href="#discovery">Anatomy</a><a href="#intelligence">Research</a>
        </nav>
        <Link className="header-action" to="/workspace">Workspace <span aria-hidden="true">↗</span></Link>
      </header>
      <main>
        <div className="immersive">
          <NeuralField />
          <div className="shell opening chapter-grid">
            <section className="arrival chapter-copy" id="arrival" aria-labelledby="arrival-title" tabIndex={-1}>
              <ChapterLabel number="01">The Arrival</ChapterLabel>
              <h1 id="arrival-title">The Neural<br /><em>Observatory.</em></h1>
              <p className="intro">Explore the folds of the human brain and the science of seeing structure in MRI.</p>
              <a className="primary" href="#workspace">Enter the workspace <span aria-hidden="true">↗</span></a>
              <p className="research-note">For education and research only.</p>
            </section>
            <BrainViewer />
            <section className="discovery chapter-copy" id="discovery" aria-labelledby="discovery-title">
              <div>
                <ChapterLabel number="02">The Discovery</ChapterLabel>
                <h2 id="discovery-title">A landscape<br />of folds.</h2>
                <p className="chapter-description">Ridges called gyri and grooves called sulci form the contours of the cerebral surface. Rotate the reference model to see how those contours change from different viewpoints.</p>
                <Link className="text-action" to="/anatomy">Open Anatomy Explorer</Link>
              </div>
              <figure className="discovery-reference">
                <img src={anatomyPath + 'brain.webp'} alt="Reference cortex showing the ridges and grooves of the cerebral surface" width="720" height="640" loading="lazy" />
                <figcaption>FreeSurfer fsaverage5 reference cortex</figcaption>
              </figure>
            </section>
          </div>
        </div>
        <section className="shell chapter-grid chapter-section editorial" id="intelligence" aria-labelledby="intelligence-title">
          <div className="chapter-copy">
            <ChapterLabel number="03">The Intelligence</ChapterLabel>
            <h2 id="intelligence-title">From image<br />to <em>outline.</em></h2>
            <p className="chapter-description">NeuroVision’s segmentation baseline outlines regions on individual MRI slices. Researchers compare those outlines with reference annotations to study where the model agrees, misses regions, or marks additional pixels.</p>
            <Link className="text-action" to="/research">Open Research Lab</Link>
          </div>
          <SliceComparison />
        </section>
        <section className="shell chapter-grid chapter-section workspace" id="workspace" aria-labelledby="workspace-title" tabIndex={-1}>
          <div className="chapter-copy">
            <ChapterLabel number="04">Enter the Workspace</ChapterLabel>
            <h2 id="workspace-title">MRI analysis<br /><em>workspace.</em></h2>
            <p className="chapter-description">Open the research workspace to check service and model availability, upload a compatible MRI slice, and inspect segmentation results.</p>
            <div className="workspace-actions">
              <Link className="primary" to="/workspace">Open MRI workspace <span aria-hidden="true">↗</span></Link>
              <a className="text-action" href="#workspace-preview">View the workspace concept <span aria-hidden="true">↘</span></a>
            </div>
          </div>
          <div className="workspace-preview" id="workspace-preview" tabIndex={-1}>
            <SliceComparison preview />
            <div className="workspace-inspector"><span>Analysis inspector</span><p>Image and outline</p><p>Region measurements</p><p>Model details</p></div>
          </div>
        </section>
      </main>
      <footer className="shell footer">
        <a href="#arrival" aria-label="NeuroVision, back to Arrival">NEUROVISION ↑</a>
        <p>Research and education only. Do not use for clinical decisions.</p>
        <a href="/anatomy/NOTICE.txt">Anatomy credits</a>
      </footer>
    </div>
  );
}
