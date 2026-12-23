"""A regra das camadas: cada parte de botlib só importa as de baixo."""
import ast
import tempfile
import unittest
from pathlib import Path

BOTLIB = Path(__file__).resolve().parents[1] / "botlib"
LOW = {"pastas"}
ALLOWED = {
    "mcp": {"fluxo", "equipe", "agentes", "trabalho", "saidas", "pastas"},
    "fluxo": {"equipe", "agentes", "trabalho", "saidas", "pastas"},
    "equipe": LOW, "agentes": LOW, "trabalho": LOW, "saidas": LOW,
    "pastas": set(),
}


def targets(node, package):
    """Módulos de botlib que um import alcança, como 'botlib.x.y'."""
    if isinstance(node, ast.Import):
        return [a.name for a in node.names]
    if node.level == 0:
        base = node.module or ""
    else:
        parts = package.split(".")
        base = ".".join(parts[: len(parts) - node.level + 1])
        if node.module:
            base += "." + node.module
    if node.module is None or base == "botlib":
        return [f"{base}.{a.name}" for a in node.names]
    return [base]


def violations(root):
    bad = []
    for f in sorted(root.rglob("*.py")):
        rel = f.relative_to(root.parent).with_suffix("").parts
        if len(rel) < 2 or rel[1] == "__init__":
            continue
        layer = rel[1]
        package = ".".join(rel[:-1]) if f.name != "__init__.py" else ".".join(rel[:-1])
        for node in ast.walk(ast.parse(f.read_text())):
            if not isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            for t in targets(node, package):
                parts = t.split(".")
                if parts[0] != "botlib" or len(parts) < 2 or parts[1] == layer:
                    continue
                if parts[1] not in ALLOWED.get(layer, set()):
                    bad.append(f"{f.relative_to(root)} importa {t}")
    return bad


class Layers(unittest.TestCase):
    def test_layers_only_call_down(self):
        self.assertEqual(violations(BOTLIB), [])

    def test_the_rule_catches_an_upward_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = Path(tmp) / "botlib"
            (lib / "saidas").mkdir(parents=True)
            (lib / "saidas" / "ilha.py").write_text("from botlib.fluxo import passo\nfrom .. import pastas\n")
            (lib / "equipe.py").write_text("from .fluxo import cadeia\nimport botlib.pastas\n")
            self.assertEqual(violations(lib), ["equipe.py importa botlib.fluxo",
                                               "saidas/ilha.py importa botlib.fluxo"])


if __name__ == "__main__":
    unittest.main()
