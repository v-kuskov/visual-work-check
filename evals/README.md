# Host-adapter evaluations

Analyzer unit tests use synthetic images. Host-adapter evaluations must exercise the real tool and preserve an approved baseline in a disposable project.

## Required evaluation record

For each adapter, record:

- Host tool and version, operating system, and relevant hardware/render backend.
- Disposable source artifact and content hash before evaluation.
- Exact capture/export command and fixed settings.
- Approved baseline observation and candidate observation paths and hashes.
- Visual question, invariants, thresholds chosen before candidate inspection, and domain-specific checks.
- Analyzer command, compact summary, full report path, and inspected previews/crops.
- Passed, failed, and not-run checks, including capture differences and uncomputed metrics.
- Confirmation that the evaluated source was not modified by observation commands.

Do not place machine-specific paths, local usernames, private artifacts, or one-time development logs in `skills/visual-work-check/`.

## Adapter matrix

| Adapter | Required observations | Separate domain checks | Not established by pixel metrics |
|---|---|---|---|
| Blender / 3D | Same camera, frame, resolution, lighting, color management, sampling, and RGBA/opaque export | Mesh validity, normals, topology, designated geometry/intersection checks | Aesthetic quality, manifoldness, exact solid containment/intersection |
| 2D image editor | Same canvas, flattened export dimensions, layer visibility, color profile, background, and format | Source/layer semantics and intended edit review | Layer correctness, text legibility at every size, aesthetic approval |
| UI | Same viewport, scale, theme, locale, state, scroll, focus, animation timing, and capture method | DOM/accessibility/responsive behavior and real user path | Accessibility, semantic correctness, cross-device layout |
| SVG / renderer | Same SVG/viewBox, renderer/version, viewport, fonts/assets, background, and raster dimensions | Source validity and font/asset availability | Cross-renderer visual equivalence, exact vector geometry |
| Video | Same frame index, seek/decode method, color range, resolution, and export format | Temporal/motion review and additional frames | Motion smoothness, encoding quality across players, full-video correctness |

## Minimum negative evaluations

Each applicable adapter should demonstrate that:

- A changed candidate produces a visible or measured difference.
- A shape or capture-contract mismatch is rejected rather than silently aligned.
- Missing foreground information produces `not_computed` silhouette metrics rather than treating an opaque frame as an object.
- Empty or invalid masks fail clearly.
- A configured threshold can fail with exit 1.
- Previews remain bounded and do not participate in acceptance metrics.
- A later artifact edit invalidates the earlier report by hash comparison.

These are evaluation requirements for repository maintainers, not commands that the user-facing skill claims to have already run.
