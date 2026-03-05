"""Repository traverser module."""
import os
from pathlib import Path


EXTENSION_TO_LANGUAGE = {
    '.py': 'Python',
    '.js': 'JavaScript',
    '.ts': 'TypeScript',
    '.jsx': 'JavaScript',
    '.tsx': 'TypeScript',
    '.rs': 'Rust',
    '.cpp': 'C++',
    '.cc': 'C++',
    '.cxx': 'C++',
    '.c': 'C',
    '.h': 'C/C++',
    '.hpp': 'C++',
    '.java': 'Java',
    '.go': 'Go',
    '.rb': 'Ruby',
    '.php': 'PHP',
    '.swift': 'Swift',
    '.kt': 'Kotlin',
    '.scala': 'Scala',
    '.r': 'R',
    '.m': 'Objective-C',
    '.cs': 'C#',
    '.fs': 'F#',
    '.ex': 'Elixir',
    '.exs': 'Elixir',
    '.erl': 'Erlang',
    '.hs': 'Haskell',
    '.lhs': 'Haskell',
    '.jl': 'Julia',
    '.lua': 'Lua',
    '.pl': 'Perl',
    '.pm': 'Perl',
    '.t': 'Perl',
    '.sh': 'Shell',
    '.bash': 'Shell',
    '.zsh': 'Shell',
    '.fish': 'Shell',
    '.ps1': 'PowerShell',
    '.sql': 'SQL',
    '.html': 'HTML',
    '.htm': 'HTML',
    '.css': 'CSS',
    '.scss': 'SCSS',
    '.sass': 'Sass',
    '.less': 'Less',
    '.xml': 'XML',
    '.yaml': 'YAML',
    '.yml': 'YAML',
    '.json': 'JSON',
    '.toml': 'TOML',
    '.ini': 'INI',
    '.cfg': 'Config',
    '.conf': 'Config',
    '.md': 'Markdown',
    '.rst': 'reStructuredText',
    '.dockerfile': 'Dockerfile',
    '.tf': 'Terraform',
    '.tfvars': 'Terraform',
    '.proto': 'Protocol Buffers',
    '.graphql': 'GraphQL',
    '.gql': 'GraphQL',
}

ENTRYPOINT_NAMES = {
    'main.py', 'index.js', 'main.rs', 'main.cpp',
    'app.py', 'server.py', 'index.ts', 'main.go',
    'app.js', 'app.ts', 'server.js', 'server.ts',
    'index.jsx', 'index.tsx', 'main.ts', 'main.tsx',
    'start.js', 'start.ts', 'bootstrap.js', 'bootstrap.ts',
    'cli.py', 'manage.py', 'wsgi.py', 'asgi.py',
    'Cargo.toml', 'package.json', 'setup.py', 'pom.xml',
    'build.gradle', 'go.mod', 'requirements.txt',
}

SKIP_DIRS = {'.git', 'node_modules', '__pycache__', '.venv', 'venv', '.env', 'env', 'target', 'build', 'dist', '.idea', '.vscode', '.github', '.gitlab', '__MACOSX'}
SKIP_EXTENSIONS = {'.pyc', '.pyo', '.class', '.o', '.obj', '.exe', '.dll', '.so', '.dylib', '.a', '.lib', '.zip', '.tar', '.gz', '.bz2', '.7z', '.rar', '.jar', '.war', '.ear', '.whl', '.egg', '.png', '.jpg', '.jpeg', '.gif', '.bmp', '.ico', '.svg', '.mp3', '.mp4', '.avi', '.mov', '.woff', '.woff2', '.ttf', '.otf', '.eot', '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.db', '.sqlite', '.sqlite3'}


def is_binary_file(filepath: str) -> bool:
    """Check if a file is binary by reading first 1024 bytes."""
    try:
        with open(filepath, 'rb') as f:
            chunk = f.read(1024)
            if b'\x00' in chunk:
                return True
            # Check for high ratio of non-printable chars
            non_printable = sum(1 for b in chunk if b < 32 and b not in (9, 10, 13))
            if len(chunk) > 0 and non_printable / len(chunk) > 0.3:
                return True
            return False
    except Exception:
        return True


def has_shebang(filepath: str) -> bool:
    """Check if file has a shebang line."""
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            first_line = f.readline()
            return first_line.startswith('#!')
    except Exception:
        return False


def detect_language(filepath: str) -> str | None:
    """Detect programming language from file extension."""
    ext = Path(filepath).suffix.lower()
    return EXTENSION_TO_LANGUAGE.get(ext)


def is_entrypoint(filepath: str, repo_path: str) -> bool:
    """Determine if a file is an entrypoint."""
    filename = Path(filepath).name
    
    # Check if filename matches known entrypoint names
    if filename in ENTRYPOINT_NAMES:
        return True
    
    # Check if it's in root with a shebang
    rel_path = Path(filepath).relative_to(Path(repo_path))
    if len(rel_path.parts) == 1 and has_shebang(filepath):
        return True
    
    return False


def walk_repo(repo_path: str) -> list[dict]:
    """
    Recursively walk the repository and collect file information.
    
    Args:
        repo_path: Path to the repository root
        
    Returns:
        List of file info dicts with keys: path, language, size_bytes, is_entrypoint
    """
    results = []
    repo_path_obj = Path(repo_path).resolve()
    
    if not repo_path_obj.exists():
        raise FileNotFoundError(f"Repository path not found: {repo_path}")
    
    if not repo_path_obj.is_dir():
        raise NotADirectoryError(f"Path is not a directory: {repo_path}")
    
    for root, dirs, files in os.walk(repo_path_obj):
        # Skip unwanted directories
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('.')]
        
        for filename in files:
            filepath = Path(root) / filename
            
            # Skip hidden files
            if filename.startswith('.'):
                continue
            
            # Check extension
            ext = filepath.suffix.lower()
            if ext in SKIP_EXTENSIONS:
                continue
            
            # Skip binary files
            if is_binary_file(str(filepath)):
                continue
            
            # Get file info
            try:
                size = filepath.stat().st_size
            except OSError:
                continue
            
            language = detect_language(str(filepath))
            entrypoint = is_entrypoint(str(filepath), str(repo_path_obj))
            
            results.append({
                'path': str(filepath.relative_to(repo_path_obj)),
                'language': language,
                'size_bytes': size,
                'is_entrypoint': entrypoint,
            })
    
    return results


if __name__ == '__main__':
    import sys
    import json
    
    if len(sys.argv) < 2:
        print("Usage: python traverser.py <repo_path>", file=sys.stderr)
        sys.exit(1)
    
    try:
        files = walk_repo(sys.argv[1])
        print(json.dumps(files, indent=2))
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
