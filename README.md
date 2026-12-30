# visual-work-check

A portable Pi skill for checking visual iterations with fixed before/after observations and OpenCV analysis. It applies to 3D renders, 2D images, UI screenshots, SVG/renderer output, and video frames.

## Repository layout

```text
skills/visual-work-check/  Exact installable payload; copy this directory into a skills directory.
tests/                     Repository-only automated tests for the analyzer.
evals/                     Repository-only evaluation guidance and development records.
```

The installable payload contains no machine-specific paths, development reports, tests, or evaluation records.

## Install

Copy the `skills/visual-work-check/` directory into your Pi skills directory, resulting in `~/.agents/skills/visual-work-check/` or a project-local `.agents/skills/visual-work-check/`.

Reload Pi with `/reload`, then invoke:

```text
/skill:visual-work-check
```

Requirements for analyzer use: Python 3.11+ and `uv`. Python dependencies are declared inline; no global OpenCV installation is needed.

## Analyzer

From the installed skill directory:

```bash
uv run scripts/visual_compare.py BEFORE.png AFTER.png \
  --report check-report.json \
  --contact-sheet check-contact.png \
  --difference-image check-difference.png \
  --thresholds examples/thresholds.json
```

For opaque images with foreground masks, add `--reference-mask` and `--candidate-mask`. For paired RGBA images, `--alpha-threshold` defaults to 127. See `skills/visual-work-check/references/analyzer.md` for metric domains, output contracts, and exit codes.

## Tests

From the repository root:

```bash
uv run tests/test_cli.py
```

The tests use disposable synthetic images and exercise the public analyzer CLI. They do not test real host-tool adapters, aesthetic quality, geometry correctness, or agent compliance.

## Evaluation

See `evals/README.md` for the host-adapter evaluation matrix and `evals/development-record.md` for the historical analyzer development record. Real Blender, image-editor, UI, SVG, and video sessions require separate evaluation; synthetic analyzer tests are not substitutes.

## Scope and limits

The skill guides the model and bundles an analyzer. It does not control the host tool or provide security enforcement. Pixel metrics support inspection but do not establish aesthetic approval, topology, exact solid intersections, accessibility, or temporal correctness.
