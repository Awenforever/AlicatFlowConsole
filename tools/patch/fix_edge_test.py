
from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_titlebar.py')
t = p.read_text(encoding='utf-8')
old = '''    def test_edges_and_corners(self):
        from alicat_console.ui.titlebar import edge_at

        self.assertEqual(edge_at(50, 1, 400, 300), 0x2)          # top
        self.assertEqual(edge_at(50, 299, 400, 300), 0x4)        # bottom
        self.assertEqual(edge_at(1, 150, 400, 300), 0x8)         # left
        self.assertEqual(edge_at(399, 150, 400, 300), 0x10)      # right
        self.assertEqual(edge_at(1, 1, 400, 300), 0x2 | 0x8)     # top-left
        self.assertIsNone(edge_at(200, 150, 400, 300))'''
assert old in t
new = '''    def test_edges_and_corners(self):
        from PySide6.QtCore import Qt

        from alicat_console.ui.titlebar import edge_at

        self.assertEqual(edge_at(50, 1, 400, 300), Qt.TopEdge)
        self.assertEqual(edge_at(50, 299, 400, 300), Qt.BottomEdge)
        self.assertEqual(edge_at(1, 150, 400, 300), Qt.LeftEdge)
        self.assertEqual(edge_at(399, 150, 400, 300), Qt.RightEdge)
        self.assertEqual(edge_at(1, 1, 400, 300),
                         Qt.TopEdge | Qt.LeftEdge)
        self.assertIsNone(edge_at(200, 150, 400, 300))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('edge test uses Qt members')
