---
name: visual-work-check
description: Compare approved before and candidate after observations for any visual work—Blender/3D renders, 2D edits, UI screenshots, SVG/renderer output, or video frames—with fixed capture settings, exact-pair OpenCV diagnostics, bounded visual inspection, and explicit pass/fail/not-run reporting. Use when checking a visual iteration without moving the baseline or hiding differences through alignment.
---

# Visual work check

Use this skill to check **one visual question about one exact before/after pair**. It is renderer-independent. Pi skills advise and bundle scripts; they cannot force the host tool or agent to execute them.

## Procedure

1. **Define the question and invariants.** Write the visual claim to check, the properties that must not change, and any domain/geometry checks that remain separate. Choose thresholds before seeing the candidate result. Done when another person can tell what would pass, fail, or remain unverified.
2. **Capture the approved before observation.** Save the exact approved baseline artifact and its source/settings. Obtain approval for that baseline; never replace it to make a candidate pass.
3. **Capture the candidate after observation with the host tool.** Keep camera, canvas, viewport, frame, lighting, color management, resolution, and export settings fixed unless the visual question explicitly concerns one of them. Record any unavoidable difference as a limitation. Done when both observations are the same kind, size, and frame and the candidate file is final for this check.
4. **Compare the exact pair.** Run the bundled analyzer from this skill directory; see `references/analyzer.md`. It performs no registration, alignment, resizing, cropping, or warping for acceptance. Supply alpha or explicit same-size masks only when they represent the intended foreground. Inspect the JSON metrics and full local report, then inspect the bounded contact sheet/difference image and relevant full-resolution crops.
5. **Iterate on the candidate.** For a failure, change the candidate or repeat the check with a newly justified question. Do not move the approved baseline, recapture it to hide a difference, or relax thresholds to make that failure pass. If the question or capture conditions genuinely change, start a new explicitly named check rather than rewriting this one.
6. **Hold out final observations when appropriate.** Keep a final frame/view/export unseen during iteration, then run the same frozen question, settings, pair rules, and thresholds on it once. A holdout is useful for generalization; it is not mandatory for every visual check.
7. **Accept only the exact checked artifact.** Match the accepted candidate to the report's path and SHA-256, and preserve the report with it. Any later edit requires a new check. Report `passed`, `failed`, or `not-run` for each configured check and the overall visual question; include not-computed metrics, unrun domain/geometry checks, and capture/inspection limitations. Pixel agreement alone is not aesthetic approval.

## Diagnostic boundary

Pixel metrics are diagnostics, **not aesthetic approval, topology proof, or exact solid-intersection proof**. Silhouette overlap does not establish correct geometry. Keep mesh/topology, solid-intersection, semantic, accessibility, and other domain checks separate and report them independently. A human must inspect relevant crops and judge the visual question; a green threshold result is not automatic approval.

## Adapters and metric definitions

- Host-specific capture and crop guidance: `references/adapters.md`.
- Foreground domains, formulas, outputs, and exit codes: `references/analyzer.md`.
- Small opaque-image starting configuration to copy and justify, not universal defaults: `examples/thresholds.json`. Add silhouette bounds only when foreground masks exist.
