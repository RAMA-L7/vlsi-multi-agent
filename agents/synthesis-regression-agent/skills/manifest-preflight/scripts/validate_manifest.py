#!/usr/bin/env python3
"""
Manifest Preflight Validator — Deterministic validation script.

Validates synthesis run manifests for completeness, content hashes,
and consistency before QoR comparison begins.

Usage:
    python validate_manifest.py --baseline baseline.json --candidate candidate.json
    python validate_manifest.py --baseline baseline.yaml --candidate candidate.yaml --work-dir /designs
"""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

REQUIRED_MANIFEST_FIELDS = [
    "run_id",
    "tool",
    "tool_version",
    "design",
    "design.block",
    "design.hierarchy",
    "design.revision",
    "artifacts",
    "artifacts.sdc",
    "artifacts.sdc.path",
    "artifacts.rtl",
    "artifacts.rtl.paths",
    "artifacts.library",
    "artifacts.library.path",
    "artifacts.reports",
    "artifacts.reports.timing",
    "artifacts.reports.area",
    "artifacts.reports.power",
    "artifacts.reports.warnings",
    "options",
    "options.effort",
    "options.optimization_goal",
    "result",
    "result.status",
    "result.exit_code",
]

HASHABLE_ARTIFACTS = [
    "artifacts.sdc.content_hash",
    "artifacts.rtl.content_hash",
    "artifacts.library.content_hash",
    "artifacts.upf.content_hash",
]

FILE_PATH_ARTIFACTS = [
    "artifacts.sdc.path",
    "artifacts.rtl.paths",
    "artifacts.library.path",
    "artifacts.reports.timing",
    "artifacts.reports.area",
    "artifacts.reports.power",
    "artifacts.reports.warnings",
    "artifacts.upf.path",
]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def load_manifest(path: str) -> dict:
    """Load a JSON or YAML manifest file."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Manifest not found: {path}")

    with open(p, "r", encoding="utf-8") as f:
        content = f.read()

    if p.suffix in (".json",):
        return json.loads(content)
    elif p.suffix in (".yaml", ".yml"):
        try:
            import yaml
            return yaml.safe_load(content)
        except ImportError:
            raise ImportError("PyYAML required for YAML manifests: pip install pyyaml")
    else:
        raise ValueError(f"Unsupported manifest format: {p.suffix} (use .json or .yaml)")


def get_nested(obj: dict, dotted_path: str) -> Any:
    """Retrieve a value from a nested dict using a dotted path like 'artifacts.sdc.path'."""
    keys = dotted_path.split(".")
    current = obj
    for key in keys:
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return None
    return current


def compute_file_hash(file_path: str) -> str:
    """Compute SHA-256 hash of a file."""
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return f"sha256:{sha256.hexdigest()}"


# ---------------------------------------------------------------------------
# Validation Steps
# ---------------------------------------------------------------------------


def validate_required_fields(manifest: dict, prefix: str) -> list:
    """Check all required fields are present and non-empty."""
    findings = []
    for field in REQUIRED_MANIFEST_FIELDS:
        value = get_nested(manifest, field)
        if value is None:
            findings.append({
                "severity": "error",
                "type": "missing_field",
                "message": f"Required field missing: {field}",
                "path": f"{prefix}.{field}",
                "recommendation": f"Add '{field}' to the manifest"
            })
        elif isinstance(value, str) and value.strip() == "":
            findings.append({
                "severity": "error",
                "type": "empty_field",
                "message": f"Required field is empty: {field}",
                "path": f"{prefix}.{field}",
                "recommendation": f"Populate '{field}' with a valid value"
            })
    return findings


def validate_content_hashes(manifest: dict, prefix: str, work_dir: str) -> tuple:
    """Verify content hashes match actual files on disk."""
    findings = []
    hash_mismatches = []
    validated_count = 0

    for hash_field in HASHABLE_ARTIFACTS:
        expected_hash = get_nested(manifest, hash_field)
        if expected_hash is None:
            continue  # Optional field — skip

        # Find the corresponding file path
        path_field = hash_field.replace(".content_hash", ".path")
        file_path = get_nested(manifest, path_field)

        # Handle rtl.paths (array) vs single path
        if file_path is None and "rtl" in hash_field:
            paths = get_nested(manifest, "artifacts.rtl.paths")
            if paths and isinstance(paths, list) and len(paths) > 0:
                file_path = paths[0]  # Check first RTL file

        if file_path is None:
            findings.append({
                "severity": "warning",
                "type": "no_path_for_hash",
                "message": f"Content hash present but no file path: {hash_field}",
                "path": f"{prefix}.{hash_field}",
                "recommendation": "Add the file path or remove the content hash"
            })
            continue

        # Resolve path
        full_path = file_path if os.path.isabs(file_path) else os.path.join(work_dir, file_path)

        if not os.path.exists(full_path):
            findings.append({
                "severity": "warning",
                "type": "file_not_found",
                "message": f"File not found for hash verification: {full_path}",
                "path": f"{prefix}.{path_field}",
                "recommendation": "Ensure the file exists at the specified path"
            })
            continue

        # Compute and compare hash
        actual_hash = compute_file_hash(full_path)
        if actual_hash != expected_hash:
            findings.append({
                "severity": "warning",
                "type": "hash_mismatch",
                "message": f"Content hash mismatch: {hash_field}",
                "path": f"{prefix}.{hash_field}",
                "recommendation": "Re-hash the file or regenerate the manifest"
            })
            hash_mismatches.append({
                "artifact": f"{prefix}.{hash_field}",
                "expected": expected_hash,
                "actual": actual_hash
            })
        else:
            validated_count += 1

    return findings, hash_mismatches, validated_count


def check_tool_version_compatibility(baseline: dict, candidate: dict) -> list:
    """Compare tool versions and warn on mismatches."""
    findings = []
    baseline_tool = get_nested(baseline, "tool")
    baseline_version = get_nested(baseline, "tool_version")
    candidate_tool = get_nested(candidate, "tool")
    candidate_version = get_nested(candidate, "tool_version")

    if baseline_tool != candidate_tool:
        findings.append({
            "severity": "error",
            "type": "tool_mismatch",
            "message": f"Different synthesis tools: baseline={baseline_tool}, candidate={candidate_tool}",
            "path": "tool",
            "recommendation": "QoR comparison is invalid when tools differ"
        })
    elif baseline_version != candidate_version:
        findings.append({
            "severity": "warning",
            "type": "version_mismatch",
            "message": f"Tool versions differ: baseline={baseline_version}, candidate={candidate_version}",
            "path": "tool_version",
            "recommendation": "Review tool release notes for known behavioral changes"
        })

    return findings


def check_design_consistency(baseline: dict, candidate: dict) -> list:
    """Verify both runs target the same design block."""
    findings = []
    baseline_block = get_nested(baseline, "design.block")
    candidate_block = get_nested(candidate, "design.block")

    if baseline_block and candidate_block and baseline_block != candidate_block:
        findings.append({
            "severity": "error",
            "type": "design_mismatch",
            "message": f"Different design blocks: baseline={baseline_block}, candidate={candidate_block}",
            "path": "design.block",
            "recommendation": "Cannot compare QoR between different design blocks"
        })

    return findings


def check_run_status(manifest: dict, prefix: str) -> list:
    """Verify the run completed successfully."""
    findings = []
    status = get_nested(manifest, "result.status")
    exit_code = get_nested(manifest, "result.exit_code")

    if status and status != "completed":
        findings.append({
            "severity": "error",
            "type": "run_failed",
            "message": f"Run did not complete successfully: status={status}, exit_code={exit_code}",
            "path": f"{prefix}.result.status",
            "recommendation": "Fix the synthesis failure before comparing QoR"
        })

    return findings


# ---------------------------------------------------------------------------
# Main Validation
# ---------------------------------------------------------------------------


def validate_manifests(baseline_path: str, candidate_path: str, work_dir: str = ".") -> dict:
    """Run all validation checks and return structured result."""
    all_findings = []
    hash_mismatches = []
    validated_count = 0

    # Step 1: Load manifests
    try:
        baseline = load_manifest(baseline_path)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as e:
        return {
            "status": "error",
            "ready_for_comparison": False,
            "findings": [{
                "severity": "error",
                "type": "manifest_parse_failed",
                "message": f"Cannot parse baseline manifest: {e}",
                "recommendation": "Check file format and encoding"
            }],
            "missing_fields": [],
            "hash_mismatches": []
        }

    try:
        candidate = load_manifest(candidate_path)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as e:
        return {
            "status": "error",
            "ready_for_comparison": False,
            "findings": [{
                "severity": "error",
                "type": "manifest_parse_failed",
                "message": f"Cannot parse candidate manifest: {e}",
                "recommendation": "Check file format and encoding"
            }],
            "missing_fields": [],
            "hash_mismatches": []
        }

    # Step 2: Validate required fields
    baseline_findings = validate_required_fields(baseline, "baseline")
    candidate_findings = validate_required_fields(candidate, "candidate")
    all_findings.extend(baseline_findings)
    all_findings.extend(candidate_findings)

    missing_fields = [f["path"] for f in all_findings if f["type"] in ("missing_field", "empty_field")]

    # Step 3: Verify content hashes
    baseline_hash_findings, baseline_mismatches, baseline_validated = validate_content_hashes(
        baseline, "baseline", work_dir
    )
    candidate_hash_findings, candidate_mismatches, candidate_validated = validate_content_hashes(
        candidate, "candidate", work_dir
    )
    all_findings.extend(baseline_hash_findings)
    all_findings.extend(candidate_hash_findings)
    hash_mismatches.extend(baseline_mismatches)
    hash_mismatches.extend(candidate_mismatches)
    validated_count = baseline_validated + candidate_validated

    # Step 4: Check tool version compatibility
    version_findings = check_tool_version_compatibility(baseline, candidate)
    all_findings.extend(version_findings)

    # Step 5: Check design consistency
    design_findings = check_design_consistency(baseline, candidate)
    all_findings.extend(design_findings)

    # Step 6: Check run status
    baseline_status_findings = check_run_status(baseline, "baseline")
    candidate_status_findings = check_run_status(candidate, "candidate")
    all_findings.extend(baseline_status_findings)
    all_findings.extend(candidate_status_findings)

    # Determine overall status
    errors = [f for f in all_findings if f["severity"] == "error"]
    warnings = [f for f in all_findings if f["severity"] == "warning"]

    if errors:
        status = "error"
    elif warnings:
        status = "warning"
    elif hash_mismatches:
        status = "hash_mismatch"
    elif missing_fields:
        status = "incomplete"
    else:
        status = "valid"

    tool_version_match = not any(
        f["type"] in ("tool_mismatch", "version_mismatch") for f in all_findings
    )

    return {
        "status": status,
        "baseline_run_id": get_nested(baseline, "run_id"),
        "candidate_run_id": get_nested(candidate, "run_id"),
        "artifacts_validated": validated_count,
        "tool_version_match": tool_version_match,
        "ready_for_comparison": status in ("valid", "warning", "hash_mismatch"),
        "findings": all_findings,
        "missing_fields": missing_fields,
        "hash_mismatches": hash_mismatches
    }


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(
        description="Validate synthesis run manifests before QoR comparison"
    )
    parser.add_argument(
        "--baseline", required=True,
        help="Path to baseline run manifest (JSON or YAML)"
    )
    parser.add_argument(
        "--candidate", required=True,
        help="Path to candidate run manifest (JSON or YAML)"
    )
    parser.add_argument(
        "--work-dir", default=".",
        help="Working directory for resolving relative paths"
    )
    parser.add_argument(
        "--pretty", action="store_true", default=True,
        help="Pretty-print JSON output (default: True)"
    )

    args = parser.parse_args()

    result = validate_manifests(args.baseline, args.candidate, args.work_dir)

    indent = 2 if args.pretty else None
    print(json.dumps(result, indent=indent))

    # Exit code: 0 if valid, 1 if errors
    sys.exit(0 if result["status"] in ("valid", "warning") else 1)


if __name__ == "__main__":
    main()
