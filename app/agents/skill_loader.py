"""Load only bundled instructions for the current authorized MCP tools."""

from pathlib import Path

SKILLS = {
    "data-analysis": {"scientific_calculator", "analyze_data", "plot_chart"},
    "textbook-qa": {"search_textbooks", "search_textbook_figures", "generate_mindmap"},
    "pubmed-search": {"search_pubmed"},
    "report-export": {"export_report"},
}


def load_skills(tools):
    root = Path(__file__).parent / "skills"
    selected = {}
    for name, triggers in SKILLS.items():
        if triggers.isdisjoint(tools):
            continue
        source = (root / name / "SKILL.md").read_text(encoding="utf-8")
        _, separator, body = source.partition("\n---\n")
        if not separator or not body.strip():
            raise ValueError(f"Invalid BioRAG skill: {name}")
        selected[name] = body.strip()
    return selected
