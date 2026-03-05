#!/usr/bin/env python3
"""Python-based file scanner - used as fallback when C++ scanner not available."""
import json
import os
import sys
from pathlib import Path


def is_config_file(filename: str) -> bool:
    """Check if file is a config file."""
    config_exts = {'.json', '.yaml', '.yml', '.toml', '.ini', '.env', '.cfg', '.conf'}
    return any(filename.lower().endswith(ext) for ext in config_exts)


def has_test_in_name(filename: str) -> bool:
    """Check if filename contains test or spec."""
    lower = filename.lower()
    return 'test' in lower or 'spec' in lower


def is_binary_file(filepath: str) -> bool:
    """Check if a file is binary."""
    try:
        with open(filepath, 'rb') as f:
            chunk = f.read(1024)
            if b'\x00' in chunk:
                return True
            non_printable = sum(1 for b in chunk if b < 32 and b not in (9, 10, 13))
            if len(chunk) > 0 and non_printable / len(chunk) > 0.3:
                return True
            return False
    except Exception:
        return True


def count_lines(filepath: str) -> int:
    """Count lines in a file."""
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            return sum(1 for _ in f)
    except Exception:
        return 0


def should_skip_dir(dirname: str) -> bool:
    """Check if directory should be skipped."""
    skip_dirs = {'.git', 'node_modules', '__pycache__', '.venv', 'venv', 
                 '.env', 'env', 'target', 'build', 'dist', '.idea', 
                 '.vscode', '.github', '.gitlab', '__MACOSX'}
    return dirname in skip_dirs or dirname.startswith('.')


def should_skip_extension(ext: str) -> bool:
    """Check if file extension should be skipped."""
    skip_exts = {'.pyc', '.pyo', '.class', '.o', '.obj', '.exe', '.dll', 
                 '.so', '.dylib', '.a', '.lib', '.zip', '.tar', '.gz', 
                 '.bz2', '.7z', '.rar', '.jar', '.war', '.ear', '.whl', 
                 '.egg', '.png', '.jpg', '.jpeg', '.gif', '.bmp', '.ico', 
                 '.svg', '.mp3', '.mp4', '.avi', '.mov', '.woff', '.woff2', 
                 '.ttf', '.otf', '.eot', '.pdf', '.doc', '.docx', '.xls', 
                 '.xlsx', '.db', '.sqlite', '.sqlite3'}
    return ext.lower() in skip_exts


def scan_directory(repo_path: str, current_path: str, results: list) -> None:
    """Recursively scan directory."""
    try:
        for entry in os.scandir(current_path):
            if entry.is_dir(follow_symlinks=False):
                if not should_skip_dir(entry.name):
                    scan_directory(repo_path, entry.path, results)
            elif entry.is_file(follow_symlinks=False):
                filename = entry.name
                
                # Skip hidden files
                if filename.startswith('.'):
                    continue
                
                # Check extension
                ext = Path(filename).suffix.lower()
                if should_skip_extension(ext):
                    continue
                
                # Skip binary files
                if is_binary_file(entry.path):
                    continue
                
                # Get relative path
                rel_path = os.path.relpath(entry.path, repo_path)
                
                results.append({
                    'path': rel_path,
                    'lines': count_lines(entry.path),
                    'has_tests': has_test_in_name(filename),
                    'is_config': is_config_file(filename)
                })
    except PermissionError:
        pass  # Silently skip directories we can't read


def main():
    if len(sys.argv) < 2:
        print("Usage: scanner.py <repo_path>", file=sys.stderr)
        sys.exit(1)
    
    repo_path = sys.argv[1]
    
    if not os.path.isdir(repo_path):
        print(f"Error: Path is not a directory: {repo_path}", file=sys.stderr)
        sys.exit(1)
    
    results = []
    scan_directory(repo_path, repo_path, results)
    
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
