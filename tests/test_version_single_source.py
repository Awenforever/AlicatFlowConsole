"""The version number has one source and the UI reads it from there."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class VersionHasOneSource(unittest.TestCase):
    def setUp(self) -> None:
        from alicat_console import __version__

        self.version = __version__

    def test_the_version_looks_alive(self) -> None:
        self.assertRegex(self.version, r"^\d+\.\d+\.\d+$")
        self.assertNotEqual(self.version, "0.3.0",
                            "the version has not moved since the first release")

    def test_no_module_carries_its_own_copy(self) -> None:
        offenders = []
        for path in (ROOT / "alicat_console").rglob("*.py"):
            text = path.read_text(encoding="utf-8-sig")
            for match in re.finditer(r'["\']v?(\d+\.\d+\.\d+)["\']', text):
                if path.name == "__init__.py":
                    continue
                offenders.append("%s:%d %s" % (path.relative_to(ROOT),
                                                text[:match.start()].count("\n") + 1,
                                                match.group(0)))
        self.assertEqual(offenders, [], "hard-coded version strings: %r" % (offenders,))

    def test_the_build_script_reads_the_version(self) -> None:
        text = (ROOT / "build.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("__version__", text, "build.ps1 stopped reading the version")
        self.assertNotRegex(text, r"AlicatFlowConsole-v\d+\.\d+\.\d+",
                            "build.ps1 hard-codes the archive version again")


if __name__ == "__main__":
    unittest.main()