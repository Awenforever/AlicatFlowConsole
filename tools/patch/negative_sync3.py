
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''        negative = state.actual is not None and state.actual < 0
        if getattr(self, "_was_negative", False) and not negative:
            # The sign just cleared; the spike latch would otherwise hold the
            # number red for another 1.4 s and the two would visibly disagree.
            self._spike_until = 0.0
            if getattr(self, "_spike_shown", False):
                self._clear_spike()
        self._was_negative = negative''',
    '''        # Remember the previous sign locally: the recovery checks below run
        # before and after the spike test, and both need the old value.
        was_negative = getattr(self, "_was_negative", False)
        negative = state.actual is not None and state.actual < 0
        self._was_negative = negative
        if was_negative and not negative:
            # The sign just cleared; the spike latch would otherwise hold the
            # number red for another 1.4 s and the two would visibly disagree.
            self._spike_until = 0.0
            if getattr(self, "_spike_shown", False):
                self._clear_spike()''')

sub('''        if getattr(self, "_was_negative", False) and not negative:
            # Coming back from a negative excursion is a recovery, not a
            # transient: the jump from -x to 0 must not re-latch the red that
            # the sign has just given up.
            self._spike_until = 0.0
            spike = False''',
    '''        if was_negative and not negative:
            # Coming back from a negative excursion is a recovery, not a
            # transient: the jump from -x to 0 must not re-latch the red that
            # the sign has just given up.
            self._spike_until = 0.0
            spike = False''')
p.write_text(t, encoding='utf-8')
print('recovery flag captured before the spike test')
