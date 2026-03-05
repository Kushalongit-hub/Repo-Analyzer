"""Context builder module."""
import os
import subprocess
from pathlib import Path


def estimate_tokens(text: str) -> int:
    """Estimate token count (1 token ≈ 4 characters)."""
    return len(text) // 4


def read_file_lines(filepath: str, max_lines: int = 300) -> str:
    """Read up to max_lines from a file."""
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            lines = []
            for i, line in enumerate(f):
                if i >= max_lines:
                    break
                lines.append(line)
            return ''.join(lines)
    except Exception:
        return ""


def read_readme(repo_path: str) -> str:
    """Read README.md if it exists, truncate to 4000 chars."""
    readme_paths = ['README.md', 'readme.md', 'README.rst', 'README.txt', 'Readme.md']
    
    for readme_name in readme_paths:
        readme_path = Path(repo_path) / readme_name
        if readme_path.exists():
            try:
                content = readme_path.read_text(encoding='utf-8', errors='ignore')
                if len(content) > 4000:
                    content = content[:4000] + "\n... (truncated)"
                return content
            except Exception:
                continue
    
    return ""


def read_license(repo_path: str) -> str:
    """Read LICENSE file first line."""
    license_paths = ['LICENSE', 'LICENSE.txt', 'LICENSE.md', 'license', 'license.txt']
    
    for license_name in license_paths:
        license_path = Path(repo_path) / license_name
        if license_path.exists():
            try:
                content = license_path.read_text(encoding='utf-8', errors='ignore')
                return content.split('\n')[0].strip()
            except Exception:
                continue
    
    return "Unknown"


def check_project_signals(repo_path: str, walk_data: list[dict], dep_data: list[dict], scan_data: list[dict]) -> dict:
    """Build Project Signals section by scanning the repo."""
    repo_path_obj = Path(repo_path)
    signals = {}
    
    # File paths for easy checking
    all_paths = [f['path'].lower() for f in walk_data]
    all_filenames = [Path(p).name.lower() for p in all_paths]
    
    # CI/CD detection
    has_cicd = any([
        (repo_path_obj / '.github' / 'workflows').exists(),
        (repo_path_obj / '.gitlab-ci.yml').exists(),
        (repo_path_obj / 'Jenkinsfile').exists(),
        (repo_path_obj / '.travis.yml').exists(),
        (repo_path_obj / 'azure-pipelines.yml').exists(),
    ])
    signals['has_ci_cd'] = has_cicd
    
    # Docker detection
    has_docker = any([
        (repo_path_obj / 'Dockerfile').exists(),
        (repo_path_obj / 'docker-compose.yml').exists(),
        (repo_path_obj / 'docker-compose.yaml').exists(),
        (repo_path_obj / '.dockerignore').exists(),
    ])
    signals['has_docker'] = has_docker
    
    # Test files count
    test_files = [f for f in all_filenames if 'test' in f or 'spec' in f]
    signals['test_file_count'] = len(test_files)
    signals['has_tests'] = len(test_files) > 0
    
    # Docs folder detection
    has_docs = any([
        (repo_path_obj / 'docs').is_dir(),
        (repo_path_obj / 'documentation').is_dir(),
        (repo_path_obj / 'wiki').is_dir(),
        (repo_path_obj / 'doc').is_dir(),
    ])
    signals['has_docs_folder'] = has_docs
    
    # API definition detection
    has_api_def = any([
        (repo_path_obj / 'openapi.yaml').exists(),
        (repo_path_obj / 'openapi.json').exists(),
        (repo_path_obj / 'swagger.yaml').exists(),
        (repo_path_obj / 'swagger.json').exists(),
        any('.proto' in p for p in all_paths),
    ])
    signals['has_api_definition'] = has_api_def
    
    # Database detection from dependencies
    db_keywords = ['prisma', 'sqlalchemy', 'mongoose', 'diesel', 'postgres', 'mysql', 'sqlite', 'mongodb', 'redis', 'dynamodb', 'firebase', 'supabase']
    has_db = False
    for entry in dep_data:
        if not isinstance(entry, dict):
            continue
        for dep in entry.get('dependencies', []):
            dep_name = dep.get('name', '').lower()
            if any(db in dep_name for db in db_keywords):
                has_db = True
                break
        if has_db:
            break
    signals['has_database'] = has_db
    
    # Auth detection from dependencies
    auth_keywords = ['jwt', 'oauth', 'passport', 'auth', 'bcrypt', 'argon2', 'keycloak', 'cognito']
    has_auth = False
    for entry in dep_data:
        if not isinstance(entry, dict):
            continue
        for dep in entry.get('dependencies', []):
            dep_name = dep.get('name', '').lower()
            if any(auth in dep_name for auth in auth_keywords):
                has_auth = True
                break
        if has_auth:
            break
    signals['has_authentication'] = has_auth
    
    # License
    signals['license'] = read_license(repo_path)
    
    # File and line counts
    signals['total_file_count'] = len(walk_data)
    signals['total_line_count'] = sum(item.get('lines', 0) for item in scan_data)
    
    # Commit count (if git available)
    try:
        result = subprocess.run(
            ['git', '-C', repo_path, 'rev-list', '--count', 'HEAD'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            signals['commit_count'] = int(result.stdout.strip())
        else:
            signals['commit_count'] = None
    except Exception:
        signals['commit_count'] = None
    
    return signals


def get_key_source_files(repo_path: str, walk_data: list[dict], scan_data: list[dict]) -> list[dict]:
    """Get the 5 largest non-test, non-config source files."""
    repo_path_obj = Path(repo_path)
    
    # Build scan data lookup
    scan_lookup = {item['path']: item for item in scan_data}
    
    # Filter out test files, config files, and non-source files
    exclude_patterns = ['test', 'spec', 'config', '.json', '.yaml', '.yml', '.toml', '.ini', '.md', '.txt']
    source_files = []
    
    for f in walk_data:
        path = f['path']
        filename = Path(path).name.lower()
        
        # Skip if contains exclude patterns
        if any(pat in filename.lower() or pat in path.lower() for pat in exclude_patterns):
            continue
        
        # Skip if no language detected
        if not f.get('language'):
            continue
        
        # Get line count from scan_data
        lines = scan_lookup.get(path, {}).get('lines', 0)
        
        source_files.append({
            'path': path,
            'language': f.get('language', 'Unknown'),
            'lines': lines,
            'size_bytes': f.get('size_bytes', 0)
        })
    
    # Sort by line count (descending) and take top 5
    source_files.sort(key=lambda x: -x['lines'])
    return source_files[:5]


def build_context(repo_path: str, walk_data: list[dict], dep_data: list[dict], scan_data: list[dict]) -> str:
    """
    Build context string for NIM API from collected data.
    
    Args:
        repo_path: Path to repository
        walk_data: Output from walk_repo
        dep_data: Output from dep-extractor
        scan_data: Output from scanner
        
    Returns:
        Formatted context string (capped at ~12000 tokens)
    """
    parts = []
    repo_path_obj = Path(repo_path)
    
    # Add README (up to 4000 chars)
    readme = read_readme(repo_path)
    if readme:
        parts.append("=== README ===")
        parts.append(readme)
        parts.append("")
    
    # Add Project Signals
    signals = check_project_signals(repo_path, walk_data, dep_data, scan_data)
    parts.append("=== PROJECT SIGNALS ===")
    parts.append(f"CI/CD: {'Yes' if signals['has_ci_cd'] else 'No'}")
    parts.append(f"Docker: {'Yes' if signals['has_docker'] else 'No'}")
    parts.append(f"Tests: {signals['test_file_count']} test files")
    parts.append(f"Documentation folder: {'Yes' if signals['has_docs_folder'] else 'No'}")
    parts.append(f"API Definition: {'Yes' if signals['has_api_definition'] else 'No'}")
    parts.append(f"Database: {'Yes' if signals['has_database'] else 'No'}")
    parts.append(f"Authentication: {'Yes' if signals['has_authentication'] else 'No'}")
    parts.append(f"License: {signals['license']}")
    parts.append(f"Total files: {signals['total_file_count']}")
    parts.append(f"Total lines: {signals['total_line_count']}")
    if signals['commit_count'] is not None:
        parts.append(f"Git commits: {signals['commit_count']}")
    parts.append("")
    
    # Add file map summary
    parts.append("=== FILE MAP ===")
    total_files = len(walk_data)
    total_lines = sum(item.get('lines', 0) for item in scan_data)
    entrypoints = [f for f in walk_data if f.get('is_entrypoint')]
    
    parts.append(f"Total files: {total_files}")
    parts.append(f"Total lines: {total_lines}")
    parts.append(f"Entrypoints: {len(entrypoints)}")
    parts.append("")
    
    # Language breakdown
    lang_counts = {}
    for f in walk_data:
        lang = f.get('language') or 'Unknown'
        lang_counts[lang] = lang_counts.get(lang, 0) + 1
    
    parts.append("Languages:")
    for lang, count in sorted(lang_counts.items(), key=lambda x: -x[1]):
        parts.append(f"  {lang}: {count}")
    parts.append("")
    
    # Add dependencies
    if dep_data:
        parts.append("=== DEPENDENCIES ===")
        for entry in dep_data:
            if not isinstance(entry, dict):
                continue
            lang = entry.get('language', 'Unknown')
            pkg_mgr = entry.get('package_manager', 'Unknown')
            deps = entry.get('dependencies', [])
            parts.append(f"{lang} ({pkg_mgr}):")
            for dep in deps[:25]:  # Increased limit
                name = dep.get('name', 'unknown')
                version = dep.get('version', '*')
                parts.append(f"  - {name}@{version}")
            if len(deps) > 25:
                parts.append(f"  ... and {len(deps) - 25} more")
        parts.append("")
    
    # Add Key Source Files (5 largest, up to 200 lines each)
    parts.append("=== KEY SOURCE FILES ===")
    key_files = get_key_source_files(repo_path, walk_data, scan_data)
    key_file_contents = []
    
    for kf in key_files:
        filepath = repo_path_obj / kf['path']
        content = read_file_lines(str(filepath), 200)
        if content:
            key_file_contents.append((kf['path'], kf['language'], kf['lines'], content))
    
    for path, lang, lines, content in key_file_contents:
        parts.append(f"\n--- {path} (Language: {lang}, Lines: {lines}) ---")
        parts.append(content)
    parts.append("")
    
    # Add Entry Points (up to 5, first 500 lines each)
    parts.append("=== ENTRYPOINT SOURCE CODE ===")
    sorted_entrypoints = sorted(
        entrypoints,
        key=lambda x: (not Path(x['path']).name.startswith('main'), -x.get('size_bytes', 0))
    )[:5]  # Limit to 5
    
    entrypoint_contents = []
    for ep in sorted_entrypoints:
        filepath = repo_path_obj / ep['path']
        content = read_file_lines(str(filepath), 500)  # Increased to 500 lines
        if content:
            entrypoint_contents.append((ep['path'], content))
    
    for path, content in entrypoint_contents:
        parts.append(f"\n--- {path} ---")
        parts.append(content)
    
    # Build initial context
    context = '\n'.join(parts)
    
    # Check token count and truncate if needed
    max_tokens = 12000  # Increased from 7500
    current_tokens = estimate_tokens(context)
    
    if current_tokens > max_tokens:
        # Truncate key source files first, then entry points
        # Never truncate README or Project Signals
        
        parts_truncated = parts.copy()
        
        # Find and shorten key source files section
        key_source_idx = None
        entrypoint_idx = None
        for i, part in enumerate(parts_truncated):
            if part == "=== KEY SOURCE FILES ===":
                key_source_idx = i
            elif part == "=== ENTRYPOINT SOURCE CODE ===":
                entrypoint_idx = i
        
        if key_source_idx is not None and entrypoint_idx is not None:
            # Keep only section headers for key source files
            parts_truncated = (
                parts_truncated[:key_source_idx + 1] +
                ["\n[Key source files truncated due to size limits]"] +
                parts_truncated[entrypoint_idx:]
            )
        
        context = '\n'.join(parts_truncated)
        
        # If still too long, truncate entry points
        if estimate_tokens(context) > max_tokens:
            parts_final = []
            for part in parts_truncated:
                if part == "=== ENTRYPOINT SOURCE CODE ===":
                    parts_final.append(part)
                    parts_final.append("\n[Entry point source code truncated due to size limits]")
                    break
                else:
                    parts_final.append(part)
            context = '\n'.join(parts_final)
    
    return context
