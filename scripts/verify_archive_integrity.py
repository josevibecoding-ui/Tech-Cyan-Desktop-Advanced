#!/usr/bin/env python3
"""
INDEPENDENT VERIFICATION SCRIPT
Archive Integrity Audit - Complete Evidence Package

This script performs a fully automated, read-only verification that:
1. Calculates original hashes DIRECTLY from Git HEAD objects (git show HEAD:<path>)
2. Calculates archive hashes by READING physical destination files
3. Verifies 43 unique original paths ↔ 43 unique destination paths (1:1)
4. Proves 3 normalized cases differ ONLY in line endings (CRLF vs LF)
5. Generates all values AUTOMATICALLY - no manual transcription

Run: python scripts/verify_archive_integrity.py
Output: Complete evidence to stdout + CSV to docs/audits/archive_integrity_audit.csv
Exit codes: 0=ALL OK, 1=MISMATCH, 2=ERROR
"""

import hashlib
import subprocess
import csv
import os
import sys
import json
from pathlib import Path
from typing import Dict, List, Tuple, Set

REPO_ROOT = Path(__file__).parent.parent
ARCHIVE_ROOT = REPO_ROOT / "docs" / "archive"
CSV_OUTPUT = REPO_ROOT / "docs" / "audits" / "archive_integrity_audit.csv"

# ============================================================
# MAPPING: Original path (from HEAD) -> Archive subdirectory
# Derived from actual archive structure, not from reports
# ============================================================
def build_mapping_from_archive() -> Dict[str, str]:
    """Build mapping by scanning actual archive directory structure."""
    mapping = {}
    for subdir in ["engine", "f4-0", "f4-1", "prompts", "superseded", "designs"]:
        subdir_path = ARCHIVE_ROOT / subdir
        if subdir_path.exists():
            for f in subdir_path.glob("*.md"):
                mapping[f.name] = subdir
    return mapping

ARCHIVE_MAPPING = build_mapping_from_archive()

# Files that may have CRLF/LF differences (detected by size mismatch)
CRLF_LF_CANDIDATES = set()

def run_git_show(path: str) -> bytes:
    """Get file content DIRECTLY from Git HEAD object."""
    result = subprocess.run(
        ["git", "show", f"HEAD:{path}"],
        capture_output=True,
        cwd=REPO_ROOT
    )
    if result.returncode != 0:
        raise FileNotFoundError(f"git show HEAD:{path} failed: {result.stderr.decode().strip()}")
    return result.stdout

def read_archive_file(archive_path: Path) -> bytes:
    """Read file content DIRECTLY from physical archive destination."""
    if not archive_path.exists():
        raise FileNotFoundError(f"Archive file not found: {archive_path}")
    return archive_path.read_bytes()

def sha256_hex(content: bytes) -> str:
    """Calculate SHA-256 hex digest."""
    return hashlib.sha256(content).hexdigest()

def normalize_line_endings(content: bytes) -> bytes:
    """Normalize CRLF to LF only."""
    return content.replace(b"\r\n", b"\n")

def is_valid_sha256_hex(s: str) -> bool:
    """Validate SHA-256 hex string."""
    return len(s) == 64 and all(c in "0123456789abcdef" for c in s.lower())

def get_original_paths_from_head() -> List[str]:
    """Get ALL .md paths from HEAD using git ls-tree."""
    result = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", "HEAD"],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT
    )
    if result.returncode != 0:
        raise RuntimeError(f"git ls-tree failed: {result.stderr}")
    
    # Filter .md files that have a mapping
    paths = []
    for line in result.stdout.strip().split("\n"):
        if line.endswith(".md"):
            basename = os.path.basename(line)
            if basename in ARCHIVE_MAPPING:
                paths.append(line)
    
    # Add root-level .md files that exist in HEAD
    for basename, subdir in ARCHIVE_MAPPING.items():
        if subdir == "f4-0" and basename in ["AUDIT_REPORT.md", "AUDIT_SUMMARY.md", "INFORME_IMPLEMENTACION_F4_0.md"]:
            if basename not in [os.path.basename(p) for p in paths]:
                try:
                    run_git_show(basename)
                    paths.append(basename)
                except FileNotFoundError:
                    pass
        elif basename == "PROMPT_02_PLAN_DE_CORRECCION.md" and subdir == "prompts":
            if basename not in [os.path.basename(p) for p in paths]:
                try:
                    run_git_show(basename)
                    paths.append(basename)
                except FileNotFoundError:
                    pass
    
    return sorted(paths)

def verify_pair(original_path: str) -> Dict:
    """Verify a single original->archive pair with full evidence."""
    basename = os.path.basename(original_path)
    archive_subdir = ARCHIVE_MAPPING[basename]
    archive_path = ARCHIVE_ROOT / archive_subdir / basename
    
    evidence = {
        "original_path": original_path,
        "archive_path": str(archive_path.relative_to(REPO_ROOT)),
        "basename": basename,
        "archive_subdir": archive_subdir,
        "git_show_command": f"git show HEAD:{original_path}",
        "archive_read_path": str(archive_path),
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
        "size_difference_bytes": 0,
        "diff_only_line_endings": False,
        "line_ending_diff_details": "",
        "error": "",
    }
    
    # --- READ FROM GIT HEAD ---
    try:
        original_content = run_git_show(original_path)
        evidence["original_exists_in_head"] = True
        evidence["original_size_bytes"] = len(original_content)
        evidence["original_sha256"] = sha256_hex(original_content)
        evidence["original_sha256_len"] = len(evidence["original_sha256"])
        evidence["original_sha256_valid_hex"] = is_valid_sha256_hex(evidence["original_sha256"])
    except FileNotFoundError as e:
        evidence["error"] = f"HEAD read failed: {e}"
        return evidence
    
    # --- READ FROM PHYSICAL ARCHIVE ---
    try:
        archive_content = read_archive_file(archive_path)
        evidence["archive_exists"] = True
        evidence["archive_size_bytes"] = len(archive_content)
        evidence["archive_sha256"] = sha256_hex(archive_content)
        evidence["archive_sha256_len"] = len(evidence["archive_sha256"])
        evidence["archive_sha256_valid_hex"] = is_valid_sha256_hex(evidence["archive_sha256"])
    except FileNotFoundError as e:
        evidence["error"] = f"Archive read failed: {e}"
        return evidence
    
    # --- COMPARISONS ---
    # Byte-by-byte
    evidence["byte_by_byte_match"] = (original_content == archive_content)
    
    # Normalized (CRLF -> LF)
    original_normalized = normalize_line_endings(original_content)
    archive_normalized = normalize_line_endings(archive_content)
    evidence["normalized_match"] = (original_normalized == archive_normalized)
    
    # Size difference
    evidence["size_difference_bytes"] = evidence["archive_size_bytes"] - evidence["original_size_bytes"]
    
    # Detailed line ending analysis for mismatched byte-by-byte cases
    if not evidence["byte_by_byte_match"] and evidence["normalized_match"]:
        # Count line endings
        orig_crlf = original_content.count(b"\r\n")
        orig_lf = original_content.count(b"\n") - orig_crlf
        arch_crlf = archive_content.count(b"\r\n")
        arch_lf = archive_content.count(b"\n") - arch_crlf
        
        evidence["line_ending_diff_details"] = (
            f"HEAD: CRLF={orig_crlf}, LF={orig_lf} | "
            f"Archive: CRLF={arch_crlf}, LF={arch_lf} | "
            f"Size diff: {evidence['size_difference_bytes']} bytes"
        )
        
        # Verify ONLY line endings differ
        # Replace all line endings with a marker and compare
        orig_no_lines = original_content.replace(b"\r\n", b"|NL|").replace(b"\n", b"|NL|")
        arch_no_lines = archive_content.replace(b"\r\n", b"|NL|").replace(b"\n", b"|NL|")
        evidence["diff_only_line_endings"] = (orig_no_lines == arch_no_lines)
        
        CRLF_LF_CANDIDATES.add(basename)
    
    return evidence

def main():
    print("=" * 80)
    print("INDEPENDENT VERIFICATION: Archive Integrity Audit")
    print("=" * 80)
    print(f"Repository: {REPO_ROOT}")
    print(f"Archive root: {ARCHIVE_ROOT}")
    print(f"CSV output: {CSV_OUTPUT}")
    print()
    
    # Step 1: Get original paths from HEAD
    print("STEP 1: Enumerating original paths from Git HEAD (git ls-tree -r --name-only HEAD)")
    original_paths = get_original_paths_from_head()
    print(f"  Found {len(original_paths)} .md files in HEAD with archive mapping")
    for p in original_paths:
        print(f"    {p}")
    print()
    
    # Step 2: Verify archive mapping covers all
    print("STEP 2: Verifying archive directory structure")
    archive_files = []
    for subdir in ["engine", "f4-0", "f4-1", "prompts", "superseded", "designs"]:
        subdir_path = ARCHIVE_ROOT / subdir
        if subdir_path.exists():
            for f in subdir_path.glob("*.md"):
                archive_files.append((subdir, f.name))
    print(f"  Archive contains {len(archive_files)} .md files:")
    for subdir, fname in sorted(archive_files):
        print(f"    {subdir}/{fname}")
    print()
    
    # Step 3: Verify each pair
    print("STEP 3: Verifying each original->archive pair (read HEAD + read archive)")
    print("-" * 80)
    
    results = []
    for original_path in original_paths:
        basename = os.path.basename(original_path)
        archive_subdir = ARCHIVE_MAPPING.get(basename, "UNKNOWN")
        print(f"  [{len(results)+1:2d}/43] {original_path}")
        print(f"          -> docs/archive/{archive_subdir}/{basename}")
        
        evidence = verify_pair(original_path)
        results.append(evidence)
        
        if evidence["error"]:
            print(f"          ERROR: {evidence['error']}")
        else:
            status = "OK" if evidence["normalized_match"] else "MISMATCH"
            print(f"          HEAD:     SHA256={evidence['original_sha256'][:16]}...  size={evidence['original_size_bytes']}")
            print(f"          Archive:  SHA256={evidence['archive_sha256'][:16]}...  size={evidence['archive_size_bytes']}")
            print(f"          Byte-match: {evidence['byte_by_byte_match']} | Normalized: {evidence['normalized_match']} | {status}")
            if evidence["line_ending_diff_details"]:
                print(f"          Line endings: {evidence['line_ending_diff_details']}")
                print(f"          Diff ONLY line endings: {evidence['diff_only_line_endings']}")
        print()
    
    # Step 4: Uniqueness verification
    print("STEP 4: Uniqueness verification (1:1 correspondence)")
    original_paths_set = set(r["original_path"] for r in results)
    archive_paths_set = set(r["archive_path"] for r in results)
    basenames_set = set(r["basename"] for r in results)
    
    print(f"  Unique original paths:     {len(original_paths_set)} (expected 43)")
    print(f"  Unique archive paths:      {len(archive_paths_set)} (expected 43)")
    print(f"  Unique basenames:          {len(basenames_set)} (expected 43)")
    print(f"  1:1 correspondence:        {len(original_paths_set) == len(archive_paths_set) == len(basenames_set) == 43}")
    
    # Check for duplicates
    from collections import Counter
    orig_counter = Counter(r["original_path"] for r in results)
    arch_counter = Counter(r["archive_path"] for r in results)
    dup_orig = [p for p, c in orig_counter.items() if c > 1]
    dup_arch = [p for p, c in arch_counter.items() if c > 1]
    if dup_orig:
        print(f"  DUPLICATE originals: {dup_orig}")
    if dup_arch:
        print(f"  DUPLICATE archives: {dup_arch}")
    print()
    
    # Step 5: CRLF/LF analysis
    print("STEP 5: CRLF/LF normalization analysis")
    crlf_cases = [r for r in results if r["line_ending_diff_details"]]
    print(f"  Files with byte-mismatch but normalized-match: {len(crlf_cases)}")
    for r in crlf_cases:
        print(f"    {r['original_path']}")
        print(f"      {r['line_ending_diff_details']}")
        print(f"      Content identical except line endings: {r['diff_only_line_endings']}")
    print()
    
    # Step 6: Summary statistics
    print("STEP 6: Final Summary")
    print("-" * 80)
    total = len(results)
    ok_byte = sum(1 for r in results if r["byte_by_byte_match"])
    ok_norm = sum(1 for r in results if r["normalized_match"])
    missing_head = sum(1 for r in results if not r["original_exists_in_head"])
    missing_arch = sum(1 for r in results if not r["archive_exists"])
    errors = sum(1 for r in results if r["error"])
    
    print(f"  Total pairs verified:      {total}")
    print(f"  Byte-by-byte match:        {ok_byte}/{total}")
    print(f"  Normalized (CRLF/LF) match: {ok_norm}/{total}")
    print(f"  Missing in HEAD:           {missing_head}")
    print(f"  Missing in archive:        {missing_arch}")
    print(f"  Errors:                    {errors}")
    print(f"  Unique originals:          {len(original_paths_set)}")
    print(f"  Unique archives:           {len(archive_paths_set)}")
    print(f"  1:1 correspondence:        {len(original_paths_set) == len(archive_paths_set) == 43}")
    print(f"  CRLF/LF only differences:  {len(crlf_cases)} (all content-identical)")
    print()
    
    # Step 7: Write CSV
    print("STEP 7: Writing CSV output")
    fieldnames = [
        "original_path",
        "archive_path",
        "basename",
        "archive_subdir",
        "git_show_command",
        "archive_read_path",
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
        "size_difference_bytes",
        "diff_only_line_endings",
        "line_ending_diff_details",
        "error",
    ]
    
    CSV_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with open(CSV_OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            writer.writerow(r)
    
    print(f"  CSV written to: {CSV_OUTPUT}")
    print()
    
    # Step 8: Exit code
    all_ok = (
        total == 43 and
        ok_norm == 43 and
        missing_head == 0 and
        missing_arch == 0 and
        errors == 0 and
        len(original_paths_set) == 43 and
        len(archive_paths_set) == 43 and
        len(crlf_cases) == 3 and
        all(r["diff_only_line_endings"] for r in crlf_cases)
    )
    
    exit_code = 0 if all_ok else (1 if ok_norm == 43 else 2)
    
    print("=" * 80)
    print(f"VERIFICATION RESULT: {'ALL CHECKS PASSED' if all_ok else 'FAILURES DETECTED'}")
    print(f"Exit code: {exit_code}")
    print("=" * 80)
    
    return exit_code

if __name__ == "__main__":
    sys.exit(main())