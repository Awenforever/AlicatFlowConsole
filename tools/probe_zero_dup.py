import sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from alicat_console.engine import Engine
from alicat_console.models import AppConfig, DeviceConfig, PortConfig
from alicat_console.protocol import parse_frame

class FakeBus:
    port_errors = {}
    def connect(self): pass
    def disconnect(self): pass
    def read_data_table(self, device, timeout_ms=0): return []
    def read_manufacturer(self, device, timeout_ms=0): return []
    def read_info(self, device, timeout_ms=0): return {'supported': {}, 'errors': {}}
    def poll_device(self, device):
        return parse_frame('A +014.81 +018.20 +00.000 +00.000 00.000     He', 'A')

logs = []
cfg = AppConfig(profile_name='t',
                ports=[PortConfig(id='p', port='COMX')],
                devices=[DeviceConfig(id='d1', label='He', gas='He', port_id='p',
                                      unit_id='A', unit='SLPM', full_scale=2.0)])
engine = Engine(cfg, FakeBus(), log_cb=lambda level, msg: logs.append((level, msg)))
engine.connect()
for _ in range(10):
    engine.poll_all()
zeros = [m for l, m in logs if '表压零点' in m]
print('zero log lines:', len(zeros))
for line in zeros: print(' ', line)