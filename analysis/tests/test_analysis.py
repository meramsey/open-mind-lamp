import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1] / 'src/analyze.py'
spec = importlib.util.spec_from_file_location('analyze', MODULE)
analyze = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analyze)


def fixture(reason='completed'):
    settings = dict(brightness=.08, saturation=.9, sensitivity=.2, smoothing_ms=1500,
                    starting_hue=180, sample_hz=20, accumulation_ms=1000, frame_hz=30,
                    pixel=0, gain_red=1, gain_green=1, gain_blue=1, mode=1,
                    enabled=True, rgb_order=False, channel_order_confirmed=False)
    header = dict(type='header', schema=1, id='0000000000000001', firmware='0.2.1', idf='v6.1',
                  source='esp32s3-hwrng-rf-no-sleep', entropy_config=(
                      'Wi-Fi AP always active; WIFI_PS_NONE; no light sleep; 32-bit unmodified SDK RNG words (application output, not direct physical-noise measurements)'),
                  condition='control', direction='high', protocol='test-protocol',
                  client_utc='2026-12-08T00:00:00Z', clock='monotonic microseconds; client UTC is unverified',
                  algorithm='net-bits-v1-lsb-first', planned_samples=32, start_us=1,
                  initial_hue=180, settings=settings)
    samples = [dict(type='sample', i=i, t_us=i * 50000, word=0xAAAAAAAA, late_us=0, healthy=True) for i in range(32)]
    return [header, *samples, dict(type='footer', count=32, ones=512, reason=reason)]


def fixture_v2():
    records = fixture()
    header = records[0]; header['schema'] = 2
    for sample in records[1:-1]:
        sample['word'] = 0x001fffff
        sample['missed_slots'] = 0
        sample['attempt_i'] = sample['i']
    records[-1].update(ones=672, rejected_reads=0, missed_slots=0,
                       end_us=1_550_001, attempts=32, acquisition_fault=False,
                       acquisition_recovered=False, io_failed=False,
                       color_choices_scheduled=0,color_choices_recorded=0,
                       color_choices_missed=0,color_hits=0,color_outcome_status='not_configured')
    header.update(health_initial_state={
        'algorithm':'health-v1-lsb-window-1024-run-64-balance-384-640',
        'words':16,'ones':192,'run':20,'window_bits':512,'window_ones':192,
        'last_valid':True,'last_bit':False,'failed':False},
        provenance={
            'complete_at_acquisition':True,'synthetic_data':False,'source_commit':'0'*40,'sdk_commit':'1'*40,'source_dirty':False,
            'firmware_elf_sha256':'a'*64,'firmware_elf_hash_chars':64,'dependency_lock_sha256':'b'*64,
            'build_config_sha256':'c'*64,'device_id':'d'*64,'boot_id':'1234abcd',
            'physical_model':'Waveshare ESP32-S3-Matrix','pcb_revision_observed':'unmarked',
            'raw_word_definition':'unmodified SDK RNG words returned by application; not direct physical-noise measurements'},
        study={'status':'exploratory_unplanned','study_id':None,'plan_sha256':None,
               'allocation_id':None,'allocation_sha256':None},
        walk_initial_state={'target_hue':180,'rendered_hue':180,'pending_net':0,
                            'pending_samples':0,'window_id':0})
    header['walk_reset']={'reason':'trial_start','reset_count':1,'boot_id':'1234abcd'}
    header['display_replay']='raw_bits_only; jitter-dependent LED events are not recorded'
    header['display_algorithm']='walk-render-v1'
    header['planned_attempts']=None
    header['color_outcome']=None
    header['color_mode_initial_state']=None
    records.append(dict(type='finalization',state='committed',algorithm='close-then-rename-v1'))
    return records


def fixture_color_v2(missed_first=False):
    records=fixture_v2(); header=records[0]
    header['provenance']['synthetic_data']=True
    header['provenance']['complete_at_acquisition']=False
    header['study']['status']='synthetic_test'
    header['settings']['mode']=9
    header['display_algorithm']='color-modes-v1'
    header['display_replay']='fixed_color_choices_and_raw_bits; complete LED rendering trace not recorded'
    header['planned_attempts']=32
    header['color_mode_initial_state']={'mode':9,'palette_version':'open-mind-lamp-palette-v1',
        'state':'await_fixed_scored_choice','palette_index':None,'saturation':0,'level':0,
        'words_in_step':0,'pending_net':0}
    header['color_outcome']={'schema':'fixed-eight-way-color-v1','blocks':2,'words_per_block':16,
        'target_index':7,'palette_version':'open-mind-lamp-palette-v1','mapping':'word-low-3-bits-v1',
        'sidedness':'greater','choice_attempt_position':'first_attempt_per_block'}
    pre=records[:1]; samples=records[1:-2]; footer=records[-2]; finalization=records[-1]
    stream=[]; seq=0
    if missed_first:
        stream.append({'type':'event','seq':seq,'kind':'acquisition_rejected','t_us':25000,
            'attempt_i':0,'rejected_reads':1,'missed_slots':1}); seq+=1
        stream.append({'type':'color_choice','seq':seq,'block':0,'attempt_i':0,'t_us':25000,
            'status':'missed','color_index':None,'hit':None,'reason':'acquisition_rejected'}); seq+=1
        stream.append({'type':'event','seq':seq,'kind':'acquisition_recovered','t_us':40000,
            'attempt_i':1,'rejected_reads':1,'missed_slots':1}); seq+=1
        samples=samples[1:]
        for i,sample in enumerate(samples): sample.update(i=i,attempt_i=i+1,t_us=(i+2)*50000)
        stream.extend(samples[:15])
        stream.append({'type':'color_choice','seq':seq,'block':1,'attempt_i':16,'t_us':800000,
            'status':'recorded','color_index':7,'hit':True,'reason':None}); seq+=1
        stream.extend(samples[15:])
        footer.update(count=31,ones=31*21,end_us=1_650_001,attempts=32,rejected_reads=1,
            missed_slots=1,acquisition_fault=True,acquisition_recovered=True)
        footer.update(color_choices_recorded=1,color_choices_missed=1,color_hits=1)
    else:
        stream.append({'type':'color_choice','seq':seq,'block':0,'attempt_i':0,'t_us':0,
            'status':'recorded','color_index':7,'hit':True,'reason':None}); seq+=1
        stream.extend(samples[:16])
        stream.append({'type':'color_choice','seq':seq,'block':1,'attempt_i':16,'t_us':800000,
            'status':'recorded','color_index':7,'hit':True,'reason':None}); seq+=1
        stream.extend(samples[16:])
        footer.update(color_choices_recorded=2,color_choices_missed=0,color_hits=2)
    footer.update(color_choices_scheduled=2,color_outcome_status='scheduled_attempt_budget_reached')
    return [*pre,*stream,footer,finalization]


class AnalysisTests(unittest.TestCase):
    def audit(self, records):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'trial.ndjson'
            path.write_text('\n'.join(json.dumps(x) for x in records) + '\n')
            return analyze.audit(path)

    def test_binomial_matches_exact_enumeration(self):
        for n in range(1, 45):
            for k in range(n + 1):
                exact = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
                self.assertAlmostEqual(analyze.binomial_lower(n, k), exact, places=12)
        for n in range(1, 18):
            for k in range(n+1):
                exact=sum(math.comb(n,i)*(.125**i)*(.875**(n-i)) for i in range(k+1))
                self.assertAlmostEqual(analyze.binomial_lower_probability(n,k,.125),exact,places=12)

    def test_extreme_tail_and_large_center(self):
        self.assertAlmostEqual(analyze.statistics(32, 32)['p_two_sided'], 2 / 2**32)
        self.assertAlmostEqual(analyze.statistics(131072, 65536)['p_two_sided'], 1)
        self.assertLess(analyze.statistics(1024, 600)['p_predeclared_one_sided'], .00001)
        self.assertGreater(analyze.statistics(1024, 600, 'low')['p_predeclared_one_sided'], .99)

    def test_round_trip_counts_hash_and_eligibility(self):
        report, samples = self.audit(fixture())
        self.assertFalse(report['fixed_n_eligible'])
        self.assertEqual(report['protocol_eligibility'], 'unknown_schema1_protocol_not_independently_verified')
        self.assertFalse(report['provenance_complete'])
        self.assertEqual(report['statistics']['z'], 0)
        self.assertEqual(len(report['sha256']), 64)
        self.assertEqual(len(samples), 32)

    def test_gaps_tampering_and_footer_order_rejected(self):
        for field, value in [('word', 2**32), ('word', True), ('i', 4), ('t_us', -1), ('healthy', 1)]:
            records = fixture(); records[1][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.audit(records)
        records = fixture(); records[-1]['ones'] += 1
        with self.assertRaises(ValueError): self.audit(records)
        records = fixture(); records.append(records[1])
        with self.assertRaises(ValueError): self.audit(records)

    def test_interrupted_early_and_test_source_not_eligible(self):
        self.assertFalse(self.audit(fixture()[:-1])[0]['fixed_n_eligible'])
        self.assertFalse(self.audit(fixture('user_stopped'))[0]['fixed_n_eligible'])
        records = fixture(); records[0]['source'] = 'deterministic-test'
        with self.assertRaisesRegex(ValueError, 'source declaration'):
            self.audit(records)
        records = fixture('health_failure'); records[10]['healthy'] = False
        report, _ = self.audit(records)
        self.assertFalse(report['fixed_n_eligible'])
        self.assertFalse(report['exploratory_comparison_eligible'])

    def test_truncation_requires_explicit_salvage(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'broken.ndjson'
            path.write_text('\n'.join(json.dumps(x) for x in fixture()[:-1]) + '\n{"type":')
            with self.assertRaises(ValueError): analyze.audit(path)
            report, samples = analyze.audit(path, True)
            self.assertTrue(report['truncated_last_line'])
            self.assertFalse(report['fixed_n_eligible'])
            self.assertEqual(len(samples), 32)

    def test_duplicate_keys_rejected(self):
        with self.assertRaises(ValueError):
            json.loads('{"word":0,"word":1}', object_pairs_hook=analyze.unique_object)

    def test_header_completeness_and_unsupported_schema(self):
        records = fixture(); del records[0]['protocol']
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            self.audit(records)
        records = fixture(); records[0]['schema'] = 3
        with self.assertRaisesRegex(ValueError, 'Unsupported schema'):
            self.audit(records)
        records = fixture(); records[0]['start_us'] = True
        with self.assertRaisesRegex(ValueError, 'Invalid schema'):
            self.audit(records)
        records = fixture(); records[0]['initial_hue'] = 999
        with self.assertRaisesRegex(ValueError, 'initial hue'):
            self.audit(records)
        records = fixture(); records[0]['source'] = []
        with self.assertRaisesRegex(ValueError, 'source declaration'):
            self.audit(records)
        records = fixture(); records[0]['firmware'] = ''
        with self.assertRaisesRegex(ValueError, 'firmware'):
            self.audit(records)

    def test_complete_setting_schema_and_cross_field_validation(self):
        for field, value in [('brightness', True), ('sample_hz', 20.0),
                             ('enabled', 1), ('mode', 7), ('gain_red', 0.1)]:
            records = fixture(); records[0]['settings'][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.audit(records)
        records = fixture(); del records[0]['settings']['gain_blue']
        with self.assertRaisesRegex(ValueError, 'Incomplete schema-1 settings'):
            self.audit(records)
        records = fixture(); records[0]['settings']['starting_hue'] = 90
        with self.assertRaisesRegex(ValueError, 'does not match'):
            self.audit(records)

    def test_unknown_footer_reason_rejected(self):
        records = fixture(); records[-1]['reason'] = 'success'
        with self.assertRaisesRegex(ValueError, 'footer reason'):
            self.audit(records)

    def test_replays_health_instead_of_trusting_healthy_flags(self):
        records = fixture()
        for sample in records[1:-1]: sample['word'] = 0xffffffff
        records[-1]['ones'] = 32 * 32
        report, _ = self.audit(records)
        self.assertFalse(report['fixed_n_eligible'])
        self.assertEqual(report['acquisition_integrity'], 'contradicted_by_observed_words')

    def test_unknown_continuous_window_phase_is_not_a_false_contradiction(self):
        records = fixture()
        for sample in records[1:-1]: sample['word'] = 0x001fffff
        records[-1]['ones'] = 32 * 21
        report, _ = self.audit(records)
        self.assertIsNone(report['health_consistent'])
        self.assertEqual(report['health_window_balance'], 'unknown_legacy_window_alignment')
        self.assertTrue(report['exploratory_comparison_eligible'])
        self.assertFalse(report['fixed_n_eligible'])

    def test_relative_sample_times_do_not_compare_to_absolute_start(self):
        records = fixture(); records[0]['start_us'] = 9_000_000
        report, _ = self.audit(records)
        self.assertTrue(report['structural_valid'])

    def test_cli_exploratory_comparison_uses_real_reports_without_eligibility_override(self):
        control, intention = fixture(), fixture()
        intention[0]['id'] = '0000000000000002'
        intention[0]['condition'] = 'intention'
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / 'control.ndjson', Path(directory) / 'intention.ndjson']
            for path, records in zip(paths, (control, intention)):
                path.write_text(''.join(json.dumps(record) + '\n' for record in records))
            output = subprocess.run([sys.executable, '-B', str(MODULE), *map(str, paths), '--compare'],
                                    check=True, capture_output=True, text=True)
            result = json.loads(output.stdout)
        self.assertFalse(result['trials'][0]['fixed_n_eligible'])
        self.assertTrue(result['trials'][0]['exploratory_comparison_eligible'])
        self.assertTrue(result['comparison']['comparison_eligible'])
        self.assertEqual(result['comparison']['groups']['control']['sessions'], 1)
        self.assertEqual(result['comparison']['groups']['intention']['sessions'], 1)
        self.assertEqual(result['comparison']['method'], 'legacy-pooled-bit-two-proportion-normal-v1')

    def test_exploratory_comparison_rejects_incompatible_protocols(self):
        c, i = self.audit(fixture())[0], self.audit(fixture())[0]
        i['condition'] = 'intention'; i['protocol'] = 'different protocol'
        result = analyze.compare([c, i])
        self.assertFalse(result['comparison_eligible'])
        self.assertIn('protocol', result['note'])

    def test_schema2_replays_actual_initial_health_window_and_commit(self):
        report, _ = self.audit(fixture_v2())
        self.assertEqual(report['schema'],2)
        self.assertTrue(report['health_consistent'])
        self.assertEqual(report['health_window_balance'],'replayed_exact_initial_window_state')
        self.assertTrue(report['provenance_complete'])
        self.assertTrue(report['finalization_complete'])
        self.assertFalse(report['synthetic_data'])
        self.assertFalse(report['fixed_n_eligible'])

    def test_schema2_unknown_or_faulted_finalization_stays_ineligible(self):
        records=fixture_v2(); records.pop()
        report,_=self.audit(records)
        self.assertFalse(report['finalization_complete'])
        self.assertFalse(report['exploratory_comparison_eligible'])
        records=fixture_v2()
        for sample in records[2:-2]: sample['attempt_i']+=1
        records.insert(2,dict(type='event',seq=0,kind='acquisition_rejected',attempt_i=1,
            t_us=25000,rejected_reads=1,missed_slots=1))
        records.insert(3,dict(type='event',seq=1,kind='acquisition_recovered',attempt_i=2,
            t_us=40000,rejected_reads=1,missed_slots=1))
        records[-2].update(rejected_reads=1,missed_slots=1,attempts=33,
                           acquisition_fault=True,acquisition_recovered=True)
        report,_=self.audit(records)
        self.assertTrue(report['acquisition_fault'])
        self.assertEqual(report['rejected_reads'],1)
        self.assertFalse(report['exploratory_comparison_eligible'])

    def test_schema2_does_not_false_pass_wrong_initial_health_state(self):
        records=fixture_v2(); records[0]['health_initial_state']['ones']=380
        records[0]['health_initial_state']['window_ones']=380
        report,_=self.audit(records)
        self.assertFalse(report['health_consistent'])
        self.assertTrue(report['acquisition_fault'])
        self.assertEqual(report['acquisition_integrity'],'failed_session_integrity')

    def test_fixed_color_protocol_records_each_choice_but_synthetic_is_not_a_genuine_acquisition(self):
        report,_=self.audit(fixture_color_v2())
        color=report['color_outcome']
        self.assertTrue(color['exact_score_computable'])
        self.assertFalse(color['inferentially_eligible'])
        self.assertFalse(color['study_bundle_verified'])
        self.assertEqual(color['declared_study_status'],'synthetic_test')
        self.assertEqual(color['target_name'],'magenta')
        self.assertEqual(color['recorded_choices'],2)
        self.assertEqual(color['hits'],2)
        self.assertAlmostEqual(color['statistics']['p_value_exact'],1/64)
        indices=[word&7 for word in range(256)]
        self.assertEqual([indices.count(i) for i in range(8)],[32]*8)

    def test_standalone_unverified_confirmatory_claim_never_sets_color_inference_eligible(self):
        # Deliberately false non-synthetic provenance fields model an unverified
        # header claim; this temporary fixture is never experimental data.
        records=fixture_color_v2()
        records[0]['provenance'].update(synthetic_data=False,complete_at_acquisition=True)
        records[0]['study']['status']='locked_confirmatory'
        records[0]['study'].update(study_id='unverified-claim',plan_sha256='e'*64,
                                   allocation_id='B0001-S1',allocation_sha256='f'*64)
        report,_=self.audit(records)
        color=report['color_outcome']
        self.assertTrue(color['exact_score_computable'])
        self.assertEqual(color['declared_study_status'],'locked_confirmatory')
        self.assertFalse(color['study_bundle_verified'])
        self.assertFalse(color['inferentially_eligible'])
        self.assertFalse(report['fixed_n_eligible'])
        self.assertEqual(report['protocol_eligibility'],'not_established_without_verified_study_bundle')

    def test_exact_color_binomial_hit_math(self):
        scored=analyze.color_binomial_statistics(2,2,'greater')
        self.assertEqual(scored['null_probability'],1/8)
        self.assertAlmostEqual(scored['p_value_exact'],1/64)
        self.assertAlmostEqual(scored['risk_difference'],.875)

    def test_rejected_color_choice_is_logged_as_a_miss_not_replaced(self):
        report,_=self.audit(fixture_color_v2(missed_first=True))
        color=report['color_outcome']
        self.assertEqual(color['scheduled_blocks'],2)
        self.assertEqual(color['recorded_choices'],1)
        self.assertEqual(color['missed_choices'],1)
        self.assertEqual(color['hits'],1)
        self.assertFalse(color['exact_score_computable'])

    def test_real_production_session_writer_fault_recovery_export(self):
        build=Path(__file__).resolve().parents[2]/'.tools/host-tests'
        binary=build/'session_writer_fixture'
        output=build/'session-writer.ndjson'
        color_output=build/'session-color.ndjson'
        interrupted_color_output=build/'session-color-interrupted.ndjson'
        health_failure_output=build/'session-health-failure.ndjson'
        if not binary.exists():
            subprocess.run(['cmake','--build',str(build),'--target','session_writer_fixture'],check=True)
        subprocess.run([str(binary),str(output),str(color_output),str(interrupted_color_output),
                        str(health_failure_output)],check=True)
        report,samples=analyze.audit(output)
        self.assertEqual(report['schema'],2)
        self.assertEqual(report['count'],32)
        self.assertEqual(len(samples),32)
        self.assertTrue(report['acquisition_fault'])
        self.assertEqual(report['rejected_reads'],2)
        self.assertEqual(report['missed_slots'],4)
        self.assertTrue(report['finalization_complete'])
        self.assertTrue(report['synthetic_data'])
        self.assertFalse(report['provenance_complete'])
        self.assertFalse(report['exploratory_comparison_eligible'])
        self.assertEqual(report['study']['status'],'locked_pilot')
        color_report,_=analyze.audit(color_output)
        self.assertEqual(color_report['color_outcome']['recorded_choices'],2)
        self.assertEqual(color_report['color_outcome']['hits'],2)
        self.assertTrue(color_report['color_outcome']['exact_score_computable'])
        self.assertFalse(color_report['color_outcome']['inferentially_eligible'])
        interrupted_report,_=analyze.audit(interrupted_color_output)
        self.assertEqual(interrupted_report['reason'],'user_stopped')
        self.assertEqual(interrupted_report['color_outcome']['recorded_choices'],1)
        self.assertEqual(interrupted_report['color_outcome']['missed_choices'],1)
        self.assertFalse(interrupted_report['color_outcome']['exact_score_computable'])
        failed_report,_=analyze.audit(health_failure_output)
        self.assertTrue(failed_report['structural_valid'])
        self.assertTrue(failed_report['health_replay_agrees'])
        self.assertTrue(failed_report['health_failed'])
        self.assertTrue(failed_report['acquisition_fault'])
        self.assertEqual(failed_report['reason'],'health_failure')
        self.assertFalse(failed_report['fixed_n_eligible'])

    def test_control_comparison(self):
        c = self.audit(fixture())[0]
        i = dict(c, condition='intention', id='intention')
        result = analyze.compare([c, i])
        self.assertEqual(result['exploratory_z'], 0)
        self.assertEqual(result['exploratory_p_two_sided'], 1)


if __name__ == '__main__': unittest.main()
