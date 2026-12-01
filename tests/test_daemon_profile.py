"""The daemon must be started with the profile the window loaded."""
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))


class DaemonProfile(unittest.TestCase):
    def test_command_carries_the_config_file(self):
        from alicat_console.daemon_boot import _daemon_command

        command = _daemon_command(8767, ROOT / "config.rig.json")
        self.assertIn("--config", command)
        self.assertEqual(command[command.index("--config") + 1],
                         str(ROOT / "config.rig.json"))
        # The daemon binds RPC on main_port + 1; the window names the RPC port.
        self.assertEqual(command[command.index("--daemon-port") + 1], "8766")

    def test_command_without_a_config_leaves_it_to_the_daemon(self):
        from alicat_console.daemon_boot import _daemon_command

        self.assertNotIn("--config", _daemon_command(8767, None))

    def test_load_config_records_which_file_is_live(self):
        from alicat_console import config as config_module

        config_module.load_config(ROOT / "config.rig.json")
        self.assertEqual(config_module.active_config_path(),
                         (ROOT / "config.rig.json").resolve())


if __name__ == "__main__":
    unittest.main()