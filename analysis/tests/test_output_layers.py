import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import unittest

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('replay',ROOT/'analysis/src/replay_display_trace.py')
replay=importlib.util.module_from_spec(spec);spec.loader.exec_module(replay)


class OutputLayerTests(unittest.TestCase):
    def snapshots(self,mode=1,pattern=None):
        args=[str(ROOT/'.tools/host-tests/smart_output_fixture'),str(mode)]
        if pattern:args.append(pattern)
        return json.loads(subprocess.check_output(args,text=True))

    def test_production_output_and_underlying_palette_replay(self):
        for mode in [1,7,8]:
            with self.subTest(mode=mode):
                snapshots=self.snapshots(mode)
                result=replay.verify_snapshots(snapshots,allow_test=True)
                self.assertTrue(result['complete_sequence'])
                self.assertEqual(result['segments'][0]['rendered_frames'],40)
                events=[e for s in snapshots for e in s['events'] if e['kind']=='frame']
                self.assertEqual({e['output_audit']['layer'] for e in events},{'alert','quiet','ambient'})
                self.assertEqual(events[-1]['effective_frame']['commanded_rgb'],events[-1]['frame']['commanded_rgb'])

    def test_pulse_and_solid_transitions_replay(self):
        for mode in [1,7,8]:
            for pattern in ['pulse','solid']:
                self.assertTrue(replay.verify_snapshots(self.snapshots(mode,pattern),True)['complete_sequence'])

    def test_other_modes_and_manual_calibration_keep_exact_commands(self):
        for mode in [0,2,3,4,5,6]:
            self.assertTrue(replay.verify_snapshots(self.snapshots(mode),True)['complete_sequence'])

    def test_finite_control_transition_follows_current_ambient_target(self):
        self.assertTrue(replay.verify_snapshots(self.snapshots(1,'follow'),True)['complete_sequence'])

    def test_tampered_actual_command_and_missing_audit_fail_closed(self):
        snapshots=self.snapshots();broken=copy.deepcopy(snapshots)
        frame=next(e for e in broken[0]['events'] if e['kind']=='frame');frame['effective_frame']['commanded_rgb'][0]=32
        with self.assertRaises(ValueError):replay.verify_snapshots(broken,True)
        frame=next(e for e in snapshots[0]['events'] if e['kind']=='frame');del frame['output_audit']
        with self.assertRaises(ValueError):replay.verify_snapshots(snapshots,True)

    def test_recording_blackout_and_alert_are_preserved_but_not_inferential(self):
        import analyze
        build=ROOT/'.tools/host-tests'
        subprocess.run([str(build/'session_writer_fixture'),str(build/'visual-test.ndjson'),str(build/'visual-color.ndjson'),
            str(build/'visual-interrupted.ndjson'),str(build/'visual-health.ndjson')],check=True)
        for layer in ['quiet','alert']:
            report,samples=analyze.audit(build/f'visual-test.ndjson.visual-{layer}')
            self.assertEqual(len(samples),32);self.assertTrue(report['raw_count_complete'])
            self.assertTrue(report['finalization_complete']);self.assertTrue(report['visual_intervention'])
            self.assertFalse(report['exploratory_comparison_eligible']);self.assertFalse(report['fixed_n_eligible'])
            self.assertEqual(report['visual_outputs'][0]['layer'],layer)
            color,words=analyze.audit(build/f'visual-test.ndjson.visual-{layer}-color')
            self.assertEqual(len(words),32);self.assertEqual(color['color_outcome']['hits'],2)
            self.assertFalse(color['fixed_n_eligible']);self.assertTrue(color['visual_intervention'])


if __name__=='__main__':unittest.main()
