# Verification

Command run from the skill build directory:

```bash
UV_CACHE_DIR="$PWD/.uv-cache" uv run tests/test_cli.py
```

Result: **12 tests run, 12 passed**.

The suite exercises the public CLI with disposable synthetic images. It covers known IoU/FP/FN/chamfer values, identical and differing opaque images, mixed RGB/RGBA inputs, explicit masks, alpha thresholds, RGB domains, threshold pass/fail, malformed inputs, shape and empty-mask errors, input-overwrite protection, deterministic reports and input hashes, and bounded contact-sheet/difference outputs.

Additional review changes before installation:

- Added explicit `--alpha-threshold` handling instead of treating every nonzero alpha value as foreground.
- Added SHA-256 identities for explicit masks and threshold files in reports.
- Added regression tests for both behaviors; the new tests failed before the implementation changes and pass afterward.

Not verified: real Blender, image-editor, UI, SVG, or video host sessions; aesthetic judgment; geometry/topology/exact intersection checks; cross-tool determinism. The skill and CLI are advisory workflow aids, not a security boundary.
