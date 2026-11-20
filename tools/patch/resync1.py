
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\transport.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('''    def _read_line(self, timeout_s: float) -> str:''',
    '''    @staticmethod
    def resync_line(line: str, unit: str) -> tuple[str, bool]:
        """Drop stray bytes before a frame's own unit letter.

        Cheap USB-serial bridges occasionally prepend one byte to an otherwise
        perfect answer ("wF +014.82 ... C2H4").  Treating that as a wrong unit
        makes a healthy meter look offline every few minutes, so the frame is
        re-aligned on the unit we asked for instead.
        """
        if not line or not unit:
            return line, False
        if line[0] == unit:
            return line, False
        index = line.find(unit)
        while index != -1:
            tail = line[index:]
            if len(tail) > 1 and tail[1] in " +-":
                return tail, True
            index = line.find(unit, index + 1)
        return line, False

    def _read_line(self, timeout_s: float) -> str:''')

sub('''        for attempt in range(1, attempts + 1):
            with self._lock:''',
    '''        unit = command[:1].upper()
        for attempt in range(1, attempts + 1):
            with self._lock:''')

p.write_text(t, encoding='utf-8')
print('resync helper installed')
