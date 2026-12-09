import copy
import importlib.util
from pathlib import Path
import unittest
import subprocess
import tempfile
import json
import test_display_replay as fixtures

spec=importlib.util.spec_from_file_location('characterize',Path(__file__).resolve().parents[1]/'src/characterize_trace.py')
characterize=importlib.util.module_from_spec(spec);spec.loader.exec_module(characterize)


class CharacterizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixtures.DisplayReplayTests.setUpClass()

    def records(self):return fixtures.DisplayReplayTests().collector_records_from_production_snapshots()

    def test_stats_exact_words_bits_runs_and_undefined_correlation(self):
        result=characterize.statistics([0xaaaaaaaa,0xaaaaaaaa],1)
        self.assertEqual(result['ones'],32);self.assertEqual(result['maximum_bit_run'],1)
        self.assertEqual(result['lsb_first_bit_lag1_correlation'],-1)
        self.assertIsNone(result['word_lag1_correlation'])
        self.assertEqual(len(result['nonoverlapping_blocks']),2)

    def test_production_collector_replay_and_no_input_mutation(self):
        records=self.records();original=copy.deepcopy(records)
        result,words=characterize.characterize(records,True,2)
        self.assertTrue(result['replay']['complete_sequence']);self.assertEqual(records,original)
        self.assertTrue(result['contiguous_output_eligible'])
        self.assertEqual(len(words),result['accounting']['observed_samples'])
        self.assertEqual(result['statistics']['bits'],32*len(words))

    def test_missing_event_fails_closed_with_accounting(self):
        records=self.records();records.remove(next(r for r in records if r.get('type')=='event'))
        result,words=characterize.characterize(records,True)
        self.assertFalse(result['contiguous_output_eligible']);self.assertEqual(words,[])
        self.assertIn('integrity_error',result)

    def test_synthetic_not_accepted_without_explicit_flag(self):
        result,words=characterize.characterize(self.records())
        self.assertFalse(result['contiguous_output_eligible']);self.assertEqual(words,[])

    def test_malformed_input_keeps_failure_report_and_no_raw_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'bad.ndjson';source.write_bytes(b'{broken\n')
            output=root/'report.json';raw=root/'words.bin'
            result=subprocess.run(['python3',str(Path(characterize.__file__)),str(source),'--output',str(output),'--raw',str(raw)],capture_output=True)
            self.assertEqual(result.returncode,2);self.assertFalse(raw.exists())
            self.assertFalse(json.loads(output.read_text())['contiguous_output_eligible'])
            self.assertEqual(source.read_bytes(),b'{broken\n')


if __name__=='__main__':unittest.main()
