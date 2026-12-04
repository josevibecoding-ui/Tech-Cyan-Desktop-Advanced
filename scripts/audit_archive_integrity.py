#!/usr/bin/env python3
"""
Automated read-only audit of archive integrity.
Generates CSV with 43 file pairs and their calculated hashes.

Usage: python scripts/audit_archive_integrity.py
Output: docs/audits/archive_integrity_audit.csv
Exit code: 0 = all OK, 1 = mismatches found, 2 = errors
"""

import hashlib
import subprocess
import csv
import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple, Optional

# Configuration
REPO_ROOT = Path(__file__).parent.parent
ARCHIVE_ROOT = REPO_ROOT / "docs" / "archive"
CSV_OUTPUT = REPO_ROOT / "docs" / "audits" / "archive_integrity_audit.csv"

# Mapping from original HEAD path to archive subdirectory
ARCHIVE_MAPPING = {
    # Root .md files -> f4-0/
    "AUDIT_REPORT.md": "f4-0",
    "AUDIT_SUMMARY.md": "f4-0",
    "INFORME_IMPLEMENTACION_F4_0.md": "f4-0",
    "PROMPT_02_PLAN_DE_CORRECCION.md": "prompts",
    # docs/audits/ENGINE_* -> engine/
    "ENGINE_INTEGRATION_GAPS.md": "engine",
    "ENGINE_REMEDIATION_PLAN.md": "engine",
    "ENGINE_STATIC_AUDIT.md": "engine",
    # docs/audits/F4_0_* -> f4-0/
    "F4_0_BACKUP_RECOVERY_REMEDIATION_REPORT.md": "f4-0",
    "F4_0_BLOCK_8_GIT_CONSOLIDATION_REPORT.md": "f4-0",
    "F4_0_CLEANUP_IMPLEMENTATION_REPORT.md": "f4-0",
    "F4_0_CLEANUP_RECOVERY_2C_REPORT.md": "f4-0",
    "F4_0_CLEANUP_RECOVERY_REPORT.md": "f4-0",
    "F4_0_CLEANUP_REMEDIATION_REPORT.md": "f4-0",
    "F4_0_CLI_CONNECTION_REPAIR_REPORT.md": "f4-0",
    "F4_0_DTO_DEFAULT_NORMALIZATION_REPORT.md": "f4-0",
    "F4_0_FINAL_CLOSURE_AND_TRACEABILITY_REPORT.md": "f4-0",
    "F4_0_FINAL_CLOSURE_AUDIT.md": "f4-0",
    "F4_0_IMPLEMENTATION_DISCREPANCIES_REPORT.md": "f4-0",
    "F4_0_PENDING_TEST_REPORT.md": "f4-0",
    "F4_0_RESULT_CONTRACT_REMEDIATION_REPORT.md": "f4-0",
    "F4_0_SCOPE_DIAGNOSTIC_REPORT.md": "f4-0",
    "F4_0_SCOPE_DIAGNOSTIC_REPORT_V2.md": "f4-0",
    "F4_0_TEST_ENVIRONMENT_DIAGNOSTIC.md": "f4-0",
    # docs/audits/F4_1_*, E1_*, REMEDIATION_* -> f4-1/
    "E1_AUTHORIZATION_CHECKLIST.md": "f4-1",
    "F4_1_BLOCK_1_GUI_INTEGRATION_AUDIT.md": "f4-1",
    "F4_1_BLOCK_2_GUI_INTEGRATION_DESIGN.md": "f4-1",
    "F4_1_BLOCK_3_GUI_INTEGRATION_IMPLEMENTATION.md": "f4-1",
    "F4_1_BLOCK_4_GUI_LIFECYCLE_HARDENING_REPORT.md": "f4-1",
    "F4_1_BLOCK_4_MAINTENANCE_ROBUSTNESS_REPORT.md": "f4-1",
    "F4_1_BLOCK_5B_2_RACE_CONDITION_REMEDIATION_REPORT.md": "f4-1",
    "F4_1_BLOCK_5B_3_FINALIZATION_SAFETY_REMEDIATION_REPORT.md": "f4-1",
    "F4_1_BLOCK_5B_4_WORKER_TERMINATION_AND_DESTROY_SAFETY_REPORT.md": "f4-1",
    "F4_1_BLOCK_5B_5_SHUTDOWN_COORDINATION_REMEDIATION_REPORT.md": "f4-1",
    "F4_1_BLOCK_5B_SHUTDOWN_COORDINATION_REMEDIATION_REPORT.md": "f4-1",
    "F4_1_BLOCK_5_GUI_REDESIGN_INTEGRATION_AND_VALIDATION_REPORT.md": "f4-1",
    "F4_1_BLOCK_5_INTEGRATION_VALIDATION_REPORT.md": "f4-1",
    "F4_1_BLOCK_5_STABILIZATION_TEST_ADAPTATION_AND_ACCEPTANCE_REPORT.md": "f4-1",
    "F4_1_BLOCK_6B_FINAL_AUDIT_REPORT.md": "f4-1",
    "F4_1_BLOCK_6C_FINAL_CLOSURE_REPORT.md": "f4-1",
    "F4_1_BLOCK_6_REMEDIATION_REPORT.md": "f4-1",
    "REMEDIATION_6P_CORRECTIONS.md": "f4-1",
    "REMEDIATION_6P_EVIDENCE.md": "f4-1",
    "REMEDIATION_6P_REPORT.md": "f4-1",
}

# Files known to have CRLF/LF differences (need normalized comparison)
CRLF_LF_FILES = {
    "F4_0_IMPLEMENTATION_DISCREPANCIES_REPORT.md",
    "F4_0_PENDING_TEST_REPORT.md",
    "F4_0_SCOPE_DIAGNOSTIC_REPORT.md",
}

def run_git_show(path: str) -> bytes:
    """Get file content from HEAD."""
    result = subprocess.run(
        ["git", "show", f"HEAD:{path}"],
        capture_output=True,
        cwd=REPO_ROOT
    )
    if result.returncode != 0:
        raise FileNotFoundError(f"git show failed for {path}: {result.stderr.decode()}")
    return result.stdout

def read_file(path: Path) -> bytes:
    """Read file content."""
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    return path.read_bytes()

def sha256_hex(content: bytes) -> str:
    """Calculate SHA-256 hex digest."""
    return hashlib.sha256(content).hexdigest()

def normalize_line_endings(content: bytes) -> bytes:
    """Normalize CRLF to LF."""
    return content.replace(b"\r\n", b"\n")

def is_valid_hex(s: str) -> bool:
    """Check if string is valid hexadecimal."""
    try:
        int(s, 16)
        return len(s) == 64  # SHA-256 = 64 hex chars
    except ValueError:
        return False

def get_original_paths() -> List[Tuple[str, str]]:
    """Get list of (original_path, archive_subdir) pairs from git ls-tree and mapping."""
    # Get all .md files from HEAD
    result = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", "HEAD"],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT
    )
    if result.returncode != 0:
        raise RuntimeError(f"git ls-tree failed: {result.stderr}")
    
    head_md_files = [f for f in result.stdout.split("\n") if f.endswith(".md")]
    
    pairs = []
    for f in head_md_files:
        basename = os.path.basename(f)
        if basename in ARCHIVE_MAPPING:
            pairs.append((f, ARCHIVE_MAPPING[basename]))
        elif f.startswith("docs/audits/") and basename in ARCHIVE_MAPPING:
            pairs.append((f, ARCHIVE_MAPPING[basename]))
    
    # Add root .md files that are in mapping but not in git ls-tree (they're at root)
    for basename, subdir in ARCHIVE_MAPPING.items():
        if not any(p[0] == basename or p[0].endswith("/" + basename) for p in pairs):
            # Check if it exists in HEAD at root
            try:
                run_git_show(basename)
                pairs.append((basename, subdir))
            except FileNotFoundError:
                pass
    
    return sorted(pairs, key=lambda x: x[0])

def audit_pair(original_path: str, archive_subdir: str) -> Dict:
    """Audit a single original->archive pair."""
    basename = os.path.basename(original_path)
    archive_path = ARCHIVE_ROOT / archive_subdir / basename
    
    result = {
        "original_path": original_path,
        "archive_path": str(archive_path.relative_to(REPO_ROOT)),
        "original_exists_in_head": False,
        "archive_exists": False,
        "original_sha256": "",
        "archive_sha256": "",
        "original_sha256_len": 0,
        "archive_sha256_len": 0,
        "original_sha256_valid_hex": False,
        "archive_sha256_valid_hex": False,
        "original_size_bytes": 0,
        "archive_size_bytes": 0,
        "byte_by_byte_match": False,
        "normalized_match": False,
        "is_crlf_lf_case": basename in CRLF_LF_FILES,
        "error": "",
    }
    
    try:
        # Get original from HEAD
        original_content = run_git_show(original_path)
        result["original_exists_in_head"] = True
        result["original_size_bytes"] = len(original_content)
        result["original_sha256"] = sha256_hex(original_content)
        result["original_sha256_len"] = len(result["original_sha256"])
        result["original_sha256_valid_hex"] = is_valid_hex(result["original_sha256"])
    except FileNotFoundError as e:
        result["error"] = f"Original not in HEAD: {e}"
        return result
    
    try:
        # Get archive file
        archive_content = read_file(archive_path)
        result["archive_exists"] = True
        result["archive_size_bytes"] = len(archive_content)
        result["archive_sha256"] = sha256_hex(archive_content)
        result["archive_sha256_len"] = len(result["archive_sha256"])
        result["archive_sha256_valid_hex"] = is_valid_hex(result["archive_sha256"])
    except FileNotFoundError as e:
        result["error"] = f"Archive not found: {e}"
        return result
    
    # Byte-by-byte comparison
    result["byte_by_byte_match"] = (original_content == archive_content)
    
    # Normalized comparison (CRLF -> LF)
    original_normalized = normalize_line_endings(original_content)
    archive_normalized = normalize_line_endings(archive_content)
    result["normalized_match"] = (original_normalized == archive_normalized)
    
    return result

def detect_duplicates(results: List[Dict]) -> Tuple[List[str], List[str]]:
    """Detect duplicate original paths and duplicate archive paths."""
    original_counts = {}
    archive_counts = {}
    
    for r in results:
        orig = r["original_path"]
        arch = r["archive_path"]
        original_counts[orig] = original_counts.get(orig, 0) + 1
        archive_counts[arch] = archive_counts.get(arch, 0) + 1
    
    dup_originals = [p for p, c in original_counts.items() if c > 1]
    dup_archives = [p for p, c in archive_counts.items() if c > 1]
    
    return dup_originals, dup_archives

def main():
    print("=" * 60)
    print("AUDIT: Archive Integrity - Automated Read-Only Check")
    print("=" * 60)
    
    # Get pairs to audit
    pairs = get_original_paths()
    print(f"\nFound {len(pairs)} file pairs to audit")
    
    # Audit each pair
    results = []
    for original_path, archive_subdir in pairs:
        print(f"  Auditing: {original_path} -> {archive_subdir}/")
        result = audit_pair(original_path, archive_subdir)
        results.append(result)
    
    # Detect duplicates
    dup_originals, dup_archives = detect_duplicates(results)
    
    # Add duplicate flags to results
    for r in results:
        r["original_duplicate"] = r["original_path"] in dup_originals
        r["archive_duplicate"] = r["archive_path"] in dup_archives
    
    # Write CSV
    fieldnames = [
        "original_path",
        "archive_path",
        "original_exists_in_head",
        "archive_exists",
        "original_sha256",
        "archive_sha256",
        "original_sha256_len",
        "archive_sha256_len",
        "original_sha256_valid_hex",
        "archive_sha256_valid_hex",
        "original_size_bytes",
        "archive_size_bytes",
        "byte_by_byte_match",
        "normalized_match",
        "is_crlf_lf_case",
        "original_duplicate",
        "archive_duplicate",
        "error",
    ]
    
    CSV_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with open(CSV_OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            writer.writerow(r)
    
    # Summary
    total = len(results)
    ok_byte = sum(1 for r in results if r["byte_by_byte_match"])
    ok_norm = sum(1 for r in results if r["normalized_match"])
    missing_orig = sum(1 for r in results if not r["original_exists_in_head"])
    missing_arch = sum(1 for r in results if not r["archive_exists"])
    errors = sum(1 for r in results if r["error"])
    dup_orig_count = len(dup_originals)
    dup_arch_count = len(dup_archives)
    
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Total pairs audited:        {total}")
    print(f"Byte-by-byte match:         {ok_byte}/{total}")
    print(f"Normalized (CRLF/LF) match: {ok_norm}/{total}")
    print(f"Missing in HEAD:            {missing_orig}")
    print(f"Missing in archive:         {missing_arch}")
    print(f"Errors:                     {errors}")
    print(f"Duplicate original paths:   {dup_orig_count}")
    print(f"Duplicate archive paths:    {dup_arch_count}")
    print(f"\nCSV written to: {CSV_OUTPUT}")
    
    # CRLF/LF cases detail
    crlf_cases = [r for r in results if r["is_crlf_lf_case"]]
    if crlf_cases:
        print("\nCRLF/LF normalization cases:")
        for r in crlf_cases:
            print(f"  {r['original_path']}: byte_match={r['byte_by_byte_match']}, norm_match={r['normalized_match']}")
    
    # Duplicate detail
    if dup_originals:
        print(f"\nDuplicate original paths: {dup_originals}")
    if dup_archives:
        print(f"Duplicate archive paths: {dup_archives}")
    
    # Determine exit code
    if errors > 0 or missing_orig > 0 or missing_arch > 0:
        exit_code = 2  # Errors
    elif ok_norm < total:
        exit_code = 1  # Mismatches (even if only byte-by-byte)
    else:
        exit_code = 0  # All OK
    
    print(f"\nExit code: {exit_code} ({'OK' if exit_code == 0 else 'MISMATCH' if exit_code == 1 else 'ERROR'})")
    return exit_code

if __name__ == "__main__":
    sys.exit(main())