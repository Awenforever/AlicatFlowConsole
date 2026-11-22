from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'modbus_bus.py'
t = p.read_text(encoding='utf-8')
old = '''    def scan(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        for device in self.cfg.devices:
            if not getattr(device, "enabled", True):
                continue
            try:
                info = self.read_info(device)
            except Exception:
                continue
            found.append({"device": device, "unit_id": device.unit_id,
                          "port_id": device.port_id, "info": info})
        return found'''
assert old in t, 'scan block'
new = '''    def scan(self) -> list[dict[str, Any]]:
        """Sweep slave addresses A-Z on every Modbus port; read-only."""
        found: list[dict[str, Any]] = []
        for port_cfg in self.cfg.ports:
            if getattr(port_cfg, "protocol", "ascii").lower() != "modbus":
                continue
            for index in range(1, 27):
                probe = DeviceConfig(id="probe", label="probe", gas="",
                                     port_id=port_cfg.id,
                                     unit_id=chr(ord("A") + index - 1))
                try:
                    if self._factory is not None and port_cfg.id not in self._transports:
                        self._transports[port_cfg.id] = self._factory(port_cfg)
                    regs = self._read(probe, REG_FW_MAJOR, 4)
                except Exception:
                    continue
                found.append({"port_id": port_cfg.id,
                              "port": port_cfg.port,
                              "unit_id": probe.unit_id,
                              "raw": f"modbus {regs[0]}v{regs[1]:02d}"})
        return found'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('scan implemented')
