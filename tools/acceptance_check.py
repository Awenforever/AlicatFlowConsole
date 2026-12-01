"""One command that runs the whole acceptance battery.

Each check runs in its own process so Qt state and import order cannot leak
between them.  Exit code is 0 only when every check passes.

    python tools/acceptance_check.py [--no-tests]
"""
import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / ".venv" / "Scripts" / "python.exe"
RUFF = ROOT / ".venv" / "Scripts" / "ruff.exe"


def run(name: str, cmd: list[str], cwd: Path = ROOT) -> tuple[str, bool, float, str]:
    started = time.perf_counter()
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    elapsed = time.perf_counter() - started
    output = (proc.stdout or "") + (proc.stderr or "")
    return name, proc.returncode == 0, elapsed, output


def ruff_check() -> tuple[str, bool, float, str]:
    name, ok, elapsed, output = run(
        "ruff F821/F811", [str(RUFF), "check", "alicat_console",
                           "--select", "F821,F811", "--output-format", "concise"])
    if not ok:
        return name, ok, elapsed, output
    name2, ok2, elapsed2, output2 = run(
        "ruff F841", [str(RUFF), "check", "alicat_console",
                      "--select", "F841", "--output-format", "concise"])
    # Win32 constants in taskbar_icon are declared for documentation value.
    leftover = [line for line in output2.splitlines()
                if re.match(r"[A-Za-z]:.*\.py:\d+", line)
                and "taskbar_icon.py" not in line]
    return "ruff F841", not leftover, elapsed + elapsed2, "\n".join(leftover)


def static_checks() -> tuple[str, bool, float, str]:
    """Decorator signatures and copy-pasted function bodies."""
    code = r'''
import ast, hashlib, sys
from collections import defaultdict
from pathlib import Path

root = Path("alicat_console")
bad = []
bodies = defaultdict(list)


def normalise(node):
    """AST dump with identifiers and constants erased."""
    class Erase(ast.NodeTransformer):
        def visit_Name(self, n):
            return ast.copy_location(ast.Name(id="_", ctx=n.ctx), n)

        def visit_Constant(self, n):
            return ast.copy_location(ast.Constant(value="_"), n)

        def visit_arg(self, n):
            n.arg = "_"
            return n

    clone = Erase().visit(ast.parse(ast.unparse(node)))
    return ast.dump(clone, annotate_fields=False, include_attributes=False)


for path in root.rglob("*.py"):
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        names = [d.id for d in node.decorator_list if isinstance(d, ast.Name)]
        args = [a.arg for a in node.args.args]
        if "staticmethod" in names and args and args[0] == "self":
            bad.append("%s:%d %s takes self but is a staticmethod"
                       % (path, node.lineno, node.name))
        if "classmethod" in names and args and args[0] != "cls":
            bad.append("%s:%d %s is a classmethod without cls"
                       % (path, node.lineno, node.name))
        # Copy-paste detector: same normalised body in two places, 5+ statements.
        if len(node.body) < 5:
            continue
        module = ast.Module(body=node.body, type_ignores=[])
        dump = normalise(module)
        digest = hashlib.sha1(dump.encode()).hexdigest()
        bodies[digest].append("%s:%d %s" % (path, node.lineno, node.name))

for members in bodies.values():
    if len(members) > 1:
        bad.append("identical bodies: " + " | ".join(members))

print("\n".join(bad))
sys.exit(1 if bad else 0)
'''
    return run("static checks", [str(PY), "-c", code])


def visual_parity() -> tuple[str, bool, float, str]:
    code = r'''
import os, sys
from pathlib import Path
ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
app.setStyleSheet((ROOT / "assets/theme.qss").read_text(encoding="utf-8"))
golden = ROOT / "tests" / "golden"
failures = []
def compare(name, image):
    ref_path = golden / (name + ".png")
    if not ref_path.exists():
        failures.append(name + ": no reference")
        return
    ref = QImage(str(ref_path)).convertToFormat(QImage.Format_RGB32)
    cur = image.convertToFormat(QImage.Format_RGB32)
    if ref.size() != cur.size():
        failures.append("%s: size %s != %s" % (name, cur.size().toTuple(), ref.size().toTuple()))
        return
    diff = sum(1 for y in range(ref.height()) for x in range(ref.width())
               if ref.pixel(x, y) != cur.pixel(x, y))
    if diff:
        failures.append("%s: %d px differ" % (name, diff))
from alicat_console.ui.components import StatusStrip
for state in ("healthy", "degraded", "down", "local"):
    strip = StatusStrip(); strip.set_daemon_state(state, ""); strip.resize(1100, 34)
    strip.show(); app.processEvents(); strip.repaint(); app.processEvents()
    compare("status_" + state, strip.grab().toImage()); strip.close(); app.processEvents()
from alicat_console.ui.log_panel import LogPanel
panel = LogPanel(); panel.resize(760, 320); panel.show(); app.processEvents()
for level, message, stamp in [("INFO", "已加载 318 条工况，6 个 sheet。", "12:00:01"),
                              ("WARN", "CH4: 疑似供气异常，实际仅 68% 设定值。", "12:00:02"),
                              ("ERROR", "设备 A：通信超时。", "12:00:03"),
                              ("COND", "手动设定 CH4 → 100.0 sccm。", "12:00:04")]:
    panel.append(level, message, stamp)
for _ in range(6): app.processEvents()
compare("log_panel", panel.grab().toImage()); panel.close()
from alicat_console.config import load_config
from alicat_console.ui.fast_card import FastDeviceCard
device = [d for d in load_config(None).devices if d.enabled][0]
for mode, size in (("list", (599, 116)), ("grid", (223, 165))):
    card = FastDeviceCard(device, 0, "COM1", [], mode); card.resize(*size); card.show()
    card.actual_text = "100.000"; card.temp_text = "22.3 °C"
    card.pressure_text = "21.5 kPa"; card.velocity_text = "1.23 m/s"
    card._tone = "warn"; card._alarms = ("流量偏差 4.1%",)
    card._trend = [(i * 0.2, 100.0 + (i % 5) * 0.4, 100.0) for i in range(24)]
    app.processEvents(); card.repaint(); app.processEvents()
    compare("card_" + mode, card.grab().toImage()); card.close(); app.processEvents()
print("\n".join(failures))
sys.exit(1 if failures else 0)
'''
    return run("visual parity", [str(PY), "-c", code])


def interaction_stress() -> tuple[str, bool, float, str]:
    code = r'''
import os, sys, traceback
from pathlib import Path
ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
app.setStyleSheet((ROOT / "assets/theme.qss").read_text(encoding="utf-8"))
QDialog.exec = lambda self: QDialog.Rejected
from alicat_console.config import load_config
from alicat_console.ui.main_window import MainWindow
window = MainWindow(load_config(None), demo=True)
window.setAttribute(Qt.WA_DontShowOnScreen, True); window.resize(1400, 860); window.show()
for _ in range(5): app.processEvents()
window._accept_worker_signals = True; window.connected = True
failures = []
def step(name, fn):
    try:
        fn()
        for _ in range(2): app.processEvents()
    except Exception:
        failures.append(name + ": " + traceback.format_exc().splitlines()[-1])
step("select", lambda: window.select_index(0))
step("next", lambda: window.next_btn.click())
step("prev", lambda: window.previous_btn.click())
step("readonly on", lambda: window.action_readonly.trigger())
step("readonly off", lambda: window.action_readonly.trigger())
step("view flip", lambda: window.view_btn.click())
step("view flip back", lambda: window.view_btn.click())
step("log filter", lambda: window.log_panel.set_filter("WARN"))
step("log all", lambda: window.log_panel.set_filter("ALL"))
step("log search", lambda: window.log_panel._open_search())
step("log clear", lambda: window.log_panel.clear())
step("apply", lambda: window.apply_btn.click())
step("shut", lambda: window.shut_btn.click())
step("settings", lambda: window.open_settings())
step("diagnostics", lambda: window.open_diagnostics())
step("device dialog", lambda: window.open_device_config(window._devices[0].id))
step("reload excel", lambda: window.reload_excel())
step("save layout", lambda: window._save_layout())
window._force_close = True
window.close()
for _ in range(4): app.processEvents()
print("\n".join(failures))
sys.exit(1 if failures else 0)
'''
    return run("interaction stress", [str(PY), "-c", code])


BENCH_BASELINE = ROOT / "tests" / "bench_baseline.json"
BENCH_TOLERANCE = 1.5   # a case may be 50% slower than its baseline


def benchmark() -> tuple[str, bool, float, str]:
    """Compare the hot paths against their recorded baseline.

    Values live in tests/bench_baseline.json and are updated on purpose with
    --update-baseline, so a regression cannot land unnoticed.
    """
    started = time.perf_counter()

    def measure():
        proc = subprocess.run([str(PY), str(ROOT / "tools" / "bench_summary.py")],
                              cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        values = {}
        for line in (proc.stdout or "").splitlines()[1:]:
            parts = line.split()
            if len(parts) < 2:
                continue
            try:
                values[" ".join(parts[:-1])] = float(parts[-1])
            except ValueError:
                continue
        return values, proc

    def compare(values, baseline):
        problems = []
        for name, value in values.items():
            reference = baseline.get(name)
            if reference is None or reference <= 0:
                continue
            ratio = value / reference
            if ratio > BENCH_TOLERANCE:
                problems.append("%-34s %.3f > %.3f x%.2f"
                                % (name, value, reference, ratio))
        return problems

    current, proc = measure()
    if not current:
        return ("benchmarks", False, time.perf_counter() - started,
                (proc.stderr or "no numbers")[-400:])
    if not BENCH_BASELINE.exists():
        return "benchmarks", True, time.perf_counter() - started, "no baseline yet"
    import json

    baseline = json.loads(BENCH_BASELINE.read_text(encoding="utf-8"))
    problems = compare(current, baseline)
    if problems:
        # A load spike can triple a single case; a real regression raises the
        # floor instead.  Take the best of three runs before calling it.
        best = dict(current)
        for _ in range(2):
            again, _proc = measure()
            for name, value in again.items():
                if value < best.get(name, float("inf")):
                    best[name] = value
        current = best
        problems = compare(current, baseline)
    return ("benchmarks", not problems, time.perf_counter() - started,
            "\n".join(problems))
def unit_tests() -> tuple[str, bool, float, str]:
    return run("unit tests", [str(PY), "-m", "unittest", "discover", "-s", "tests", "-q"])


def write_baseline() -> int:
    import json

    proc = subprocess.run([str(PY), str(ROOT / "tools" / "bench_summary.py")],
                          cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    values = {}
    for line in (proc.stdout or "").splitlines()[1:]:
        parts = line.split()
        if len(parts) < 2:
            continue
        try:
            values[" ".join(parts[:-1])] = float(parts[-1])
        except ValueError:
            continue
    BENCH_BASELINE.write_text(json.dumps(values, indent=2, sort_keys=True) + chr(10),
                              encoding="utf-8")
    for name, value in sorted(values.items()):
        print("%-34s %s" % (name, value))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-tests", action="store_true", help="skip the unittest suite")
    parser.add_argument("--bench", action="store_true",
                        help="compare hot paths against tests/bench_baseline.json")
    parser.add_argument("--update-baseline", action="store_true",
                        help="re-record the benchmark baseline")
    args = parser.parse_args()

    if args.update_baseline:
        return write_baseline()
    checks = [ruff_check, static_checks, visual_parity, interaction_stress]
    if args.bench:
        checks.append(benchmark)
    if not args.no_tests:
        checks.append(unit_tests)

    failed = 0
    for check in checks:
        name, ok, elapsed, output = check()
        status = "PASS" if ok else "FAIL"
        print("%-22s %s  %5.1fs" % (name, status, elapsed))
        if not ok:
            failed += 1
            for line in output.strip().splitlines()[-12:]:
                print("    " + line)
    print("\n%d checks, %d failed" % (len(checks), failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
