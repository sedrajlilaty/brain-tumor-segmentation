# NeuroVision AI Design System

## FE-000 · The Neural Observatory

Obsidian & Jade is the approved identity. The Observatory opens with the human cerebral surface and leads into the research methods behind MRI segmentation. Cerebrarium informed the emphasis on anatomical detail, camera movement and scientific storytelling. See [Cerebrarium’s atlas production notes](https://cerebrarium.com/how-its-made/).

### Visual language

| Role | Treatment |
| --- | --- |
| Obsidian | `#101411` base with matte green-black instrument surfaces |
| Jade | `#A6E9BA` actions, focus outlines, chapter labels and anatomical rim light |
| Text | `#EBEEE3` primary, `#AAB8AD` secondary |
| Dividers | `#35423A` thin architectural rules and instrument borders |
| Typography | Oversized serif headings, system sans body, monospace annotations |
| Composition | Asymmetric opening, one anatomical focal object, negative space and faint organic paths |

Use fine lines as instrument framing. Set body text at 16px or larger. Keep controls and explanatory captions visible outside the canvas. Use native focus outlines supplemented by a Jade ring.

### Landing chapters

1. **The Arrival** places the workspace link and research-use limit beside the brain viewer.
2. **The Discovery** explains cortical folds. The browser scrolls normally while the camera changes angle.
3. **The Intelligence** describes slice-based segmentation and comparison with reference masks.
4. **Enter the Workspace** leads to the live research workflow and offers a separate link to the synthetic workspace preview.

### Interaction specifications

- Fine mouse pointers reveal a softly interpolated Jade spotlight and activate the neural field. The spotlight loop stops once the cursor settles. The native cursor stays available, and only the inner action indicator shifts.
- A viewport-gated React Three Fiber scene shows an interactive generic reference brain with idle rotation, illustrative lighting, click-to-focus, drag orbit, two-finger pinch, modifier-wheel zoom, reset and fullscreen where supported.
- The focused viewer accepts arrow keys to orbit, plus/minus to zoom, Enter to focus and Home to reset. Native buttons provide camera shortcuts and a motion toggle. Plain mouse-wheel input is reserved for page scrolling.
- GSAP ScrollTrigger reads document progress across Arrival and Discovery. Camera easing runs in the viewer’s frame loop. Touch, reduced motion, missing 3D support and context loss have explicit handling. Reduced motion turns off automatic motion and uses immediate camera actions.
- The static WebP comes from the same mesh. The scene pauses outside the viewport or in a hidden tab, caps the initial render scale and lowers it when frame timing warrants it.

### Anatomy and research boundaries

The generic fsaverage pial surfaces illustrate cerebral folds and use stylized lighting. Patient MRI analysis and the reference model are separate experiences. Use source-derived labels only. Anatomical layer isolation needs verified separately registered structures. Exploded views can imply false spatial relationships, and clipping can expose artifacts on open surfaces. Transparency needs a legibility and performance review. The HCP1065 population-averaged streamlines are a candidate for fiber imagery. Before integration, verify the license of the exact download, confirm registration with the chosen anatomy and validate the representation. See the [DSI Studio atlas release](https://brain.labsolver.org/hcp_trk_atlas.html). Guided camera tours can use curated views with explicit playback controls. See [anatomy provenance](frontend/public/anatomy/NOTICE.txt).

### FE-000R · Neural Awakening

Arrival uses an edge-to-edge atmospheric backdrop and a seam-free WebGL stage. Discovery brings the desktop camera closer as the page scrolls and explains gyri and sulci. Chapter 03 uses a keyboard-operable comparison of a synthetic teaching slice with its hand-defined outline. Chapter 04 previews the analysis workspace with the same synthetic example. The Arrival action leads to Chapter 04.

The cortical renderer uses rough satin, a pale neutral key, a restrained jade rim and a lower-intensity pointer fill. The satin approach gives softer highlights and clearer fold edges than the previous glossy treatment. Frosted transmission was considered as an alternative and would require additional render work and expose overlapping surfaces on this cortical-only asset. The original fsaverage5 mesh, poster, license and checksum notices remain the reference.

Neural Awakening is a decorative Canvas 2D layer behind the anatomy and headings. A seeded layout builds curved dendrite-inspired branches, irregular cell bodies and connected Bézier fibers on resize. The dormant paths are rasterized once into a backing canvas. Pointer proximity reveals bodies and progressively extends highlights along branches. Bounded moving pulses follow cached connections, activation decays after the pointer moves, and a background click can trigger a local ripple. The field expresses visual motion for the exhibition. It represents artistic imagery only.

The field uses a bounded render resolution and cancels its animation on blur, document hiding, viewport exit or unmount. Touch and reduced-motion profiles show a sparse static layer. Touch controls use 44-pixel targets on mobile. The hero keeps a native scroll path through the stage, with the existing orbit, pinch, modifier-wheel, focus and fullscreen behavior. Palette spot checks measured 8.71:1 for body text against the bright hero background token, 7.95:1 for viewer copy and 11.77:1 for primary action text. Keep focus rings and accessible names when refining controls.

### FE-000R2 · Responsive landing composition

- Use shared landing gutters of 16–80 px, an 87 rem content cap, a two-column chapter grid, and 32–88 px of chapter padding driven by viewport height. Keep each chapter label, title, explanation, and links in a single copy column.
- Size desktop Arrival from the small viewport height minus the masthead, with a 52 rem cap. Limit headline size by both viewport axes. Allow the row to grow with its contents. Reserve room for the live viewer instructions, controls, and credit independently of the canvas.
- Share the sticky reference viewer across Arrival and Discovery in split layouts. At 58 rem and below, stack Arrival with the live viewer, then show the existing reference render with Discovery. At 44 rem and below, stack all chapter content and keep both chapter links visible in the masthead.
- Bound Chapter 03's square exhibit by the available column and a viewport-derived 420–560 px desktop range. Both source layers use the same contained image rectangle. The native range control stays below the image, and the decorative divider marker stays inside the image at the endpoints.
- Give Chapter 04 a direct primary action to the research application, a secondary preview anchor, and a compact footer with the research-use limitation and anatomy attribution. Use natural document scrolling. Chapter entrances use an opacity-only effect where supported and honor reduced motion.

Chrome verification measured the complete first-screen composition at all five requested desktop sizes and found zero document overflow at all ten requested sizes and both native zoom levels. See [the verification script](frontend/verification/landing-composition.mjs) and the local captures under `outputs/fe-000r2/`.

## FE-002R · Application and Neural Analysis Studio

The internal application uses variable Geist, with Segoe UI and system sans-serif fallbacks. The Neural Observatory retains its editorial typography. The bundled Latin WOFF2 comes from the pinned `@fontsource-variable/geist@5.3.0` distribution. Its SHA-256 is `19f9c92546aa300c312235e3125af1b81394d8db9a4bc4a425cd5b641d2d54e1`. [Fontsource release](https://www.npmjs.com/package/@fontsource-variable/geist/v/5.3.0), [bundled SIL Open Font License](frontend/public/fonts/Geist-OFL.txt).

| Token or element | Treatment |
| --- | --- |
| `--app-title` | 28–34 px desktop and 24–28 px mobile, 630 weight, 1.1 line height |
| `--app-section`, `--app-body`, `--app-small` | 18 px section headings, 15 px body, 12 px technical labels |
| Numerical text | Monospace for measurements, image coordinates, scale, and execution data |
| `--app-gutter`, `--app-radius` | Responsive 12–28 px page padding and 5 px instrument corners |
| `--app-surface`, `--mri-night` | Matte #131A16 surfaces and neutral near-black #090B0A imaging stage |
| Desktop rail | 100dvh grid with independent main scroll. Brand and service controls stay anchored, and navigation can scroll on short viewports. Use the existing bottom navigation on mobile. |
| Workspace header | Workspace breadcrumb, title, file name, replace, analyze, cancellation, and export controls. Let actions wrap at narrow widths. |
| Analysis summary | Returned positive pixel percent and count, connected component count, and inference duration |
| Image stage | Single, Dual, and Quad arrangements. CSS size containers derive aspect-preserving fit from pane dimensions. Shared zoom and normalized pan synchronize image coordinates across panes. Explicit zoom can crop. |
| Comparison and export | Original FLAIR under the returned overlay, with opacity and split controls. PNG links download the original response bytes. |
| Inspector | Desktop scroll region with mask distribution and disclosures for region bounds, uncalibrated scores, and execution details. Region selection highlights backend bounds across panes. The inspector moves below the viewer on tablet and mobile. |
| Research Lab | Original, split, and teaching outline modes. The decoded original image supplies dimensions, mean luma, and a 16-bin luminance histogram. The outline is hand-defined educational data. |

Desktop viewer controls use a 34 px minimum, with 44 px targets on coarse pointers and mobile. Use the rail easing curve with a 230 ms workspace transition and 150–180 ms fades for results and errors. Reduced motion removes animated cues. Keep the restrained near-black background and ensure zoom, reset, pan, fullscreen, export, and comparison remain operable with a keyboard.

### Brand review

The standalone SVG concepts are the [Neural Monogram](frontend/public/brand/monogram.svg), [Cortical Lens](frontend/public/brand/lens.svg), and [Neural Signature](frontend/public/brand/signature.svg). Open an internal route with `?brand=monogram` to reveal the concept picker, or use `?brand=lens` or `?brand=signature` to open those concepts directly. The Monogram is the preferred internal review preview. The desktop rail uses a mixed-case wordmark, the collapsed rail uses the mark, and the mobile header uses the compact lockup. [Monochrome](frontend/public/brand/monochrome.svg), [landing](frontend/public/brand/landing-preview.svg), and [favicon](frontend/public/brand/favicon-preview.svg) variants are review assets pending approval.

The mark scales gradually up to 1.25 within a 66 px proximity radius. Translation follows the pointer with restrained strength and smooth return. A localized Jade glow and brief activation pulse reinforce proximity. The mark transforms inside a fixed anchor. Touch and reduced motion retain the resting mark and focus feedback.

For the cortical viewers, fit the centered GLB vertex sphere against the tighter camera half-angle with a 10% screen-space margin. Measure the actual canvas on resize. Keep landing scroll travel inside the fitted range and let explicit camera exploration zoom closer. Reset restores the resting distance.

### Local preview and verification

From the repository root with Node.js 20.19+ on the 20.x line or Node.js 22.12+, and Chrome for browser checks:

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run preview -- --host 127.0.0.1 --port 4173
```

The FE-000 install used legacy peer mode while npm was resolving the optional React Native and Expo peers of React Three Fiber. A fresh FE-000R installation with the existing lockfile resolved the same 151 packages using the standard npm ci command. Use that command in CI as well. There is no frontend CI workflow in this checkout.

In another terminal, run the browser checks. The test command preserves the existing review captures. Run the verification scripts directly to regenerate the screenshots, measurements, and recording.

```powershell
npm.cmd --prefix frontend test
node frontend/verification/check.mjs
node frontend/verification/record.mjs
```

### Run the application with FastAPI

Use separate PowerShell terminals from the repository root. For liveness and discovery without a checkpoint, install the lightweight serving dependencies and start FastAPI:

```powershell
python -m venv .venv-backend
.\.venv-backend\Scripts\python.exe -m pip install -r backend/requirements.txt
Remove-Item Env:NEUROVISION_CHECKPOINT -ErrorAction SilentlyContinue
.\.venv-backend\Scripts\python.exe -B -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

For readiness with a trusted local checkpoint, use the existing research environment with its ML dependencies and the serving requirements. When the two environments are kept separate, the following command adds the lightweight environment's packages after the research environment's packages:

```powershell
$env:NEUROVISION_CHECKPOINT = 'models/baseline_resnet18_v1/best_model.pth'
$env:NEUROVISION_MODEL_DEVICE = 'cpu'
$env:OMP_NUM_THREADS = '1'
.\.venv\Scripts\python.exe -B -c "import sys; sys.path.append('.venv-backend/Lib/site-packages'); import uvicorn; uvicorn.run('backend.app.main:app', host='127.0.0.1', port=8000)"
```

In the frontend terminal:

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173/workspace`. The default Vite upstream is `http://127.0.0.1:8000`. Preview uses the same proxy configuration. For application browser checks, run the model-ready backend on 8000, a second lightweight instance without a checkpoint on 8001, and leave 8002 unused. Build once and start three production previews in separate terminals:

```powershell
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run preview -- --host 127.0.0.1 --port 4173 --strictPort
```

```powershell
$env:NEUROVISION_API_PROXY_TARGET = 'http://127.0.0.1:8001'
npm.cmd --prefix frontend run preview -- --host 127.0.0.1 --port 4174 --strictPort
```

```powershell
$env:NEUROVISION_API_PROXY_TARGET = 'http://127.0.0.1:8002'
npm.cmd --prefix frontend run preview -- --host 127.0.0.1 --port 4175 --strictPort
```

Run `npm.cmd --prefix frontend test` for the landing regression suite and `npm.cmd --prefix frontend run test:application` for internal navigation and API checks. The application suite writes local desktop and mobile captures under `frontend/verification/fe-001/`.

With the production previews above running, regenerate the FE-002 visual assets using the local research environment:

```powershell
$env:OBSERVATORY_URL = 'http://127.0.0.1:4173'
$env:OBSERVATORY_NO_MODEL_URL = 'http://127.0.0.1:4174'
.\.venv\Scripts\python.exe -B frontend/verification/prepare-workspace-fixtures.py
node frontend/verification/workspace.mjs
node frontend/verification/studio.mjs
node frontend/verification/anatomy.mjs
node frontend/verification/rail.mjs --record
```

The FE-002R workspace and studio scripts write screenshots, measurements, and the workflow recording under `outputs/fe-002r/`. The anatomy script captures the current viewer for comparison with archived anatomy captures. Shareable MRI evidence uses synthetic TIFFs. Capture checks use Chromium with desktop, tablet, and phone profiles.

### Anatomy redistribution

Nilearn identifies its bundled pial surfaces as the FreeSurfer fsaverage5 template. Part B of the FreeSurfer agreement permits use, modification, display, and redistribution within MGH's rights and subject to its conditions. Ship the GLB and WebP with the anatomy notice and full license, including when either is distributed separately. Preserve source attribution, mark the conversion and rendering as derivatives, and include the license terms in accompanying documentation. See the [Nilearn dataset description](https://nilearn.github.io/dev/modules/description/fsaverage5.html), [FreeSurfer agreement](frontend/public/anatomy/FreeSurfer-LICENSE.txt), and [asset notice](frontend/public/anatomy/NOTICE.txt).

## FE-002 · Neural Rail motion

The Obsidian rail expands to 13.25 rem and collapses to 4.5 rem. Desktop icons keep their horizontal anchor. On narrow screens, Workspace, Anatomy, and Models occupy the bottom bar. More reveals Research Lab and About. The fixed bar reserves space for the device safe area and document content.

| Token | Timing | Use |
| --- | --- | --- |
| `--rail-ease` | `cubic-bezier(.22, 1, .36, 1)` | Shared easing for sliding and translation |
| `--rail-slide` | 320 ms | Router-driven Jade indicator and active surface |
| `--rail-layout` | 300 ms | Rail width, label translation, and brand proximity easing |
| `--rail-hover` | 180 ms | Spotlight fade, icon color and lift, label opacity |
| `--rail-press` | 75 ms | Icon press feedback |
| `--rail-popup` | 160 ms | Tooltip and More disclosure |
| `--rail-route-ms` | 180 ms | Content entrance from 4 px below at 78% opacity |

The local Jade spotlight uses a 90 px radius and follows a fine mouse pointer through item-level CSS coordinates. Links contain the illumination within their own bounds. Desktop icons lift 1 px and scale to 1.08 on hover. Press feedback scales icons to .93. Touch keeps press feedback and skips pointer illumination and hover transforms.

Give each destination an accessible name and a visible focus outline. In collapsed mode, pointer hover and keyboard focus reveal the destination tooltip. More uses a disclosure button, keeps hidden links inert, and restores focus to the trigger on Escape. Reduced motion removes animated travel, scale, spotlights and content entrances while retaining static route, focus and press colors. The workspace keeps its component identity across internal routes.

Run `node frontend/verification/rail.mjs --record` against the production preview to verify the rail and write the local `outputs/fe-002r/neural-rail.webm` recording. The rail check covers workspace identity and resizing. The workspace suite covers live analysis.

## FE-002R · Model Intelligence and About

The research routes share the existing shell and scroll container. They load their own route bundle. Keep the desktop Neural Rail anchored and use the existing fixed bottom navigation on mobile. The MRI workbench retains its separate viewport layout.

| Shared element | Treatment |
| --- | --- |
| Spacing | Use 4, 8, 12, 16, 24 and 32 px tokens. Cap the reading area at 78 rem and use 16–32 px surface padding. |
| Surfaces | Matte Obsidian page, raised instrument sections and recessed chart and architecture figures. Use Jade for active controls and a warm marker for historical checkpoints. |
| Section content | Use compact headings and monospace technical labels. Use tabular monospace figures with units and plain-language descriptions. Stack chart and editorial grids on narrow screens. |
| Data visualization | Use fixed axes with labels, recorded sample dots and interrupted lines across missing epochs. Pair color with dashed training lines, exact values, and a labeled native epoch slider. |
| Architecture | Use the actual ResNet18 feature stages, identity center and five decoder blocks. Show four dashed skip paths. Adjacent native buttons expose the same stage explanation through hover, focus and activation. |
| Feedback | Use a visible Jade focus outline and a color change on press. Fine mouse pointers illuminate the architecture surface locally. Section entrances are finite, staggered and disabled with reduced motion. Native disclosures retain keyboard behavior. |
| Editorial visuals | Reuse the existing monogram and fsaverage5 WebP with the derivative attribution and FreeSurfer license. The About route uses static imagery. |

### Historical data provenance and regeneration

[Snapshot v1](frontend/src/baseline-research.v1.json) is an allowlisted research summary for Baseline V1. Its test metrics come from local `outputs/baseline_resnet18_v1/test_metrics.json`. Its epoch values and recorded learning-rate updates come from `outputs/baseline_resnet18_v1/training_history.csv`. Dataset totals, split counts, parameter count, early stopping, and aggregate failure values come from [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md). The saved aggregate outputs in the [evaluation notebook](notebooks/04_model_evaluation.ipynb) corroborate the documented slice failures and patient Dice statistics. CPU and CUDA wall-clock figures come from the local benchmark table in [PROGRESS.md](PROGRESS.md). The [dataset release](https://www.kaggle.com/datasets/mateuszbuda/lgg-mri-segmentation) lists the license and TCIA provenance.

From the repository root, run `python frontend/verification/export-research.py` with the saved baseline artifacts present. The exporter reads named fields only and fails if required sources are missing. It does not run inference, training, or evaluation. Review any snapshot change before sharing it. The frontend uses the checked snapshot independently of service availability, while live registry status, version, input contract and configuration come from `GET /api/v1/models`. Individual patient data and binary research artifacts are excluded from the snapshot.

Run `node frontend/verification/model-about.mjs` against the production preview with a running Baseline V1 service to regenerate viewport and full-page screenshots plus the interaction recording in `outputs/fe-002r/model-about/`. The desktop full-page capture expands the scroll container only for the archival image.

## FE-003AR · Research Command Center

`/dashboard` uses the shared Geist typography, Obsidian instruments, Jade focus treatment, and Neural Rail. The opening pairs a compact title with the MRI Workspace action. A ruled overview strip pairs compact line icons with large, aligned participant, case, and 14-day run totals. The wide activity instrument and narrow system and workflow column sit above a case list and dated timeline. Tablet and phone layouts stack the sections. On mobile, Command Center is available from More.

The overview, daily runs, case codes and timeline come from a fixed synthetic snapshot. Synthetic labels appear with the totals, chart, imaging previews and timeline. Case rows use the same approved illustrative synthetic slice and present fixture metadata as read-only text. The System status panel uses a Live backend label for readiness and registry fields, including name, version, input shape, dtype and channel order. Model Intelligence links to Historical model evidence. Empty, loading and failed snapshot views leave system status and workflow routes available.

The chart offers 7- and 14-day windows. Hover, focus, or tap a bar to inspect its exact date and count in the readout. Tab enters the active bar. Left and Right inspect adjacent days, and Home and End jump to the first and last day. Preserve the visible focus ring and selected bar highlight. The readout follows the inspected column above the plot and clamps to the plot edges. Selected bars use a lighter fill and column highlight. Fine mouse movement lights the chart surface. Reduced motion removes the entrance, range transition, pointer illumination and workflow arrow motion.

Run `node frontend/verification/dashboard.mjs` with the three production previews described above, a Vite development server for repository test injection, and the synthetic workspace TIFF generated by `prepare-workspace-fixtures.py`. The script writes desktop, tablet and mobile screenshots and a WebM to `outputs/fe-003ar/after/`. The FE-003A screenshots are preserved in `outputs/fe-003ar/before/` for comparison. Use `--no-artifacts` for verification alone. Set `OBSERVATORY_DEV_URL` when the development server uses a port other than 5173.
