#!/usr/bin/env python3
"""Main orchestrator for repository analysis with FastAPI."""
import argparse
import json
import os
import subprocess
import sys
import threading
import tempfile
import shutil
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# Import core modules
sys.path.insert(0, str(Path(__file__).parent / 'core'))
from traverser import walk_repo
from context_builder import build_context
from nim_client import call_nim
from output_writer import save_summary

# FastAPI app
app = FastAPI(title="RepoAnalyzer API", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state for tracking analysis progress
analysis_state = {
    "status": "idle",  # idle, cloning, scanning, analyzing, done, error
    "message": "",
    "repo_url": "",
    "temp_dir": None,
    "error": None
}

# Load environment variables
env_path = Path(__file__).parent / '.env'
if env_path.exists():
    load_dotenv(env_path)

API_KEY = os.getenv('NVIDIA_NIM_API_KEY')


class AnalyzeRequest(BaseModel):
    url: str


class StatusResponse(BaseModel):
    status: str
    message: str


class StartResponse(BaseModel):
    started: bool


def run_dep_extractor(repo_path: str) -> list[dict]:
    """Run Rust dependency extractor and return parsed JSON."""
    extractor_release = Path(__file__).parent / 'dep-extractor' / 'target' / 'release' / 'dep-extractor'
    extractor_debug = Path(__file__).parent / 'dep-extractor' / 'target' / 'debug' / 'dep-extractor'
    
    if sys.platform == 'win32':
        extractor_release = extractor_release.with_suffix('.exe')
        extractor_debug = extractor_debug.with_suffix('.exe')
    
    if extractor_release.exists():
        extractor_path = extractor_release
    elif extractor_debug.exists():
        extractor_path = extractor_debug
    else:
        raise FileNotFoundError(f"dep-extractor not found. Run 'cargo build' in dep-extractor/")
    
    result = subprocess.run(
        [str(extractor_path), repo_path],
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        raise RuntimeError(f"dep-extractor failed: {result.stderr}")
    
    return json.loads(result.stdout)


def run_scanner(repo_path: str) -> list[dict]:
    """Run Python scanner."""
    scanner_py = Path(__file__).parent / 'scanner' / 'build' / 'scanner.py'
    
    if scanner_py.exists():
        cmd = [sys.executable, str(scanner_py), repo_path]
    else:
        raise FileNotFoundError(f"scanner.py not found at {scanner_py}")
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.returncode != 0:
        raise RuntimeError(f"scanner failed: {result.stderr}")
    
    return json.loads(result.stdout)


def clone_repository(repo_url: str, temp_dir: str) -> str:
    """Clone a repository to a temporary directory."""
    repo_name = repo_url.split('/')[-1].replace('.git', '')
    clone_path = Path(temp_dir) / repo_name
    
    result = subprocess.run(
        ['git', 'clone', '--depth', '1', repo_url, str(clone_path)],
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        raise RuntimeError(f"Failed to clone repository: {result.stderr}")
    
    return str(clone_path)


def run_analysis_pipeline(repo_url: str, temp_dir: str):
    """Run the full analysis pipeline."""
    global analysis_state
    
    try:
        # Step 1: Clone
        analysis_state["status"] = "cloning"
        analysis_state["message"] = "Cloning repository..."
        repo_path = clone_repository(repo_url, temp_dir)
        
        # Step 2: Traverse
        analysis_state["status"] = "scanning"
        analysis_state["message"] = "Scanning files..."
        walk_data = walk_repo(repo_path)
        
        # Step 3: Extract dependencies
        try:
            dep_data = run_dep_extractor(repo_path)
        except Exception as e:
            print(f"Warning: Dependency extraction failed: {e}")
            dep_data = []
        
        # Step 4: Deep scan
        try:
            scan_data = run_scanner(repo_path)
        except Exception as e:
            print(f"Warning: File scanning failed: {e}")
            scan_data = []
        
        # Step 5: Build context and call NIM
        analysis_state["status"] = "analyzing"
        analysis_state["message"] = "Sending to NVIDIA NIM..."
        
        if not API_KEY:
            raise RuntimeError("NVIDIA_NIM_API_KEY not found in environment")
        
        context = build_context(repo_path, walk_data, dep_data, scan_data)
        summary = call_nim(context, API_KEY, "meta/llama-3.1-70b-instruct")
        
        # Add dependencies to summary
        summary["dependencies"] = dep_data
        
        # Save summary
        save_summary(summary)
        
        # Done
        analysis_state["status"] = "done"
        analysis_state["message"] = "Analysis complete!"
        
    except Exception as e:
        analysis_state["status"] = "error"
        analysis_state["message"] = str(e)
        analysis_state["error"] = str(e)
        print(f"Analysis error: {e}")


@app.post("/analyze", response_model=StartResponse)
async def analyze_repo(request: AnalyzeRequest, background_tasks: BackgroundTasks):
    """Start analyzing a repository."""
    global analysis_state
    
    # Reset state
    analysis_state["status"] = "cloning"
    analysis_state["message"] = "Starting analysis..."
    analysis_state["repo_url"] = request.url
    analysis_state["error"] = None
    
    # Create temp directory
    temp_dir = tempfile.mkdtemp(prefix="repo_analysis_")
    analysis_state["temp_dir"] = temp_dir
    
    # Start analysis in background thread
    thread = threading.Thread(
        target=run_analysis_pipeline,
        args=(request.url, temp_dir)
    )
    thread.start()
    
    return {"started": True}


@app.get("/status", response_model=StatusResponse)
async def get_status():
    """Get current analysis status."""
    return {
        "status": analysis_state["status"],
        "message": analysis_state["message"]
    }


@app.get("/summary")
async def get_summary():
    """Get the analysis summary."""
    output_file = Path(__file__).parent / 'output' / 'summary.json'
    
    if not output_file.exists():
        raise HTTPException(status_code=404, detail="Summary not found")
    
    try:
        with open(output_file, 'r') as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read summary: {str(e)}")


# CLI mode for backward compatibility
def run_cli():
    parser = argparse.ArgumentParser(description='Analyze a repository using NVIDIA NIM')
    parser.add_argument('--repo', required=True, help='Path to the repository to analyze')
    parser.add_argument('--model', default='meta/llama-3.1-70b-instruct', help='NIM model to use')
    args = parser.parse_args()
    
    if not API_KEY:
        print("Error: NVIDIA_NIM_API_KEY not found in environment", file=sys.stderr)
        print("Create a .env file with: NVIDIA_NIM_API_KEY=your_key_here", file=sys.stderr)
        sys.exit(1)
    
    repo_path = Path(args.repo).resolve()
    if not repo_path.exists():
        print(f"Error: Repository path does not exist: {repo_path}", file=sys.stderr)
        sys.exit(1)
    
    if not repo_path.is_dir():
        print(f"Error: Path is not a directory: {repo_path}", file=sys.stderr)
        sys.exit(1)
    
    print(f"Analyzing repository: {repo_path}")
    print()
    
    try:
        # Step 1: Traverse repository
        print("Step 1/5: Traversing repository...")
        walk_data = walk_repo(str(repo_path))
        print(f"  Found {len(walk_data)} files")
        
        # Step 2: Extract dependencies
        print("Step 2/5: Extracting dependencies...")
        try:
            dep_data = run_dep_extractor(str(repo_path))
            total_deps = sum(len(e.get('dependencies', [])) for e in dep_data)
            print(f"  Found {total_deps} dependencies from {len(dep_data)} manifest files")
        except FileNotFoundError as e:
            print(f"  Warning: {e}")
            dep_data = []
        except RuntimeError as e:
            print(f"  Warning: {e}")
            dep_data = []
        
        # Step 3: Deep scan files
        print("Step 3/5: Scanning files...")
        try:
            scan_data = run_scanner(str(repo_path))
            total_lines = sum(f.get('lines', 0) for f in scan_data)
            print(f"  Scanned {len(scan_data)} files, {total_lines} total lines")
        except FileNotFoundError as e:
            print(f"  Warning: {e}")
            scan_data = []
        except RuntimeError as e:
            print(f"  Warning: {e}")
            scan_data = []
        
        # Step 4: Build context
        print("Step 4/5: Building context...")
        context = build_context(str(repo_path), walk_data, dep_data, scan_data)
        print(f"  Context size: ~{len(context) // 4} tokens")
        
        # Step 5: Call NIM API
        print("Step 5/5: Analyzing with NVIDIA NIM...")
        summary = call_nim(context, API_KEY, args.model)
        
        # Save and display results
        save_summary(summary)
        
        print("\n✓ Analysis complete!")
        print(f"  View results at: http://localhost:5173")
        
    except Exception as e:
        print(f"\nError: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    # Check if running as CLI or server
    if len(sys.argv) > 1 and sys.argv[1] in ['--repo', '--help', '-h']:
        run_cli()
    else:
        # Run as FastAPI server
        uvicorn.run(app, host="0.0.0.0", port=8000)
