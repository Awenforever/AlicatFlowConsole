"""Everything the app lazily imports must exist; the GUI never runs these paths."""
import ast
import importlib
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def lazy_imports():
    for path in sorted((ROOT / "alicat_console").rglob("*.py")):
        rel = path.relative_to(ROOT).with_suffix("")
        parts = list(rel.parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        module_name = ".".join(parts)
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            if any(node is child for child in tree.body):
                continue          # module level, already exercised by import
            if node.level:
                base = module_name.rsplit(".", node.level)[0]
                target = base + ("." + node.module if node.module else "")
            else:
                target = node.module or ""
            if target:
                yield path.relative_to(ROOT).as_posix(), node.lineno, target, node.names


class LazyImports(unittest.TestCase):
    def test_every_lazy_import_resolves(self):
        problems = []
        for rel, line, target, names in lazy_imports():
            try:
                module = importlib.import_module(target)
            except Exception as exc:
                problems.append("%s:%d cannot import %s (%s)"
                                % (rel, line, target, type(exc).__name__))
                continue
            for alias in names:
                if alias.name != "*" and not hasattr(module, alias.name):
                    problems.append("%s:%d %s has no %s"
                                    % (rel, line, target, alias.name))
        self.assertEqual(problems, [], "\n".join(problems))


if __name__ == "__main__":
    unittest.main()