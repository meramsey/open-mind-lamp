import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('red_pilot',ROOT/'examples/manuals/prepare_red_pilot.py')
pilot=importlib.util.module_from_spec(spec);spec.loader.exec_module(pilot)


class ManualProtocolTests(unittest.TestCase):
    def test_rehearsal_plan_matches_fixed_budget_and_tool_work_limit(self):
        plan=pilot.prepare(ROOT/'examples/manuals/red-target-apparatus.template.json',True)
        self.assertEqual(plan['color_outcome']['target_index'],0)
        self.assertEqual(plan['words_per_session'],plan['color_outcome']['blocks']*plan['color_outcome']['words_per_block'])
        self.assertLessEqual(plan['power_calculation']['replicates']*4*plan['blocks']*plan['words_per_session']*32,20000000)
        self.assertEqual(plan['status'],'pilot')

    def test_unedited_apparatus_is_not_a_real_observation(self):
        with self.assertRaisesRegex(ValueError,'template'):pilot.prepare(ROOT/'examples/manuals/red-target-apparatus.template.json')

    def test_real_target_requires_confirmed_calibration(self):
        data=json.loads((ROOT/'examples/manuals/red-target-apparatus.template.json').read_text())
        for key,value in data.items():
            if isinstance(value,str) and 'REPLACE:' in value:data[key]='explicitly unknown in this software test'
        data['record_type']='SOFTWARE_TEST_ONLY'
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'apparatus.json';path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,'calibration'):pilot.prepare(path)


if __name__=='__main__':unittest.main()
