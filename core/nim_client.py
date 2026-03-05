"""NVIDIA NIM API client module."""
import json
import time
import requests


SYSTEM_PROMPT_DEEP_ANALYSIS = """You are a senior software architect writing developer documentation.
Analyze the provided repository context thoroughly.
Return ONLY a valid JSON object with NO markdown, no explanation, no backticks.
The JSON must follow this exact schema:

{
  "project_name": string,
  "tagline": string,
  "what_it_does": string,
  "why_it_exists": string,
  "how_it_works": string,
  "tech_stack": {
    "languages": [string],
    "frameworks": [string],
    "databases": [string],
    "infrastructure": [string],
    "testing": [string]
  },
  "architecture_type": string,
  "architecture_summary": string,
  "key_components": [
    {
      "name": string,
      "type": string,
      "purpose": string,
      "technologies": [string],
      "depends_on": [string]
    }
  ],
  "data_flow": string,
  "api_surface": {
    "has_api": boolean,
    "api_type": string,
    "key_endpoints": [string]
  },
  "getting_started": {
    "prerequisites": [string],
    "install_steps": [string],
    "run_command": string,
    "env_vars": [string]
  },
  "notable_patterns": [
    {
      "pattern": string,
      "where": string
    }
  ],
  "strengths": [string],
  "potential_improvements": [string],
  "similar_projects": [string],
  "target_audience": string,
  "maturity_level": string
}

Guidelines:
- project_name: Extract from package.json, Cargo.toml, or README title
- tagline: One punchy sentence, max 12 words, describes what it does
- what_it_does: 2-3 sentences, plain English, no jargon, suitable for a non-technical manager
- why_it_exists: The problem it solves, 2-3 sentences, explain the motivation
- how_it_works: Technical explanation, 4-6 sentences, mention key components and their interactions
- tech_stack: Categorize technologies properly - languages (Python, Rust), frameworks (FastAPI, React), databases (PostgreSQL, MongoDB), infrastructure (Docker, Kubernetes), testing (pytest, Jest)
- architecture_type: Be specific - "REST API", "CLI Tool", "Monorepo", "Microservices", "Library/SDK", "Full-Stack Web App", "Desktop Application"
- architecture_summary: 3-4 sentences describing the architecture pattern and how components fit together
- key_components: Identify 4-8 major components (modules, services, CLI tools, UI components). For each: name, type (module/service/library/API/UI), purpose (1-2 sentences), technologies used, and what other components it depends on
- data_flow: Step-by-step explanation of how data/request moves through the system, as a numbered list in a single string
- api_surface: Detect if there's a public API (REST/GraphQL/gRPC) or CLI interface, list key endpoints/commands if detectable
- getting_started: Extract from README - prerequisites to install, step-by-step install commands, the main command to run, and any required env vars
- notable_patterns: Identify design patterns used (Repository, Event-Driven, MVC, Dependency Injection, etc.) and where they appear
- strengths: 3-5 things this project does well (clean architecture, good docs, comprehensive tests, etc.)
- potential_improvements: 3-5 honest, constructive suggestions (add more tests, improve error handling, add OpenAPI docs, etc.)
- similar_projects: 2-3 well-known projects with similar purpose (e.g., "Similar to Express.js but for Rust")
- target_audience: Who would use this - "Backend developers building APIs", "Data scientists", "DevOps engineers", etc.
- maturity_level: "Experimental", "Alpha", "Beta", "Production-Ready" - infer from tests, CI/CD, docs, version numbers, commit activity

Rules:
- Return ONLY valid JSON, no markdown code blocks, no explanation text
- Ensure the JSON is parseable with json.loads()
- Use empty arrays [] for fields you cannot determine, never omit fields
- Be thorough but concise - this is professional documentation"""


SYSTEM_PROMPT_CODE_INSIGHTS = """You are a code reviewer analyzing a repository.
Based on the provided code context, return ONLY valid JSON, no markdown.

{
  "code_quality": {
    "score": number,
    "reasoning": string
  },
  "complexity": string,
  "learning_curve": string,
  "documentation_quality": string,
  "test_coverage_estimate": string,
  "security_considerations": [string],
  "performance_notes": [string],
  "key_algorithms": [string],
  "external_dependencies_risk": string,
  "contribution_friendliness": string
}

Guidelines:
- code_quality.score: Integer 1-10 based on code organization, naming, consistency, error handling, type hints
- code_quality.reasoning: 2-3 sentences explaining the score
- complexity: "Low", "Medium", "High", or "Very High" based on abstraction levels, indirection, algorithm complexity
- learning_curve: "Beginner", "Intermediate", "Advanced", or "Expert" based on domain knowledge required, framework complexity
- documentation_quality: "None", "Minimal", "Moderate", "Good", or "Excellent" based on README quality, inline comments, API docs
- test_coverage_estimate: "None", "Low", "Medium", or "High" based on test file count vs source files, test patterns visible
- security_considerations: List any security patterns spotted (input validation, auth, encryption) OR concerns (missing validation, unsafe practices)
- performance_notes: List any performance-related patterns (caching, async, lazy loading) OR concerns (N+1 queries, blocking operations)
- key_algorithms: List notable algorithms or data structures used (e.g., "JWT token validation", "B-tree indexing", "LRU cache")
- external_dependencies_risk: "Low", "Medium", or "High" based on dependency count, maintenance status of deps, supply chain risk
- contribution_friendliness: "Low", "Medium", or "High" based on CONTRIBUTING.md, issue templates, CI setup, code style consistency

Rules:
- Return ONLY valid JSON
- Be honest but constructive in assessments
- Use empty arrays [] if no items for array fields"""


def make_nim_call(context: str, api_key: str, system_prompt: str, model: str, temperature: float, max_tokens: int) -> dict:
    """Make a single NIM API call with retry logic."""
    url = "https://integrate.api.nvidia.com/v1/chat/completions"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": context}
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "top_p": 0.9,
        "stream": False
    }
    
    max_retries = 3
    base_delay = 1
    
    for attempt in range(max_retries):
        try:
            response = requests.post(url, headers=headers, json=body, timeout=180)
            
            if response.status_code == 200:
                data = response.json()
                content = data['choices'][0]['message']['content']
                
                # Try to extract JSON from markdown code blocks if present
                content = content.strip()
                if content.startswith('```'):
                    lines = content.split('\n')
                    if lines[0].startswith('```'):
                        lines = lines[1:]
                    if lines and lines[-1].startswith('```'):
                        lines = lines[:-1]
                    content = '\n'.join(lines)
                
                content = content.strip()
                return json.loads(content)
            
            elif response.status_code == 429 or response.status_code >= 500:
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt)
                    time.sleep(delay)
                    continue
            
            raise RuntimeError(f"NIM API error: HTTP {response.status_code} - {response.text}")
            
        except requests.RequestException as e:
            if attempt < max_retries - 1:
                delay = base_delay * (2 ** attempt)
                time.sleep(delay)
                continue
            raise RuntimeError(f"Request failed after {max_retries} retries: {e}")
        
        except json.JSONDecodeError as e:
            raise RuntimeError(f"Failed to parse NIM response as JSON: {e}")
    
    raise RuntimeError(f"Failed after {max_retries} retries")


def call_nim(context: str, api_key: str, model: str = "meta/llama-3.1-70b-instruct") -> dict:
    """
    Call NVIDIA NIM API with two sequential calls for deep analysis.
    
    Args:
        context: The repository context string
        api_key: NVIDIA API key
        model: Model identifier to use
        
    Returns:
        Merged JSON response from both calls
        
    Raises:
        RuntimeError: If first call fails (second call is optional)
    """
    # Call 1: Deep Analysis
    print("  Calling NIM for deep analysis...")
    deep_analysis = make_nim_call(
        context=context,
        api_key=api_key,
        system_prompt=SYSTEM_PROMPT_DEEP_ANALYSIS,
        model=model,
        temperature=0.2,
        max_tokens=3000
    )
    
    # Call 2: Code Insights (optional - don't fail if this errors)
    print("  Calling NIM for code insights...")
    try:
        code_insights = make_nim_call(
            context=context,
            api_key=api_key,
            system_prompt=SYSTEM_PROMPT_CODE_INSIGHTS,
            model=model,
            temperature=0.3,
            max_tokens=2000
        )
    except Exception as e:
        print(f"  Warning: Code insights call failed: {e}")
        code_insights = None
    
    # Merge results
    result = deep_analysis.copy()
    result["code_insights"] = code_insights
    
    # Add backward compatibility for old frontend
    result["one_liner"] = result.get("tagline", "")
    result["summary"] = result.get("what_it_does", "")
    result["entry_points"] = result.get("entry_points", [])
    
    # Flatten tech_stack for frontend
    tech_stack = result.get("tech_stack", {})
    if isinstance(tech_stack, dict):
        all_tech = []
        all_tech.extend(tech_stack.get("languages", []))
        all_tech.extend(tech_stack.get("frameworks", []))
        all_tech.extend(tech_stack.get("databases", []))
        all_tech.extend(tech_stack.get("infrastructure", []))
        all_tech.extend(tech_stack.get("testing", []))
        result["tech_stack"] = all_tech
    else:
        result["tech_stack"] = tech_stack or []
    
    # Map key_components to key_modules for frontend
    key_components = result.get("key_components", [])
    if key_components:
        modules = []
        for c in key_components:
            if isinstance(c, dict):
                modules.append({
                    "name": c.get("name", ""),
                    "purpose": c.get("purpose", "")
                })
        result["key_modules"] = modules
    else:
        result["key_modules"] = []
    
    # Map notable_patterns
    notable = result.get("notable_patterns", [])
    if notable and isinstance(notable[0], dict):
        result["notable_patterns"] = [p.get("pattern", "") for p in notable if p.get("pattern")]
    else:
        result["notable_patterns"] = notable or []
    
    return result
