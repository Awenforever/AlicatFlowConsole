
"""Method decorators must match their signatures (staticmethod never takes self)."""
import ast
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def iter_functions(tree):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node


class DecoratorSignatures(unittest.TestCase):
    def test_staticmethods_do_not_take_self(self):
        offenders = []
        for path in (ROOT / "alicat_console").rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            for node in iter_functions(tree):
                names = []
                for deco in node.decorator_list:
                    if isinstance(deco, ast.Name):
                        names.append(deco.id)
                if "staticmethod" not in names:
                    continue
                args = [a.arg for a in node.args.args]
                if args and args[0] == "self":
                    offenders.append("%s:%d %s" % (
                        path.relative_to(ROOT).as_posix(), node.lineno, node.name))
        self.assertEqual(offenders, [], "staticmethod taking self: " + str(offenders))

    def test_reload_excel_is_an_instance_method(self):
        # Building a window here would leave global state behind and perturb
        # later tests, so inspect the class instead.
        import inspect

        from alicat_console.ui.main_window import MainWindow

        attr = inspect.getattr_static(MainWindow, "reload_excel")
        self.assertNotIsInstance(attr, staticmethod,
                                 "reload_excel uses self, so it cannot be static")
        self.assertTrue(callable(attr))


if __name__ == "__main__":
    unittest.main()
