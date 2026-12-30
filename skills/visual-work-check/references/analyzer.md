# Analyzer reference

Run from the skill directory (the directory containing `SKILL.md`):

```bash
uv run scripts/visual_compare.py BEFORE.png AFTER.png \
  --report check-report.json \
  --contact-sheet check-contact.png \
  --difference-image check-difference.png \
  --thresholds examples/thresholds.json
```

For opaque images with explicit foreground masks:

```bash
uv run scripts/visual_compare.py BEFORE.png AFTER.png \
  --reference-mask BEFORE-mask.png --candidate-mask AFTER-mask.png \
  --report check-report.json
```

The only analysis seam is one reference/candidate pair. There are no init, accept, reject, or state commands. Python dependencies are declared inline with PEP 723 (`numpy`, `opencv-python-headless`) and `uv` resolves them. Use disposable/output directories appropriate to the host task; do not overwrite either input.

## Inputs and acceptance integrity

- Inputs must be readable 8-bit RGB/RGBA images with identical height and width. Alpha is used only when both images have it; a mixed RGB/RGBA pair receives full-frame RGB diagnostics and no silhouette metrics.
- When **both** images have alpha, `alpha > --alpha-threshold` is each boolean foreground mask; the default threshold is 127 and valid values are 0–255. RGB MAE uses the nonempty alpha intersection. Transparent RGB values outside that domain do not affect MAE.
- Without paired alpha, `--reference-mask` and `--candidate-mask` must be supplied together. Each must be a readable, same-size, single-channel 8-bit image; zero is background and nonzero is foreground. Explicit masks are rejected when both images supply alpha, avoiding two competing foreground definitions.
- Without alpha or explicit masks, RGB diagnostics cover the full frame and silhouette metrics are `null` with `silhouette_status: "not_computed"`. The analyzer never pretends an opaque frame is an object.
- Empty masks, an empty foreground union/intersection, shape mismatches, invalid images/masks, nonfinite metrics, and malformed/unavailable thresholds are integrity errors.
- Acceptance uses original pixels only: no automatic registration, alignment, resizing, cropping, or warping. Preview scaling is solely for requested inspection images. Report/contact-sheet/difference outputs may not overwrite any image, mask, or thresholds input.

## Metrics

- `rgb_mae`: mean of per-channel absolute RGB differences over all channels and pixels in the documented domain. Domain is `alpha_intersection` when both inputs have alpha; otherwise `full_frame` (including when explicit masks are present). Units are 8-bit channel levels, 0–255. `rgb_mae_pixel_count` records the domain size.
- `rgb_changed_pixel_count`: full-frame count of pixels with any RGB channel difference. `rgb_max_channel_difference`: full-frame maximum absolute channel difference.
- `mask_iou`: `|reference ∧ candidate| / |reference ∨ candidate|` for boolean foreground masks.
- `mask_fp_pixels`: candidate foreground outside reference; `mask_fn_pixels`: reference foreground outside candidate.
- `contour_chamfer_px`: symmetric contour distance in source pixels. A contour pixel is foreground with a background/outside 4-neighbor. Compute each contour pixel's Euclidean distance to the other contour with OpenCV `distanceTransform(..., DIST_L2, DIST_MASK_PRECISE)`, average each direction over its contour pixels, then average the two directional means. It is a pixel-grid diagnostic, not subpixel or exact geometry proof.

Silhouette values are `null` when no foreground representation exists. Do not replace them with zero.

## Thresholds

The optional JSON file is a nonempty object keyed by available metric names. Each value is a nonempty object containing finite numeric `min` and/or `max` bounds. Bounds are inclusive; `min` may not exceed `max`. Example: `{"mask_iou":{"min":0.98},"rgb_mae":{"max":2.0}}`. Thresholds are question-specific limits chosen before candidate inspection, not recommended universal values. An unavailable metric (for example `mask_iou` without masks) is an input error, not a pass. The bundled example intentionally contains only `rgb_mae`, so it also works for opaque images without masks.

## Outputs and exits

Stdout is one compact JSON object containing status, threshold status, RGB MAE, mask IoU, and report path; errors are compact JSON with an error message. The local report contains sorted, deterministic details, exact input paths and SHA-256 hashes for images plus any masks and threshold file, foreground domain and alpha threshold, all metrics, threshold checks, and visualization settings. It contains no arrays or base64.

- **0**: analysis completed; no thresholds configured (`not_run`) or all configured thresholds passed.
- **1**: analysis completed and at least one configured threshold failed. The report is still written.
- **2**: usage, input, output, or integrity error; do not treat the comparison as completed.

`--contact-sheet` writes reference/candidate panels (alpha composited over white for inspection). `--difference-image` writes absolute RGB channel difference amplified 4× and clipped for visibility. `--preview-max-size N` bounds each output's final maximum dimension, defaults to 1024, and accepts 1–4096. These previews can hide small details: inspect relevant original-resolution crops too. They never feed acceptance metrics.
