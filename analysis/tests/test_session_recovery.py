"""Synthetic records exercise the production firmware reader; no device data here."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_analysis import fixture, fixture_v2

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / '.tools/host-tests'


class SessionRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['cmake', '-S', str(ROOT / 'firmware/test'), '-B', str(BUILD)], check=True)
        subprocess.run(['cmake', '--build', str(BUILD), '--target', 'session_recovery_fixture'], check=True)

    def recover(self, records, committed, reason=None, partial=False, truncate=0, allocation_failure=False):
        raw = ''.join(json.dumps(row, separators=(',', ':')) + '\n' for row in records).encode()
        if truncate:
            raw = raw[:-truncate]
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'input.ndjson'
            export = Path(directory) / 'export.ndjson'
            source.write_bytes(raw)
            command = [str(BUILD / 'session_recovery_fixture'), str(source), str(export),
                       'partial' if partial else 'final']
            if allocation_failure:
                command.append('allocation-failure')
            result = subprocess.run(command, check=True, capture_output=True, text=True)
            state = json.loads(result.stdout)
            self.assertEqual(state['committed'], committed)
            self.assertFalse(state['active'])
            self.assertTrue(state['available'])
            if reason:
                self.assertEqual(state['reason'], reason)
            marker = b'{"type":"finalization","state":"committed","algorithm":"close-then-rename-v1"}\n'
            self.assertEqual(export.read_bytes(), raw + (marker if committed and records[0]['schema'] == 2 else b''))
            if committed:
                self.assertEqual(state['count'], records[-1]['count'])
                self.assertEqual(state['ones'], records[-1]['ones'])
                self.assertEqual(state['planned'], records[0]['planned_samples'])
                self.assertEqual(state['id'], records[0]['id'])
                # Independent analyzer accepts the real export, not a reconstructed record.
                subprocess.run(['python3', str(ROOT / 'analysis/src/analyze.py'), str(export)],
                               check=True, capture_output=True)
            self.assertEqual(source.read_bytes(), raw)
            return state

    def test_completed_legacy_without_schema2_fields(self):
        state = self.recover(fixture(), True, 'completed')
        self.assertEqual(state['attempts'], 0)  # Not fabricated for legacy records.

    def test_legacy_metadata_and_stopped_reason(self):
        records = fixture('user_stopped')
        records[0]['protocol'] = 'synthetic legacy metadata: UTF-8 café'
        records[0]['settings'].update(rgb_order=True, channel_order_confirmed=True, gain_red=1.1)
        self.recover(records, True, 'user_stopped')
        records[-1]['reason'] = 'completed'
        self.recover(records, True, 'completed')

    def test_legacy_interrupted_truncated_and_partial(self):
        self.recover(fixture()[:-1], False, 'retained_incomplete')
        self.recover(fixture(), False, 'retained_incomplete', truncate=1)
        self.recover(fixture(), False, 'retained_incomplete', truncate=15)
        self.recover(fixture(), False, 'retained_incomplete', partial=True)

    def test_legacy_invalid_footers_and_corrupt_samples(self):
        for key, value in [('count', 31), ('count', -1), ('count', 32.5), ('ones', 511),
                           ('reason', ''), ('reason', 'invented'), ('reason', 'health_failure')]:
            with self.subTest(key=key, value=value):
                records = fixture(); records[-1][key] = value
                self.recover(records, False)
        for change in ['missing_sample', 'duplicate_index', 'bad_word', 'bad_json_type', 'trailing', 'extra_footer_key']:
            with self.subTest(change=change):
                records = fixture()
                if change == 'missing_sample': del records[2]
                elif change == 'duplicate_index': records[2]['i'] = 0
                elif change == 'bad_word': records[1]['word'] = -1
                elif change == 'bad_json_type': records[1] = None
                elif change == 'trailing': records.append(records[-1])
                else: records[-1]['end_us'] = 1
                self.recover(records, False)

    def test_schema2_completion_and_interruption(self):
        records = fixture_v2()[:-1]  # Finalization is appended at export, not stored.
        self.recover(records, True, 'completed')
        self.recover(records[:-1], False)
        self.recover(records, False, partial=True)
        self.recover(records, False, truncate=4)
        records[-1]['reason'] = 'user_stopped'
        self.recover(records, True, 'user_stopped')

    def test_schema2_validation_not_weakened(self):
        for key, value in [('end_us', None), ('end_us', -1), ('end_us', 0),
                           ('attempts', 31), ('attempts', 32.5), ('io_failed', True), ('ones', 1)]:
            with self.subTest(key=key, value=value):
                records = fixture_v2()[:-1]; records[-1][key] = value
                self.recover(records, False)
        records = fixture_v2()[:-1]
        del records[3]
        self.recover(records, False)
        records = fixture_v2()[:-1]
        records[3]['word'] = 'corrupt'
        self.recover(records, False)

    def test_workspace_failure_preserves_final_and_partial_raw_export(self):
        for partial in (False, True):
            with self.subTest(partial=partial):
                state = self.recover(fixture(), False, 'recovery_unavailable',
                                     partial=partial, allocation_failure=True)
                self.assertTrue(state['io_failed'])
                self.assertFalse(state['header_valid'])

    def test_persisted_json_depth_is_bounded_before_parsing(self):
        records = fixture()
        nested = 0
        for _ in range(20):
            nested = [nested]
        records[0]['settings']['brightness'] = nested
        self.recover(records, False, 'retained_invalid_header')


if __name__ == '__main__':
    unittest.main()
