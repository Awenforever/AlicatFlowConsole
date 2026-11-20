import faulthandler
import os
import sys
import traceback

REPO = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
LOG = os.path.join(REPO, "runtime", "app-diag.log")
sys.path.insert(0, REPO)
os.chdir(REPO)
stream = open(LOG, "w", buffering=1, encoding="utf-8")
sys.stdout = stream
sys.stderr = stream
faulthandler.enable(stream)
faulthandler.dump_traceback_later(8, repeat=True, file=stream)
stream.write("diag start\n")
try:
    from alicat_console.app import main
    stream.write("import ok\n")
    code = main(["--demo", "--config", r"runtime\cfg-wide.json"])
    stream.write("exit %s\n" % code)
except BaseException:
    stream.write(traceback.format_exc())
finally:
    stream.flush()
