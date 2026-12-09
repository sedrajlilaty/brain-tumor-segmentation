import { createRoot } from 'react-dom/client';
import { BrainViewer } from './BrainViewer';
import { useSpotlight } from './spotlight';
import { NeuralField } from './NeuralField';
import { SliceComparison } from './SliceComparison';
import './style.css';

function App() {
  useSpotlight();
  return (
    <>
      <a className="skip" href="#arrival">Skip to content</a>
      <header className="shell masthead">
        <a className="brand" href="./" aria-label="NeuroVision home"><span className="brand-mark" aria-hidden="true" />NEUROVISION</a>
        <nav aria-label="Main navigation">
          <a href="#discovery">Anatomy</a><a href="#intelligence">Research</a>
        </nav>
        <a className="header-action" href="#workspace">Workspace <span aria-hidden="true">↗</span></a>
      </header>
      <main>
        <div className="immersive"><NeuralField /><div className="shell opening">
          <section className="arrival" id="arrival" tabIndex={-1}>
            <p className="eyebrow"><span>01</span> The Arrival</p>
            <h1>The Neural<br /><em>Observatory.</em></h1>
            <p className="intro">Explore the folds of the human brain and the science of seeing structure in MRI.</p>
            <a className="primary" href="#workspace">Enter the workspace <span aria-hidden="true">↗</span></a>
            <p className="research-note">For education and research only.</p>
          </section>
          <BrainViewer />
          <section className="discovery" id="discovery">
            <p className="eyebrow"><span>02</span> The Discovery</p>
            <h2>A landscape<br />of folds.</h2>
            <p>Ridges called gyri and grooves called sulci form the contours of the cerebral surface. Rotate the reference model to see how those contours change from different viewpoints.</p>
          </section>
        </div></div>
        <section className="shell editorial" id="intelligence">
          <p className="eyebrow"><span>03</span> The Intelligence</p>
          <div>
            <h2>From image<br />to <em>outline.</em></h2>
            <p>NeuroVision’s segmentation baseline outlines regions on individual MRI slices. Researchers compare those outlines with reference annotations to study where the model agrees, misses regions, or marks additional pixels.</p>
          </div>
          <SliceComparison />
        </section>
        <section className="shell workspace" id="workspace" tabIndex={-1}>
          <div className="workspace-copy"><p className="eyebrow"><span>04</span> Enter the Workspace</p>
          <h2>MRI analysis<br /><em>workspace.</em></h2>
          <p>This milestone previews the workspace. MRI upload, segmentation results, and image comparison are planned for later releases.</p>
          <a className="text-action" href="#workspace-preview">View the workspace concept <span aria-hidden="true">↘</span></a></div>
          <div className="workspace-preview" id="workspace-preview" tabIndex={-1}><SliceComparison preview /><div className="workspace-inspector"><span>Analysis inspector</span><p>Image and outline</p><p>Region measurements</p><p>Model details</p></div></div>
        </section>
      </main>
      <footer className="shell footer"><a href="#arrival">NEUROVISION ↑</a><p>Research and education only. Do not use for clinical decisions.</p><a href="./anatomy/NOTICE.txt">Anatomy credits</a></footer>
    </>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
