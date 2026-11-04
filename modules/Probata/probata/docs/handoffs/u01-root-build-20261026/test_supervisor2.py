"""Exercise local supervisor guards without executing a compiler or touching a remote host.
Inputs: controlled du results and one disposable owned Python child. Outputs: test assertions.
Effects: local scratch receipts and termination of that child only; Linux identity APIs mocked.
"""
import json
import pathlib
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import supervisor2 as s


class Guards(unittest.TestCase):
    """Check strict diagnostic policy, durable samples, thresholds and owned-child cleanup."""
    target = pathlib.PurePosixPath('/root/wb-u01-curated-20261026')

    def du(self, code, output, error=''):
        return subprocess.CompletedProcess([], code, output, error)

    def test_enoent_numeric(self):
        error = "du: cannot access '/root/wb-u01-curated-20261026/tmp/gone': No such file or directory\n"
        self.assertEqual(s.parse_du(self.du(1, str(123) + '\t' + str(self.target) + '\n', error), self.target), (123, [error.strip()]))

    def test_other_errors_rejected(self):
        for error in ["du: cannot access '/root/wb-u01-curated-20261026/tmp/gone': Permission denied\n",
                      "du: cannot access '/unowned/gone': No such file or directory\n",
                      "du: cannot access '/root/wb-u01-curated-20261026/../other': No such file or directory\n"]:
            with self.subTest(error=error), self.assertRaises(RuntimeError):
                s.parse_du(self.du(1, '123\t' + str(self.target) + '\n', error), self.target)

    def test_malformed_numeric_rejected(self):
        for output in ['', 'bad\t' + str(self.target), '123\t/unowned\n', '123\t' + str(self.target) + '\nextra']:
            with self.subTest(output=output), self.assertRaises(RuntimeError):
                s.parse_du(self.du(1, output), self.target)

    def test_thresholds(self):
        base = dict(root_free=21*s.GIB, data_free=2*s.GIB, MemAvailable=5*s.GIB, task_allocated=s.GIB)
        self.assertEqual(s.violations(base), [])
        for key, value, expected in [('root_free', 19*s.GIB, 'root_free'), ('data_free', 0, 'data_free'),
                                     ('MemAvailable', 3*s.GIB, 'memory'), ('task_allocated', 12*s.GIB, 'task_budget')]:
            with self.subTest(key=key):
                self.assertEqual(s.violations(dict(base, **{key: value})), [expected])

    def test_durable_partial_samples(self):
        temp = tempfile.mkdtemp(prefix='u01-guard-', dir=pathlib.Path(__file__).parent)
        path = pathlib.Path(temp) / 'samples.jsonl'
        s.append_sample(path, {'step': 1})
        try:
            raise RuntimeError('controlled monitor error')
        except RuntimeError:
            pass
        self.assertEqual([json.loads(x) for x in path.read_text().splitlines()], [{'step': 1}])

    def test_monitor_failure_reaps_only_owned_child(self):
        # Actual local child; Linux-only identity/wait/group APIs are adapter mocks on Windows.
        proc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
        calls = []
        owned = (proc.pid, proc.pid, 123)
        def kill(group, sig):
            self.assertEqual(group, proc.pid)
            calls.append((group, sig))
            if proc.poll() is None:
                proc.terminate()
        try:
            with patch.object(s, 'identity', return_value=owned), patch.object(s, 'SIGNALS', ()), \
                 patch.object(s.os, 'getpgrp', return_value=-1, create=True), \
                 patch.object(s.os, 'killpg', side_effect=kill, create=True), \
                 patch.object(s.signal, 'SIGKILL', 9, create=True), \
                 patch.object(s, 'exited', side_effect=lambda p: p.poll() is not None):
                try:
                    raise RuntimeError('controlled monitor failure')
                except RuntimeError:
                    pass
                finally:
                    code = s.stop_reap(proc, owned)
            self.assertIsNotNone(code)
            self.assertIsNotNone(proc.poll())
            self.assertEqual(len(calls), 2)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)

    def test_group_mismatch_never_signaled(self):
        class Fake:
            pid = 12345
        with patch.object(s, 'identity', return_value=(1, 1, 3)), patch.object(s, 'SIGNALS', ()), \
             patch.object(s, 'exited', return_value=False), \
             patch.object(s.os, 'killpg', create=True) as kill:
            with self.assertRaises(RuntimeError):
                s.stop_reap(Fake(), (12345, 12345, 3))
            kill.assert_not_called()


if __name__ == '__main__':
    unittest.main(verbosity=2)
