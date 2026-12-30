# Visual work check

Check one visual question about one exact before/after pair using fixed observations and OpenCV analysis. Applies to 3D renders, 2D images, UI screenshots, SVG/renderer output, and video frames.

## Use

After copying this directory's contents into `visual-work-check` under your Pi skills directory, reload Pi with `/reload`, then invoke:

```text
/skill:visual-work-check
```

Requirements: Python 3.11+ and `uv`. Dependencies are declared inline; no global OpenCV installation is needed.

From this skill directory:

```bash
uv run scripts/visual_compare.py BEFORE.png AFTER.png \
  --report check-report.json \
  --contact-sheet check-contact.png \
  --difference-image check-difference.png \
  --thresholds examples/thresholds.json
```

For opaque images with foreground masks, add `--reference-mask` and `--candidate-mask`. For paired RGBA images, `--alpha-threshold` defaults to 127. See `references/analyzer.md` for metric domains, output contracts, and exit codes. See `references/adapters.md` for host-specific capture guidance.

The skill guides the model and bundles an analyzer. It does not control the host tool or provide security enforcement. Pixel metrics do not establish aesthetic approval, topology, exact solid intersections, accessibility, or temporal correctness.
