"""Target-instruction budget regressions; no ESP32 or private recordings needed."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('target_stack', Path(__file__).resolve().parents[2] / 'tools/check-target-stack.py')
stack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stack)

CONFIG = {'CONFIG_ESP_MAIN_TASK_STACK_SIZE': 9216,
          'CONFIG_ESP_SYSTEM_EVENT_TASK_STACK_SIZE': 2304, 'CONFIG_ESP_TIMER_TASK_STACK_SIZE': 3584}


def node(name, frame, calls=()):
    return dict(name=name, frame=frame, calls=set(calls), indirect=0, dynamic=False)


def callbacks(functions):
    functions.update({10: node('_ZN3omlL3getEP9httpd_req', 32),
                      11: node('_ZN3omlL4postEP9httpd_req', 32),
                      12: node('_ZN3omlL6eventsEPvPKclS0_', 64),
                      13: node('_ZZN3oml12network_initEvENUlPvE_4_FUNES0_', 32),
                      14: node('_ZN3oml12_GLOBAL__N_116receive_callbackE', 112)})
    return functions


class TargetStackTests(unittest.TestCase):
    def test_failed_dev5_exact_nested_frames_rejected(self):
        # Actual Xtensa frame sizes from the failed candidate, including the
        # footer workspace inlined into Session::init by the size optimizer.
        text = '''4200e7b4 <app_main>:
4200e7b4: 118136 entry a1, 0x8c0
4200e7b7: 000025 call8 42011c84 <_ZN3oml7Session4initEv>
42011c84 <_ZN3oml7Session4initEv>:
42011c84: 260136 entry a1, 0x1300
42011c87: 000025 call8 4201185c <_ZN3omlL21recover_header_schemaEPKc>
4201185c <_ZN3omlL21recover_header_schemaEPKc>:
4201185c: 206136 entry a1, 0x1030
'''
        functions = callbacks(stack.disassembly(text))
        used, _ = stack.peak(functions, 0x4200e7b4)
        self.assertEqual(used, 11248)
        result = stack.evaluate(functions, dict(CONFIG, CONFIG_ESP_MAIN_TASK_STACK_SIZE=8192), 8192)
        self.assertFalse(result['passed'])
        self.assertEqual(result['startup_recovery']['application_peak'], 11248)

    def test_small_recovery_path_and_reserve_pass(self):
        functions = callbacks({1: node('app_main', 208, [2]),
                               2: node('_ZN3oml7Session4initEv', 768, [3]),
                               3: node('_ZN3omlL21recover_header_schemaEPKcPc', 48)})
        result = stack.evaluate(functions, CONFIG, 8192)
        self.assertTrue(result['passed'])
        self.assertEqual(result['startup_recovery']['application_peak'], 1024)

    def test_runtime_path_needs_calculated_headroom_not_just_fit(self):
        functions = callbacks({1: node('app_main', 208, [2, 3]),
                               2: node('_ZN3oml7Session4initEv', 768),
                               3: node('_ZN3omlL8run_lampEv', 1440, [4]),
                               4: node('_ZN3oml4workEv', 1936)})
        self.assertFalse(stack.evaluate(functions, dict(CONFIG, CONFIG_ESP_MAIN_TASK_STACK_SIZE=8192), 8192)['passed'])
        self.assertTrue(stack.evaluate(functions, CONFIG, 8192)['passed'])

    def test_literal_indirect_call_and_compiler_clone_counted(self):
        text = '''42000000 <app_main>:
42000000: 004136 entry a1, 32
42000003: 000081 l32r a8, 42001000 <literal> (42000010 <_ZN3omlL4postEP9httpd_req$part$0>)
42000006: 0000a2 movi a10, 0
42000009: 0008e0 callx8 a8
42000010 <_ZN3omlL4postEP9httpd_req$part$0>:
42000010: 004136 entry a1, 0xc90
'''
        functions = stack.disassembly(text)
        self.assertEqual(stack.peak(functions, 0x42000000)[0], 3248)

    def test_json_recursion_is_bounded_and_unknown_cycles_fail(self):
        functions = {1: node('_ZN3omlL21unique_recovered_keysEPK5cJSON', 32, [1])}
        self.assertEqual(stack.peak(functions, 1)[0], 9 * 32)
        functions[1]['name'] = '_ZN3oml4oopsEv'
        with self.assertRaisesRegex(ValueError, 'Unbudgeted'):
            stack.peak(functions, 1)

    def test_dynamic_frame_and_new_indirect_call_fail_closed(self):
        functions = callbacks({1: node('app_main', 208, [2]), 2: node('_ZN3oml7Session4initEv', 768)})
        functions[1]['indirect'] = 1
        self.assertFalse(stack.evaluate(functions, CONFIG, 8192)['passed'])
        functions[1]['dynamic'] = True
        with self.assertRaisesRegex(ValueError, 'Unknown/dynamic'):
            stack.peak(functions, 1)

    def test_stop_io_failure_reentry_only_counts_guard_frame(self):
        functions = {1: node('_ZN3oml7Session4stopEPKc', 32, [2]),
                     2: node('_ZN3oml7Session4stopEPKc$part$0', 752, [3]),
                     3: node('_ZN3oml7Session12color_choiceEmyxiPKc', 320, [1])}
        self.assertEqual(stack.peak(functions, 1)[0], 32 + 752 + 320 + 32)


if __name__ == '__main__':
    unittest.main()
