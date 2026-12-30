# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "numpy>=1.26",
#   "opencv-python-headless>=4.8",
# ]
# ///
"""Compare one exactly paired reference/candidate image observation."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import cv2
import numpy as np


class InputError(Exception):
    """A usage, input, or integrity error (exit code 2)."""


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise InputError(message)


def file_identity(path: Path) -> dict[str, object]:
    try:
        content = path.read_bytes()
    except OSError as exc:
        raise InputError(f"cannot read '{path}': {exc}") from exc
    return {
        "path": str(path.resolve()), "sha256": hashlib.sha256(content).hexdigest()
    }


def read_image(path: Path) -> tuple[np.ndarray, dict[str, object]]:
    identity = file_identity(path)
    try:
        content = path.read_bytes()
    except OSError as exc:
        raise InputError(f"cannot read image '{path}': {exc}") from exc
    encoded = np.frombuffer(content, dtype=np.uint8)
    image = cv2.imdecode(encoded, cv2.IMREAD_UNCHANGED)
    if image is None:
        raise InputError(f"unreadable image '{path}'")
    if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] not in (3, 4):
        raise InputError(f"image '{path}' must be 8-bit RGB or RGBA")
    if image.shape[2] == 3:
        return cv2.cvtColor(image, cv2.COLOR_BGR2RGB), identity
    return cv2.cvtColor(image, cv2.COLOR_BGRA2RGBA), identity


def read_mask(path: Path, shape: tuple[int, int]) -> np.ndarray:
    try:
        encoded = np.fromfile(path, dtype=np.uint8)
    except OSError as exc:
        raise InputError(f"cannot read mask '{path}': {exc}") from exc
    mask = cv2.imdecode(encoded, cv2.IMREAD_UNCHANGED)
    if mask is None:
        raise InputError(f"unreadable mask '{path}'")
    if mask.dtype != np.uint8 or mask.ndim != 2:
        raise InputError(f"mask '{path}' must be a same-size single-channel 8-bit image")
    if mask.shape != shape:
        raise InputError(f"mask '{path}' shape {mask.shape} does not match image shape {shape}")
    foreground = mask != 0
    if not foreground.any():
        raise InputError(f"mask '{path}' is empty")
    return foreground


def contour(mask: np.ndarray) -> np.ndarray:
    # Foreground pixels with a background/outside 4-neighbor.
    padded = np.pad(mask, 1, constant_values=False)
    interior = (
        padded[1:-1, 1:-1]
        & padded[:-2, 1:-1]
        & padded[2:, 1:-1]
        & padded[1:-1, :-2]
        & padded[1:-1, 2:]
    )
    return mask & ~interior


def contour_chamfer(reference: np.ndarray, candidate: np.ndarray) -> float:
    reference_edge = contour(reference)
    candidate_edge = contour(candidate)
    to_candidate = cv2.distanceTransform(
        (~candidate_edge).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE
    )
    to_reference = cv2.distanceTransform(
        (~reference_edge).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE
    )
    return float((
        to_candidate[reference_edge].mean() + to_reference[candidate_edge].mean()
    ) / 2.0)


def preview(image: np.ndarray, max_size: int, flags: int = cv2.INTER_AREA) -> np.ndarray:
    height, width = image.shape[:2]
    scale = min(1.0, max_size / max(height, width))
    if scale == 1.0:
        return image.copy()
    return cv2.resize(
        image, (max(1, round(width * scale)), max(1, round(height * scale))),
        interpolation=flags,
    )


def write_png(path: Path, image_rgb: np.ndarray) -> None:
    image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
    try:
        success, encoded = cv2.imencode(".png", image_bgr)
        if not success:
            raise InputError(f"cannot encode PNG '{path}'")
        encoded.tofile(path)
    except OSError as exc:
        raise InputError(f"cannot write PNG '{path}': {exc}") from exc


def write_visualizations(
    args: argparse.Namespace,
    reference: np.ndarray,
    candidate: np.ndarray,
    difference: np.ndarray,
) -> dict[str, object]:
    outputs: dict[str, object] = {
        "acceptance_transform": "none", "max_dimension": args.preview_max_size
    }
    if args.contact_sheet:
        panels = []
        for rgba in (reference, candidate):
            background = np.full_like(rgba[..., :3], 255)
            if rgba.shape[2] == 4:
                alpha = rgba[..., 3:4].astype(np.float32) / 255.0
                background = (
                    rgba[..., :3] * alpha + background * (1.0 - alpha)
                ).astype(np.uint8)
            panels.append(preview(background, args.preview_max_size))
        height = max(panel.shape[0] for panel in panels)
        width = sum(panel.shape[1] for panel in panels)
        sheet = np.full((height, width, 3), 255, dtype=np.uint8)
        offset = 0
        for panel in panels:
            sheet[:panel.shape[0], offset:offset + panel.shape[1]] = panel
            offset += panel.shape[1]
        write_png(args.contact_sheet, preview(sheet, args.preview_max_size))
        outputs["contact_sheet"] = str(args.contact_sheet.resolve())
    if args.difference_image:
        amplified = np.clip(difference.astype(np.uint16) * 4, 0, 255).astype(np.uint8)
        write_png(args.difference_image, preview(amplified, args.preview_max_size))
        outputs["difference_image"] = str(args.difference_image.resolve())
        outputs["difference_amplification"] = 4
    return outputs


def resolved(path: Path) -> Path:
    return Path(str(path.resolve()))


def protect_inputs(args: argparse.Namespace) -> None:
    inputs = [
        args.reference, args.candidate, args.reference_mask,
        args.candidate_mask, args.thresholds,
    ]
    input_paths = {str(resolved(path)) for path in inputs if path is not None}
    outputs = [args.report, args.contact_sheet, args.difference_image]
    for output in outputs:
        if output is not None and str(resolved(output)) in input_paths:
            raise InputError(f"output '{output}' must not overwrite an input")


def read_thresholds(path: Path, metrics: dict[str, object]) -> dict[str, object]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InputError(f"malformed thresholds '{path}': {exc}") from exc
    if not isinstance(raw, dict) or not raw:
        raise InputError("thresholds must be a nonempty JSON object keyed by metric")
    checks: dict[str, object] = {}
    for name, bounds in raw.items():
        if name not in metrics or metrics[name] is None:
            raise InputError(f"threshold metric '{name}' is unavailable")
        if isinstance(metrics[name], bool) or not isinstance(metrics[name], (int, float)):
            raise InputError(f"threshold metric '{name}' is not a numeric metric")
        if not isinstance(bounds, dict) or not bounds or not set(bounds) <= {"min", "max"}:
            raise InputError(f"threshold '{name}' must contain only min and/or max")
        checked: dict[str, object] = {}
        passed = True
        if "min" in bounds and "max" in bounds:
            if (
                isinstance(bounds["min"], (int, float))
                and not isinstance(bounds["min"], bool)
                and isinstance(bounds["max"], (int, float))
                and not isinstance(bounds["max"], bool)
                and bounds["min"] > bounds["max"]
            ):
                raise InputError(f"threshold '{name}' min exceeds max")
        for bound, value in bounds.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise InputError(f"threshold '{name}.{bound}' must be a finite number")
            actual = float(metrics[name])
            bound_passed = actual >= value if bound == "min" else actual <= value
            passed = passed and bound_passed
            checked[bound] = {"limit": value, "pass": bound_passed}
        checks[name] = {
            "value": metrics[name], **checked, "status": "passed" if passed else "failed"
        }
    status = "passed" if all(c["status"] == "passed" for c in checks.values()) else "failed"
    return {"status": status, "checks": checks}


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = Parser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--reference-mask", type=Path)
    parser.add_argument("--candidate-mask", type=Path)
    parser.add_argument("--alpha-threshold", type=int, default=127)
    parser.add_argument("--thresholds", type=Path)
    parser.add_argument("--contact-sheet", type=Path)
    parser.add_argument("--difference-image", type=Path)
    parser.add_argument("--preview-max-size", type=int, default=1024)
    args = parser.parse_args(argv)
    if args.preview_max_size < 1 or args.preview_max_size > 4096:
        raise InputError("--preview-max-size must be between 1 and 4096")
    if args.alpha_threshold < 0 or args.alpha_threshold > 255:
        raise InputError("--alpha-threshold must be between 0 and 255")
    return args


def run(argv: list[str]) -> int:
    args = parse_args(argv)
    protect_inputs(args)
    reference, reference_identity = read_image(args.reference)
    candidate, candidate_identity = read_image(args.candidate)
    if reference.shape[:2] != candidate.shape[:2]:
        raise InputError(
            f"image shape mismatch: reference {reference.shape[:2]}, "
            f"candidate {candidate.shape[:2]}"
        )
    if (args.reference_mask is None) != (args.candidate_mask is None):
        raise InputError("reference and candidate masks must be supplied together")
    has_paired_alpha = reference.shape[2] == 4 and candidate.shape[2] == 4
    if args.reference_mask is not None and has_paired_alpha:
        raise InputError("explicit masks are not used when both images supply alpha")

    shape = reference.shape[:2]
    if has_paired_alpha:
        reference_mask = reference[..., 3] > args.alpha_threshold
        candidate_mask = candidate[..., 3] > args.alpha_threshold
        if not reference_mask.any() or not candidate_mask.any():
            raise InputError("alpha foreground mask is empty")
        domain = reference_mask & candidate_mask
        domain_name = "alpha_intersection"
        if not domain.any():
            raise InputError("alpha foreground intersection is empty")
        foreground_source = "alpha"
        silhouette_status = "computed"
    elif args.reference_mask:
        reference_mask = read_mask(args.reference_mask, shape)
        candidate_mask = read_mask(args.candidate_mask, shape)
        domain = np.ones(shape, dtype=bool)
        domain_name = "full_frame"
        foreground_source = "explicit_masks"
        silhouette_status = "computed"
    else:
        reference_mask = candidate_mask = None
        domain = np.ones(shape, dtype=bool)
        domain_name = "full_frame"
        foreground_source = "none"
        silhouette_status = "not_computed"

    difference = np.abs(reference[..., :3].astype(np.int16) - candidate[..., :3].astype(np.int16))
    domain_difference = difference[domain]
    metrics = {
        "rgb_mae": float(domain_difference.mean()),
        "rgb_mae_domain": domain_name,
        "rgb_mae_pixel_count": int(domain_difference.shape[0]),
        "rgb_changed_pixel_count": int(np.count_nonzero(np.any(difference != 0, axis=2))),
        "rgb_max_channel_difference": int(difference.max()),
        "mask_iou": None,
        "mask_fp_pixels": None,
        "mask_fn_pixels": None,
        "contour_chamfer_px": None,
    }
    if reference_mask is not None:
        intersection = np.count_nonzero(reference_mask & candidate_mask)
        union = np.count_nonzero(reference_mask | candidate_mask)
        if union == 0:
            raise InputError("foreground mask union is empty")
        metrics.update({
            "mask_iou": float(intersection / union),
            "mask_fp_pixels": int(np.count_nonzero(candidate_mask & ~reference_mask)),
            "mask_fn_pixels": int(np.count_nonzero(reference_mask & ~candidate_mask)),
            "contour_chamfer_px": contour_chamfer(reference_mask, candidate_mask),
        })
    for name, value in metrics.items():
        if isinstance(value, float) and not math.isfinite(value):
            raise InputError(f"nonfinite metric: {name}")
    identities = {
        "reference": reference_identity,
        "candidate": candidate_identity,
    }
    if args.reference_mask:
        identities["reference_mask"] = file_identity(args.reference_mask)
        identities["candidate_mask"] = file_identity(args.candidate_mask)
    if args.thresholds:
        identities["thresholds"] = file_identity(args.thresholds)
    report = {
        "schema_version": 1,
        "status": "completed",
        "inputs": identities,
        "foreground": {
            "source": foreground_source,
            "silhouette_status": silhouette_status,
            "alpha_threshold": args.alpha_threshold if has_paired_alpha else None,
        },
        "metrics": metrics,
        "thresholds": (
            read_thresholds(args.thresholds, metrics)
            if args.thresholds else {"status": "not_run"}
        ),
        "visualization": write_visualizations(args, reference, candidate, difference),
    }
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "completed",
        "thresholds": report["thresholds"]["status"],
        "rgb_mae": metrics["rgb_mae"],
        "mask_iou": metrics["mask_iou"],
        "report": str(args.report.resolve()),
    }, separators=(",", ":")))
    return 1 if report["thresholds"]["status"] == "failed" else 0


def main() -> None:
    try:
        code = run(sys.argv[1:])
    except (InputError, OSError, cv2.error) as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, separators=(",", ":")))
        code = 2
    raise SystemExit(code)


if __name__ == "__main__":
    main()
