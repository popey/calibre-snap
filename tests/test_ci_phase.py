import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('ci_phase',Path(__file__).resolve().parents[1]/'scripts/ci-phase.py')
ci=importlib.util.module_from_spec(spec);spec.loader.exec_module(ci)


class PhaseTests(unittest.TestCase):
    def test_phase_exit_code_and_timings_survive_success_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(ci,'diagnostics'):
            root=Path(tmp)
            for code in [0,7]:
                self.assertEqual(ci.run('fixture',[sys.executable,'-c',f'raise SystemExit({code})'],root),code)
            rows=[json.loads(line) for line in (root/'phases.jsonl').read_text().splitlines()]
            self.assertEqual([r['exit_code'] for r in rows],[0,7])
            self.assertTrue(all(r['elapsed_seconds']>=0 and r['completed']>=r['started'] for r in rows))

    def test_slow_phase_collects_diagnostics_without_restarting_command(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(ci,'diagnostics') as diag:
            root=Path(tmp)
            command=[sys.executable,'-c','import time; time.sleep(.1)']
            with patch.object(ci.subprocess,'Popen',wraps=ci.subprocess.Popen) as start:
                self.assertEqual(ci.run('fixture',command,root,interval=.02),0)
            self.assertEqual(start.call_count,1)
            self.assertGreater(diag.call_count,1)
