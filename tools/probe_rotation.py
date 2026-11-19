# rotation and meta smoke test
import tempfile
from pathlib import Path
import sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
import os
os.environ['ALICAT_FLOW_CONSOLE_HOME'] = tempfile.mkdtemp()
from alicat_console.session import SessionLogger
from alicat_console.models import DeviceSnapshot

session = SessionLogger('t1')
print('files at open:', sorted(p.name for p in session.dir.iterdir()))
session.write_session_meta({'version': 'test', 'ports': []})
print('meta exists:', (session.dir / 'session.json').exists())

snap = DeviceSnapshot(device_id='d1', unit_id='A', online=True, mass_flow=1.0)
session.MAX_MEASUREMENT_BYTES = 2000
session.MAX_RAW_BYTES = 2000
for i in range(300):
    session.measurement('', snap)
    session.raw('p', 'TX', 'A')
session.close()
files = sorted(p.name for p in session.dir.iterdir())
print('files after rotation:', files)
print('rotated measurement exists:', any(f.startswith('measurements.1') for f in files))
print('rotated raw exists:', any(f.startswith('raw_serial.1') for f in files))