# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "numpy>=1.26",
#   "opencv-python-headless>=4.8",
# ]
# ///
"""Public CLI tests for visual-work-check; all artifacts use temporary directories."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "visual-work-check"
ANALYZER = SKILL / "scripts" / "visual_compare.py"
UV = shutil.which("uv") or "uv"


def run_cli(*args: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [UV, "run", str(ANALYZER), *(str(arg) for arg in args)],
        cwd=SKILL,
        text=True,
        capture_output=True,
        timeout=120,
        check=False,
    )


def write_image(path: Path, image: np.ndarray) -> None:
    assert cv2.imwrite(str(path), image)


class VisualCompareCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory(prefix="visual-work-check-test-")
        self.work = Path(self._temp.name)

    def tearDown(self) -> None:
        self._temp.cleanup()

    def test_identical_opaque_images_without_masks(self) -> None:
        image = np.full((6, 8, 3), (10, 20, 30), dtype=np.uint8)
        reference = self.work / "before.png"
        candidate = self.work / "after.png"
        report = self.work / "report.json"
        write_image(reference, image)
        write_image(candidate, image)

        result = run_cli(reference, candidate, "--report", report)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "completed")
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(data["metrics"]["rgb_mae"], 0.0)
        self.assertEqual(data["metrics"]["rgb_mae_domain"], "full_frame")
        self.assertIsNone(data["metrics"]["mask_iou"])
        self.assertEqual(data["foreground"]["silhouette_status"], "not_computed")
        self.assertEqual(data["thresholds"]["status"], "not_run")

    def test_mixed_rgb_rgba_uses_full_frame_without_alpha_foreground(self) -> None:
        reference = self.work / "mixed-rgb.png"
        candidate = self.work / "mixed-rgba.png"
        report = self.work / "mixed-report.json"
        write_image(reference, np.zeros((2, 2, 3), dtype=np.uint8))
        write_image(candidate, np.zeros((2, 2, 4), dtype=np.uint8))

        result = run_cli(reference, candidate, "--report", report)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(data["metrics"]["rgb_mae_domain"], "full_frame")
        self.assertIsNone(data["metrics"]["mask_iou"])
        self.assertEqual(data["foreground"]["silhouette_status"], "not_computed")

    def test_explicit_masks_have_known_silhouette_metrics(self) -> None:
        image = np.zeros((5, 5, 3), dtype=np.uint8)
        reference_mask = np.zeros((5, 5), dtype=np.uint8)
        candidate_mask = np.zeros((5, 5), dtype=np.uint8)
        reference_mask[1, 1] = 255
        candidate_mask[1, 4] = 255
        paths = {name: self.work / f"{name}.png" for name in (
            "reference", "candidate", "reference_mask", "candidate_mask"
        )}
        write_image(paths["reference"], image)
        write_image(paths["candidate"], image)
        write_image(paths["reference_mask"], reference_mask)
        write_image(paths["candidate_mask"], candidate_mask)
        report = self.work / "report.json"

        result = run_cli(
            paths["reference"], paths["candidate"],
            "--reference-mask", paths["reference_mask"],
            "--candidate-mask", paths["candidate_mask"],
            "--report", report,
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["mask_iou"], 0.0)
        metrics = json.loads(report.read_text(encoding="utf-8"))["metrics"]
        self.assertEqual(metrics["mask_iou"], 0.0)
        self.assertEqual(metrics["mask_fp_pixels"], 1)
        self.assertEqual(metrics["mask_fn_pixels"], 1)
        self.assertEqual(metrics["contour_chamfer_px"], 3.0)
        self.assertEqual(metrics["rgb_mae_domain"], "full_frame")

    def test_alpha_intersection_domain_and_known_overlap_metrics(self) -> None:
        reference = np.zeros((5, 5, 4), dtype=np.uint8)
        candidate = np.zeros((5, 5, 4), dtype=np.uint8)
        reference[..., :3] = (10, 20, 30)
        candidate[..., :3] = (200, 100, 50)
        reference[1, 1, 3] = 255
        reference[1, 2] = (10, 20, 30, 255)
        candidate[1, 2] = (10, 20, 30, 255)
        candidate[1, 3, 3] = 255
        reference_path = self.work / "alpha-before.png"
        candidate_path = self.work / "alpha-after.png"
        report = self.work / "alpha-report.json"
        write_image(reference_path, cv2.cvtColor(reference, cv2.COLOR_RGBA2BGRA))
        write_image(candidate_path, cv2.cvtColor(candidate, cv2.COLOR_RGBA2BGRA))

        result = run_cli(reference_path, candidate_path, "--report", report)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        data = json.loads(report.read_text(encoding="utf-8"))
        metrics = data["metrics"]
        self.assertAlmostEqual(metrics["mask_iou"], 1 / 3)
        self.assertEqual(metrics["mask_fp_pixels"], 1)
        self.assertEqual(metrics["mask_fn_pixels"], 1)
        self.assertEqual(metrics["contour_chamfer_px"], 0.5)
        self.assertEqual(metrics["rgb_mae"], 0.0)
        self.assertEqual(metrics["rgb_mae_domain"], "alpha_intersection")
        self.assertEqual(metrics["rgb_mae_pixel_count"], 1)
        self.assertEqual(data["foreground"]["source"], "alpha")

    def test_alpha_threshold_is_explicit_and_changes_foreground(self) -> None:
        reference = np.zeros((2, 2, 4), dtype=np.uint8)
        candidate = np.zeros((2, 2, 4), dtype=np.uint8)
        reference[0, 0, 3] = 255
        reference[0, 1, 3] = 100
        candidate[0, 0, 3] = 255
        candidate[1, 0, 3] = 255
        reference_path = self.work / "alpha-threshold-before.png"
        candidate_path = self.work / "alpha-threshold-after.png"
        write_image(reference_path, cv2.cvtColor(reference, cv2.COLOR_RGBA2BGRA))
        write_image(candidate_path, cv2.cvtColor(candidate, cv2.COLOR_RGBA2BGRA))

        for threshold, expected_iou, expected_fn in ((127, 0.5, 0), (99, 1 / 3, 1)):
            with self.subTest(threshold=threshold):
                report = self.work / f"alpha-threshold-{threshold}.json"
                result = run_cli(
                    reference_path, candidate_path, "--report", report,
                    "--alpha-threshold", threshold,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                data = json.loads(report.read_text(encoding="utf-8"))
                self.assertEqual(data["foreground"]["alpha_threshold"], threshold)
                self.assertAlmostEqual(data["metrics"]["mask_iou"], expected_iou)
                self.assertEqual(data["metrics"]["mask_fn_pixels"], expected_fn)

        for invalid in (-1, 256):
            with self.subTest(invalid=invalid):
                result = run_cli(
                    reference_path, candidate_path,
                    "--report", self.work / f"invalid-alpha-{invalid}.json",
                    "--alpha-threshold", invalid,
                )
                self.assertEqual(result.returncode, 2)

    def test_report_hashes_masks_and_thresholds(self) -> None:
        image = np.zeros((3, 3, 3), dtype=np.uint8)
        mask = np.ones((3, 3), dtype=np.uint8)
        paths = {name: self.work / f"{name}.png" for name in (
            "reference", "candidate", "reference_mask", "candidate_mask"
        )}
        for name, value in (("reference", image), ("candidate", image),
                            ("reference_mask", mask), ("candidate_mask", mask)):
            write_image(paths[name], value)
        thresholds = self.work / "thresholds.json"
        thresholds.write_text('{"mask_iou":{"min":1.0}}', encoding="utf-8")
        report = self.work / "report.json"

        result = run_cli(
            paths["reference"], paths["candidate"],
            "--reference-mask", paths["reference_mask"],
            "--candidate-mask", paths["candidate_mask"],
            "--thresholds", thresholds, "--report", report,
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        inputs = json.loads(report.read_text(encoding="utf-8"))["inputs"]
        for name, path in (*paths.items(), ("thresholds", thresholds)):
            self.assertEqual(inputs[name]["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())

    def test_threshold_pass_and_fail(self) -> None:
        reference = self.work / "threshold-before.png"
        candidate = self.work / "threshold-after.png"
        write_image(reference, np.zeros((2, 2, 3), dtype=np.uint8))
        write_image(candidate, np.ones((2, 2, 3), dtype=np.uint8))

        for bound, expected_code, expected_status in ((1.0, 0, "passed"), (0.5, 1, "failed")):
            with self.subTest(bound=bound):
                thresholds = self.work / f"thresholds-{bound}.json"
                report = self.work / f"threshold-report-{bound}.json"
                thresholds.write_text(
                    json.dumps({"rgb_mae": {"max": bound}}), encoding="utf-8"
                )
                result = run_cli(
                    reference, candidate, "--thresholds", thresholds, "--report", report
                )
                self.assertEqual(result.returncode, expected_code, result.stdout + result.stderr)
                self.assertEqual(json.loads(result.stdout)["thresholds"], expected_status)
                data = json.loads(report.read_text(encoding="utf-8"))
                self.assertEqual(data["thresholds"]["status"], expected_status)
                self.assertEqual(data["thresholds"]["checks"]["rgb_mae"]["status"], expected_status)

    def test_shape_mismatch_and_empty_mask_are_input_errors(self) -> None:
        reference = self.work / "integrity-before.png"
        candidate = self.work / "integrity-after.png"
        write_image(reference, np.zeros((4, 4, 3), dtype=np.uint8))
        write_image(candidate, np.zeros((5, 4, 3), dtype=np.uint8))
        result = run_cli(reference, candidate, "--report", self.work / "mismatch.json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("shape mismatch", json.loads(result.stdout)["error"])

        write_image(candidate, np.zeros((4, 4, 3), dtype=np.uint8))
        empty = self.work / "empty-mask.png"
        nonempty = self.work / "nonempty-mask.png"
        write_image(empty, np.zeros((4, 4), dtype=np.uint8))
        write_image(nonempty, np.ones((4, 4), dtype=np.uint8))
        result = run_cli(
            reference, candidate, "--reference-mask", empty,
            "--candidate-mask", nonempty, "--report", self.work / "empty.json",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("empty", json.loads(result.stdout)["error"])

    def test_malformed_image_and_thresholds_are_input_errors(self) -> None:
        reference = self.work / "valid.png"
        invalid = self.work / "invalid.png"
        write_image(reference, np.zeros((2, 2, 3), dtype=np.uint8))
        invalid.write_text("not an image", encoding="utf-8")
        result = run_cli(reference, invalid, "--report", self.work / "invalid-report.json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "error")

        thresholds = self.work / "malformed-thresholds.json"
        thresholds.write_text("{not json", encoding="utf-8")
        result = run_cli(
            reference, reference, "--thresholds", thresholds,
            "--report", self.work / "malformed-report.json",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("malformed thresholds", json.loads(result.stdout)["error"])

        thresholds.write_text(
            json.dumps({"rgb_mae": {"min": 2.0, "max": 1.0}}), encoding="utf-8"
        )
        result = run_cli(
            reference, reference, "--thresholds", thresholds,
            "--report", self.work / "contradictory-report.json",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("min exceeds max", json.loads(result.stdout)["error"])

        thresholds.write_text(
            json.dumps({"rgb_mae_domain": {"max": 1.0}}), encoding="utf-8"
        )
        result = run_cli(
            reference, reference, "--thresholds", thresholds,
            "--report", self.work / "nonnumeric-report.json",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("numeric metric", json.loads(result.stdout)["error"])

    def test_outputs_cannot_overwrite_inputs(self) -> None:
        reference = self.work / "protected-before.png"
        candidate = self.work / "protected-after.png"
        write_image(reference, np.zeros((2, 2, 3), dtype=np.uint8))
        write_image(candidate, np.zeros((2, 2, 3), dtype=np.uint8))
        original = reference.read_bytes()

        result = run_cli(reference, candidate, "--report", reference)

        self.assertEqual(result.returncode, 2)
        self.assertIn("must not overwrite an input", json.loads(result.stdout)["error"])
        self.assertEqual(reference.read_bytes(), original)

        thresholds = self.work / "protected-thresholds.json"
        thresholds.write_text('{"rgb_mae":{"max":2.0}}', encoding="utf-8")
        original_thresholds = thresholds.read_bytes()
        result = run_cli(
            reference, candidate, "--thresholds", thresholds, "--report", thresholds
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("must not overwrite an input", json.loads(result.stdout)["error"])
        self.assertEqual(thresholds.read_bytes(), original_thresholds)

    def test_repeated_analysis_is_deterministic_and_hashes_inputs(self) -> None:
        reference = self.work / "deterministic-before.png"
        candidate = self.work / "deterministic-after.png"
        report = self.work / "deterministic-report.json"
        write_image(reference, np.zeros((3, 3, 3), dtype=np.uint8))
        write_image(candidate, np.ones((3, 3, 3), dtype=np.uint8))

        first = run_cli(reference, candidate, "--report", report)
        first_report = report.read_bytes()
        second = run_cli(reference, candidate, "--report", report)

        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertEqual(first.stdout, second.stdout)
        self.assertEqual(first_report, report.read_bytes())
        data = json.loads(first_report)
        self.assertEqual(len(data["inputs"]["reference"]["sha256"]), 64)
        self.assertEqual(len(data["inputs"]["candidate"]["sha256"]), 64)

    def test_bounded_contact_sheet_and_difference_output(self) -> None:
        reference = self.work / "preview-before.png"
        candidate = self.work / "preview-after.png"
        sheet = self.work / "contact.png"
        difference = self.work / "difference.png"
        report = self.work / "preview-report.json"
        write_image(reference, np.zeros((40, 80, 3), dtype=np.uint8))
        write_image(candidate, np.full((40, 80, 3), 255, dtype=np.uint8))

        result = run_cli(
            reference, candidate, "--report", report,
            "--contact-sheet", sheet, "--difference-image", difference,
            "--preview-max-size", 32,
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for output in (sheet, difference):
            preview = cv2.imread(str(output), cv2.IMREAD_UNCHANGED)
            self.assertIsNotNone(preview)
            self.assertLessEqual(max(preview.shape[:2]), 32)
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(data["metrics"]["rgb_mae"], 255.0)
        self.assertEqual(data["visualization"]["acceptance_transform"], "none")
        self.assertEqual(data["visualization"]["max_dimension"], 32)


if __name__ == "__main__":
    unittest.main()
