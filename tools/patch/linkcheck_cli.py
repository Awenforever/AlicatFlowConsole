
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "app.py"
text = p.read_text(encoding="utf-8")

old = """    if args.probe_hardware:
        return probe_hardware(args.config, args.output, args.samples,
                              args.interval_ms)"""
new = """    if args.probe_hardware:
        return probe_hardware(args.config, args.output, args.samples,
                              args.interval_ms)
    if args.link_check:
        return link_check_mode(args.config, args.output)"""
assert old in text, "dispatch anchor"
text = text.replace(old, new, 1)

old2 = """    parser.add_argument("--samples", type=int, default=10,"""
new2 = """    parser.add_argument("--link-check", action="store_true",
                        help="serial link self test: adapter, open, listen, poll")
    parser.add_argument("--samples", type=int, default=10,"""
assert old2 in text, "arg anchor"
text = text.replace(old2, new2, 1)

anchor = "def main(argv: list[str] | None = None) -> int:"
block = '''def link_check_mode(config_file: str | None = None,
                    output: str | None = None) -> int:
    """Answer "why is nothing answering" with bytes, not guesses."""
    import json

    from .config import config_path
    from .linkcheck import link_check

    _setup_logging()
    cfg = load_config(config_file)
    payload = link_check(cfg)
    payload["config"] = str(config_file or config_path())
    out = Path(output) if output else (app_data_dir() / "logs" / "link-check.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload.get("ok") else 1


'''
assert anchor in text
text = text.replace(anchor, block + anchor, 1)
p.write_text(text, encoding="utf-8")
print("--link-check wired")
