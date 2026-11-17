
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "app.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "probe_hw_block.py").read_text(encoding="utf-8")

anchor = "def main(argv: list[str] | None = None) -> int:"
assert anchor in text, "main anchor"
text = text.replace(anchor, block.lstrip("\n") + "\n" + anchor, 1)

old = '    parser.add_argument("--self-test", action="store_true", help="run headless simulator test")'
new = ('    parser.add_argument("--self-test", action="store_true", help="run headless simulator test")\n'
       '    parser.add_argument("--probe-hardware", action="store_true",\n'
       '                        help="read-only probe of the real serial bus, then exit")\n'
       '    parser.add_argument("--samples", type=int, default=10,\n'
       '                        help="probe-hardware: how many poll rounds")\n'
       '    parser.add_argument("--interval-ms", type=int, default=250,\n'
       '                        help="probe-hardware: delay between poll rounds")')
assert old in text
text = text.replace(old, new, 1)

old2 = """    if args.self_test:
        return self_test(args.config, args.excel, args.output)"""
new2 = """    if args.self_test:
        return self_test(args.config, args.excel, args.output)
    if args.probe_hardware:
        return probe_hardware(args.config, args.output, args.samples,
                              args.interval_ms)"""
assert old2 in text
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("probe-hardware mode added")
