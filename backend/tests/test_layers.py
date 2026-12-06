import ast
from pathlib import Path


def test_dependencies_point_downward():
    forbidden = {
        "domain": {"api", "services", "agents", "db", "llm", "retrieval", "tools"},
        "llm": {"agents", "api", "services", "tools", "guardrails"},
        "agents": {"db", "api", "services", "retrieval"},
        "tools": {"agents", "api", "services"},
        "retrieval": {"agents", "api", "services"},
        "guardrails": {"agents", "api", "services", "db", "llm"},
        "services": {"api"},
        "db": {"services", "agents", "api"},
    }
    root = Path(__file__).resolve().parents[1] / "app"
    for layer, blocked in forbidden.items():
        for file in (root / layer).rglob("*.py"):
            for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
                modules = (
                    [n.name for n in node.names]
                    if isinstance(node, ast.Import)
                    else [node.module or ""]
                    if isinstance(node, ast.ImportFrom)
                    else []
                )
                for module in modules:
                    assert not (module.startswith("app.") and module.split(".")[1] in blocked), (
                        file,
                        module,
                    )
