import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
import palette_dynamics as palette
import analyze
import replay_display_trace as display


class PaletteDynamicsTests(unittest.TestCase):
    def test_production_session_export_replays_palette_scores(self):
        root=Path(__file__).resolve().parents[2]/'.tools/host-tests'
        for mode in (7,8):
            report,_=analyze.audit(root/f'session-writer.ndjson.palette{mode}')
            self.assertTrue(report['synthetic_data'])
            self.assertTrue(report['health_consistent'])
            self.assertTrue(report['finalization_complete'])
            self.assertEqual(report['palette_score']['state']['samples'],128)
            self.assertFalse(report['palette_score']['inferentially_eligible'])
            if mode==7:
                self.assertEqual(report['palette_score']['state']['completed'],1)
                self.assertEqual(report['palette_score']['state']['returns'],0)
                self.assertEqual(report['palette_score']['completed_statistics']['hits'],1)

    def test_independent_replay_of_production_engine_and_frame_rate_invariance(self):
        binary=Path(__file__).resolve().parents[2]/'.tools/host-tests/palette_fixture'
        states={mode:palette.initial() for mode in (7,8)}
        rendered={mode:[0.0,0.0,0.0] for mode in (7,8)}
        alpha=-math.expm1(-50/1500)
        output=subprocess.check_output([str(binary)],text=True)
        for line in output.splitlines():
            row=json.loads(line)
            self.assertTrue(row['synthetic_data'])
            palette.sample(states[row['mode']],row['word'],row['mode'],palette.DEFAULTS)
            self.assertEqual(states[row['mode']],row['state'])
            state=states[row['mode']]
            hue,saturation,target=rendered[row['mode']]
            if state['index']>=0: target=display.PALETTE_V1[state['index']]
            hue=(hue+((target-hue+180)%360-180)*alpha)%360
            desired=0 if state['index']<0 else state['stage']*.25 if row['mode']==7 else 1
            saturation+=(desired-saturation)*alpha
            if row['mode']==8 and state['index']<0: saturation=0
            rendered[row['mode']]=[hue,saturation,target]
            expected=display.command_rgb(hue,.9*saturation,.08,dict(gain_red=1,gain_green=1,gain_blue=1))
            self.assertEqual(row['commanded_rgb'],expected)

    def test_exact_window_distribution_against_enumerated_small_binomial(self):
        # Independent binomial PMF evaluation instead of the integer recurrence.
        for threshold in (2,8,16,32):
            expected=sum(math.comb(32,k)/2**32 for k in range(33) if abs(2*k-32)>=threshold)
            self.assertEqual(palette.window_tail(1,threshold),expected)
        model=palette.null_model(palette.DEFAULTS)
        self.assertAlmostEqual(model['rainbow_hold_probability']+model['rainbow_leap_probability']+
            2*model['rainbow_each_direction_probability'],1)

    def test_seeded_null_simulation_and_exact_leap_frequency(self):
        settings=dict(palette.DEFAULTS,palette_window_words=1,palette_stage_net=4,
                      palette_stage_increment=2,palette_leap_net=12,palette_white_words=1)
        first=palette.simulate(8,settings,100,500,123)
        self.assertEqual(first,palette.simulate(8,settings,100,500,123))
        leaps=sum(row['leaps'] for row in first['outcomes'])
        # Initial selection, white-hold and destination draws are not windows.
        windows=sum(row['samples']-row['selections']-row['leaps']+int(row['white_remaining']>0)
                    for row in first['outcomes'])
        expected=palette.window_tail(1,12)
        self.assertLess(abs(leaps/windows-expected),6*math.sqrt(expected*(1-expected)/windows))
        self.assertLess(abs(sum(row['displacement_steps'] for row in first['outcomes'])),1000)

    def test_scoring_uses_recorded_times_not_nominal_sampling(self):
        settings=dict(palette.DEFAULTS,mode=7)
        records=[dict(word=0x000fffff,healthy=True,t_us=i*70000,attempt_i=i)
                 for i in range(16)]
        records.append(dict(word=0,healthy=True,t_us=2000000,attempt_i=16))
        report=palette.score(records,settings)
        self.assertEqual(report['first_activation_us'],2000000)
        self.assertEqual(report['first_target_us'],2000000)
        self.assertEqual(report['state']['target_selections'],1)
        self.assertFalse(report['inferentially_eligible'])

    def test_invalid_and_partial_configuration_rejected(self):
        with self.assertRaises(ValueError):
            palette.validate({'palette_window_words':16})
        with self.assertRaises(ValueError):
            palette.validate(dict(palette.DEFAULTS,palette_stage_net=3))
        with self.assertRaises(ValueError):
            palette.simulate(8,palette.DEFAULTS,100000,10000,1)

    def test_legacy_palette_trace_algorithm_is_preserved(self):
        state=display.palette_reset(7)
        display.palette_sample(state,3)
        self.assertEqual((state['index'],state['level'],state['saturation']),(3,1,.25))
        for _ in range(15): display.palette_sample(state,0xaaaaaaaa)
        self.assertEqual(state['level'],2)
        rainbow=display.palette_reset(8)
        display.palette_sample(rainbow,7)
        for _ in range(16): display.palette_sample(rainbow,0xffffffff)
        self.assertEqual(rainbow['index'],0) # original v1 direction stays unchanged


if __name__=='__main__':
    unittest.main()
