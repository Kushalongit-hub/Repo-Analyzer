"""Output writer module."""
import json
import sys
from pathlib import Path


def safe_print(text: str, file=None):
    """Print text safely handling encoding errors on Windows."""
    file = file or sys.stdout
    try:
        print(text, file=file)
    except UnicodeEncodeError:
        # Encode to ASCII, replacing unsupported chars
        safe_text = text.encode('ascii', 'replace').decode('ascii')
        print(safe_text, file=file)


def get_maturity_emoji(maturity: str) -> str:
    """Get appropriate emoji for maturity level."""
    maturity_map = {
        "experimental": "🧪",
        "alpha": "⚗️",
        "beta": "🔬",
        "production-ready": "✅",
        "production ready": "✅",
        "stable": "✅",
    }
    return maturity_map.get(maturity.lower(), "📦")


def render_code_quality_bar(score: int) -> str:
    """Render a colored bar for code quality score."""
    if score is None:
        return "N/A"
    
    # Determine color
    if score >= 8:
        color = "green"
    elif score >= 6:
        color = "yellow"
    elif score >= 4:
        color = "orange"
    else:
        color = "red"
    
    # Build bar (10 segments)
    filled = int(score / 10 * 10)
    bar = "█" * filled + "░" * (10 - filled)
    
    return f"[{color}]{bar}[/] {score}/10"


def save_summary(data: dict) -> None:
    """
    Save summary to JSON file and print to terminal.
    
    Args:
        data: Summary dictionary from NIM API (includes code_insights)
    """
    # Ensure output directory exists
    output_dir = Path(__file__).parent.parent / 'output'
    output_dir.mkdir(exist_ok=True)
    
    output_file = output_dir / 'summary.json'
    
    # Write to JSON file
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    
    # Print to terminal using rich if available
    try:
        from rich.console import Console
        from rich.panel import Panel
        from rich.table import Table
        from rich import box
        from rich.text import Text
        from rich.columns import Columns
        
        console = Console(force_terminal=True, safe_box=True)
        
        # Header with project name and maturity
        maturity = data.get('maturity_level', 'Unknown')
        maturity_emoji = get_maturity_emoji(maturity)
        
        console.print()
        console.print(Panel(
            f"[bold cyan]{data.get('project_name', 'Unknown Project')}[/bold cyan]\n"
            f"[dim]{maturity_emoji} {maturity}[/dim]\n"
            f"[italic]{data.get('tagline', '')}[/italic]",
            title="Repository Analysis",
            border_style="green"
        ))
        
        # ... rest of Rich printing code (lines 94-287) ...
        
        # Footer
        console.print(f"\n[green][OK] Summary saved to: {output_file}[/green]\n")
        
    except Exception:
        # Fallback to plain text with ASCII-only characters on any error
        safe_print("\n" + "="*60)
        safe_print(f"PROJECT: {data.get('project_name', 'Unknown')}")
        safe_print(f"MATURITY: {data.get('maturity_level', 'Unknown')}")
        safe_print(f"TAGLINE: {data.get('tagline', '')}")
        safe_print("="*60)
        
        safe_print(f"\nWHAT IT DOES:\n{data.get('what_it_does', 'N/A')}")
        safe_print(f"\nWHY IT EXISTS:\n{data.get('why_it_exists', 'N/A')}")
        safe_print(f"\nARCHITECTURE: {data.get('architecture_type', 'Unknown')}")
        safe_print(f"{data.get('architecture_summary', '')}")
        
        tech_stack = data.get('tech_stack', {})
        if tech_stack:
            safe_print("\nTECH STACK:")
            for cat, items in tech_stack.items():
                if items:
                    safe_print(f"  {cat}: {', '.join(items)}")
        
        key_components = data.get('key_components', [])
        if key_components:
            safe_print("\nKEY COMPONENTS:")
            for comp in key_components:
                safe_print(f"  - {comp.get('name', 'Unknown')}: {comp.get('purpose', '')}")
        
        code_insights = data.get('code_insights')
        if code_insights:
            safe_print("\nCODE INSIGHTS:")
            code_quality = code_insights.get('code_quality', {})
            if code_quality.get('score'):
                safe_print(f"  Quality Score: {code_quality['score']}/10")
            if code_insights.get('complexity'):
                safe_print(f"  Complexity: {code_insights['complexity']}")
            if code_insights.get('test_coverage_estimate'):
                safe_print(f"  Test Coverage: {code_insights['test_coverage_estimate']}")
        
        strengths = data.get('strengths', [])
        if strengths:
            safe_print("\nSTRENGTHS:")
            for s in strengths:
                safe_print(f"  + {s}")
        
        improvements = data.get('potential_improvements', [])
        if improvements:
            safe_print("\nPOTENTIAL IMPROVEMENTS:")
            for imp in improvements:
                safe_print(f"  - {imp}")
        
        safe_print(f"\n[OK] Summary saved to: {output_file}")
