# Host adapters

Use the host tool to produce observations; this skill does not control the host. In every adapter, preserve the approved baseline and record the exact export path, frame/view, dimensions, color mode, and relevant settings.

## Blender / 3D renders

Fix camera, scene frame, resolution percentage, viewport/render visibility, lighting, world, color management, film/transparency, samples/seed where applicable, and file format. Render the approved baseline and candidate through the same camera and output settings. Use RGBA with transparent film when object silhouette is the question; otherwise treat the image as an opaque full frame. Inspect crops around the changed surface/silhouette. Run mesh, normal, manifold/topology, and exact intersection checks separately.

## 2D image editors

Fix canvas size, zoom-independent export dimensions, color profile, layer visibility, background, and export format. Export the actual flattened artifact rather than comparing differently cropped editor screenshots. For object checks, export explicit single-channel foreground masks with identical canvas dimensions, or use RGBA transparency in both images. Inspect edges, text, and affected regions at full resolution.

## UI screenshots

Fix viewport/window size, device scale factor, OS/browser theme, locale, content/state, scroll position, cursor/focus, animations, and capture timing. Compare screenshots of the same UI state except for the intended change. Opaque screenshots receive full-frame color diagnostics only; do not call the whole UI an object. Crop the changed component and its surrounding layout, and keep accessibility/DOM/responsive checks separate.

## SVG / renderers

Fix SVG/viewBox dimensions, renderer and version, viewport, fonts/assets, background, color management, and output pixel dimensions. Rasterize both source revisions with the same renderer and settings. Compare the exported rasters, not merely source text. Use alpha in both outputs or matching explicit masks for silhouette questions; inspect thin strokes and font rendering in crops.

## Video frames

Fix source time/frame index, decode/seek method, color range, resolution, and frame-export format. Extract the exact same frame index from baseline and candidate; do not compare merely nearby timestamps. Repeat for each questioned frame and keep motion/temporal checks separate. A final held-out frame can test whether iteration generalized beyond the frames used for tuning.
