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
4. **Enter the Workspace** opens the FE-000 preview with clear availability messaging. A functional MRI workflow belongs to a later milestone.

### Interaction specifications

- Fine mouse pointers reveal a softly interpolated Jade spotlight and activate the neural field. The spotlight loop stops once the cursor settles. The native cursor stays available, and only the inner action indicator shifts.
- A viewport-gated React Three Fiber scene shows an interactive generic reference brain with idle rotation, illustrative lighting, click-to-focus, drag orbit, two-finger pinch, modifier-wheel zoom, reset and fullscreen where supported.
- The focused viewer accepts arrow keys to orbit, plus/minus to zoom, Enter to focus and Home to reset. Native buttons provide camera shortcuts and a motion toggle. Plain mouse-wheel input is reserved for page scrolling.
- GSAP ScrollTrigger reads document progress across Arrival and Discovery. Camera easing runs in the viewer’s frame loop. Touch, reduced motion, missing 3D support and context loss have explicit handling. Reduced motion turns off automatic motion and uses immediate camera actions.
- The static WebP comes from the same mesh. The scene pauses outside the viewport or in a hidden tab, caps the initial render scale and lowers it when frame timing warrants it.

### Anatomy and research boundaries

The generic fsaverage pial surfaces illustrate cerebral folds and use stylized lighting. Patient MRI analysis and the reference model are separate experiences. Use source-derived labels only. Anatomical layer isolation needs verified separately registered structures. Exploded views can imply false spatial relationships, and clipping can expose artifacts on open surfaces. Transparency needs a legibility and performance review. The HCP1065 population-averaged streamlines are a candidate for fiber imagery. Before integration, verify the license of the exact download, confirm registration with the chosen anatomy and validate the representation. See the [DSI Studio atlas release](https://brain.labsolver.org/hcp_trk_atlas.html). Guided camera tours can use curated views with explicit playback controls. See [anatomy provenance](frontend/public/anatomy/NOTICE.txt).

### FE-000R · Neural Awakening

Arrival uses an edge-to-edge atmospheric backdrop and a seam-free WebGL stage. Discovery brings the desktop camera closer as the page scrolls and explains gyri and sulci. Chapter 03 uses a keyboard-operable comparison of a synthetic teaching slice with its hand-defined outline. Chapter 04 previews the analysis workspace with the same synthetic example. The workspace link continues to land at the preview.

The cortical renderer uses rough satin, a pale neutral key, a restrained jade rim and a lower-intensity pointer fill. The satin approach gives softer highlights and clearer fold edges than the previous glossy treatment. Frosted transmission was considered as an alternative and would require additional render work and expose overlapping surfaces on this cortical-only asset. The original fsaverage5 mesh, poster, license and checksum notices remain the reference.

Neural Awakening is a decorative Canvas 2D layer behind the anatomy and headings. A seeded layout builds curved dendrite-inspired branches, irregular cell bodies and connected Bézier fibers on resize. The dormant paths are rasterized once into a backing canvas. Pointer proximity reveals bodies and progressively extends highlights along branches. Bounded moving pulses follow cached connections, activation decays after the pointer moves, and a background click can trigger a local ripple. The field expresses visual motion for the exhibition. It represents artistic imagery only.

The field uses a bounded render resolution and cancels its animation on blur, document hiding, viewport exit or unmount. Touch and reduced-motion profiles show a sparse static layer. Touch controls use 44-pixel targets on mobile. The hero keeps a native scroll path through the stage, with the existing orbit, pinch, modifier-wheel, focus and fullscreen behavior. Palette spot checks measured 8.71:1 for body text against the bright hero background token, 7.95:1 for viewer copy and 11.77:1 for primary action text. Keep focus rings and accessible names when refining controls.

### Later MRI workspace

Use steadier surfaces and compact motion. Preserve the MRI comparison slider, opacity control, zoom and pan, scientific crosshair, contextual inspector with connected-component selection, expandable panels, and fullscreen analysis. Present quantitative outputs in accessible non-tabular views where appropriate and show model performance editorially with evaluation context. Use supplied image orientation or physical spacing only when verified. Distinguish predictions from reference annotations and show the research-use limitation in the analysis view.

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

### Anatomy redistribution

Nilearn identifies its bundled pial surfaces as the FreeSurfer fsaverage5 template. Part B of the FreeSurfer agreement permits use, modification, display, and redistribution within MGH's rights and subject to its conditions. Ship the GLB and WebP with the anatomy notice and full license, including when either is distributed separately. Preserve source attribution, mark the conversion and rendering as derivatives, and include the license terms in accompanying documentation. See the [Nilearn dataset description](https://nilearn.github.io/dev/modules/description/fsaverage5.html), [FreeSurfer agreement](frontend/public/anatomy/FreeSurfer-LICENSE.txt), and [asset notice](frontend/public/anatomy/NOTICE.txt).
