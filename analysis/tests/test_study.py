import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

MODULE=Path(__file__).resolve().parents[1]/'src/study.py'
spec=importlib.util.spec_from_file_location('study',MODULE)
study=importlib.util.module_from_spec(spec); spec.loader.exec_module(study)


def plan_fixture(apparatus_hash):
    settings={'brightness':.08,'saturation':.9,'sensitivity':.2,'smoothing_ms':1500,
        'starting_hue':180,'sample_hz':20,'accumulation_ms':1000,'frame_hz':30,'pixel':0,
        'gain_red':1,'gain_green':1,'gain_blue':1,'mode':1,'enabled':True,
        'rgb_order':False,'channel_order_confirmed':False}
    return {'schema':study.PLAN_SCHEMA,'study_id':'study-synthetic-test','protocol_id':'protocol-synthetic-test',
        'hypothesis':'Synthetic test: directional score is larger in intention than control.',
        'primary_outcome':'direction_adjusted_bit_fraction','target':'intention_minus_control',
        'sidedness':'greater','words_per_session':32,'blocks':2,'inter_session_pause_seconds':30,
        'initial_walk_state':'reset_to_start_each_session','source':'esp32s3-hwrng-rf-no-sleep',
        'apparatus':{'hardware_design':'1.0-fit-prototype','firmware_version':'0.2.1',
            'board_model':'Waveshare ESP32-S3-Matrix','pcb_revision':'unmarked','board_placement':'Solo lamp position',
            'settings':settings,'power':'separately documented supply','cables':'one USB lead',
            'shade':'neutral white PETG; exact thickness measured in this fixture: not a physical claim',
            'baffle':'configured as documented','viewing':'synthetic test configuration',
            'manifest_path':'apparatus_manifest.json','manifest_sha256':apparatus_hash},
        'allocation':{'unit':'matched_pair_block','blocking_factors':['direction'],
            'direction_levels':['high','low'],'algorithm':'hmac-sha256-counter-reject-v1'},
        'analysis':{'statistic':'paired_direction_adjusted_mean_difference','sidedness':'greater',
            'alpha':.05,'multiplicity':'none_single_primary_outcome','interval_method':'paired-t95-table-then-asymptotic-v1'},
        'policies':{'stopping':'fixed_planned_sessions_no_outcome_stopping','missing_data':'retain_missing_slots_no_replacements',
            'fault':'retain_failed_records_exclude_confirmatory','exclusion':'predeclare objective integrity rules',
            'replacement':'none','deviation':'append event and retain original record'},
        'minimum_effect':.03,'target_power':.8,'status':'pilot','external_registration':None,
        'analysis_environment':'python-3.12 stdlib; synthetic test only'}


class StudyWorkflowTests(unittest.TestCase):
    def test_validated_plan_power_and_balanced_reproducible_allocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle=Path(tmp); apparatus=b'fixture apparatus manifest\n'
            (bundle/'apparatus_manifest.json').write_bytes(apparatus)
            plan=plan_fixture(hashlib.sha256(apparatus).hexdigest())
            digest=study.validate_plan(plan)
            self.assertEqual(len(digest),64)
            power=study.power_projection(plan)
            self.assertEqual(power['method'],'paired-direction-adjusted-normal-approximation-v1')
            self.assertGreaterEqual(power['estimated_power'],plan['target_power'])
            seed='a'*64; first=study.create_allocation(plan,seed); second=study.create_allocation(plan,seed)
            self.assertEqual(first,second)
            self.assertEqual(len(first['assignments']),4)
            for block in (1,2):
                pair=[a for a in first['assignments'] if a['block']==block]
                self.assertEqual({a['condition'] for a in pair},{'control','intention'})
                self.assertEqual(len({a['direction'] for a in pair}),1)
            self.assertEqual({a['direction'] for a in first['assignments']},{'high','low'})
            tampered=copy.deepcopy(first); tampered['assignments'][0]['condition']='intention'
            with self.assertRaisesRegex(ValueError,'recompute'):
                study.verify_allocation(plan,tampered)

    def test_hash_chained_append_only_attempt_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle=Path(tmp); (bundle/'apparatus_manifest.json').write_text('{}')
            plan=plan_fixture(hashlib.sha256(b'{}').hexdigest())
            allocation=study.create_allocation(plan,'b'*64)
            ledger=bundle/'ledger.ndjson'; study.initialize_ledger(ledger,plan,allocation)
            states,events,head=study.verify_ledger(ledger,allocation)
            self.assertEqual(len(states),4)
            self.assertEqual(head,max((e for slot_events in events.values() for e in slot_events),key=lambda e:e['seq'])['event_sha256'])
            with ledger.open('ab') as stream:
                study.append_hash_event(stream,4,'started','B0001-S1','started',{'assignment':{}},head)
            states,_,_=study.verify_ledger(ledger,allocation)
            self.assertEqual(states['B0001-S1'],'started')
            raw=ledger.read_bytes(); ledger.write_bytes(raw.replace(b'"started"',b'"failed!"',1))
            with self.assertRaisesRegex(ValueError,'hash mismatch'):
                study.verify_ledger(ledger,allocation)

    def test_duplicate_ledger_creation_refuses_existing_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle=Path(tmp); (bundle/'apparatus_manifest.json').write_text('{}')
            plan=plan_fixture(hashlib.sha256(b'{}').hexdigest()); allocation=study.create_allocation(plan,'c'*64)
            ledger=bundle/'ledger.ndjson'; study.initialize_ledger(ledger,plan,allocation)
            with self.assertRaises(FileExistsError): study.initialize_ledger(ledger,plan,allocation)

    def test_exact_block_randomization_test_and_effect_estimate(self):
        result=study.randomization_test([.1,.1], 'greater','d'*64)
        self.assertEqual(result['method'],'exact-paired-block-randomization-v1')
        self.assertEqual(result['permutations'],4)
        self.assertEqual(result['p_value'],.25)
        self.assertAlmostEqual(study.t_critical_975(1),12.706204736,places=8)
        self.assertAlmostEqual(study.t_critical_975(30),2.042272456,places=8)

    def test_synthetic_null_effect_and_failure_policy_simulation_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan=plan_fixture(hashlib.sha256(b'fixture').hexdigest())
            first=study.simulate_design(plan,100,'9'*64,missing_rate=.1,fault_rate=.05)
            second=study.simulate_design(plan,100,'9'*64,missing_rate=.1,fault_rate=.05)
            self.assertEqual(first,second)
            self.assertFalse(first['experimental_record'])
            self.assertIn('monte_carlo_se',first['monte_carlo']['null'])
            self.assertGreater(first['monte_carlo']['null']['rejected_by_prespecified_missing_fault_or_exclusion_policy'],0)

    def test_init_and_offline_bundle_verification_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); apparatus=root/'apparatus.json'; apparatus.write_text('{"synthetic":true}\n')
            plan=plan_fixture(hashlib.sha256(apparatus.read_bytes()).hexdigest())
            plan_path=root/'plan.json'; plan_path.write_text(json.dumps(plan))
            bundle=root/'bundle'; results=root/'verified-results.json'
            initialized=subprocess.run([sys.executable,str(MODULE),'init-bundle',str(plan_path),
                '--apparatus',str(apparatus),'--directory',str(bundle),'--seed','e'*64],capture_output=True,text=True)
            self.assertEqual(initialized.returncode,0,initialized.stderr)
            verified=subprocess.run([sys.executable,str(bundle/'source/analysis/src/study.py'),'verify-bundle',str(bundle),
                '--output',str(results)],capture_output=True,text=True)
            self.assertEqual(verified.returncode,0,verified.stderr)
            report=json.loads(results.read_text())
            self.assertEqual(report['verified_completed_slots'],0)
            self.assertEqual(report['attempt_accounting']['scheduled'],4)
            self.assertIsNone(report['analysis'])
            self.assertTrue((bundle/'source/analysis/src/analyze.py').is_file())
            self.assertTrue((bundle/'source/analysis/src/study.py').is_file())

    def test_failed_export_is_preserved_and_reported_without_complete_case_promotion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); apparatus=root/'apparatus.json'; apparatus.write_text('{"synthetic":true}\n')
            plan=plan_fixture(hashlib.sha256(apparatus.read_bytes()).hexdigest())
            plan_path=root/'plan.json'; plan_path.write_text(json.dumps(plan))
            bundle=root/'bundle'
            initialized=subprocess.run([sys.executable,str(MODULE),'init-bundle',str(plan_path),
                '--apparatus',str(apparatus),'--directory',str(bundle),'--seed','7'*64],capture_output=True,text=True)
            self.assertEqual(initialized.returncode,0,initialized.stderr)
            allocation=study.load_json(bundle/'allocation.json'); slot=allocation['assignments'][0]['slot_id']
            for command in ('started',):
                result=subprocess.run([sys.executable,str(MODULE),'record',str(bundle),'--slot',slot,
                    '--state',command],capture_output=True,text=True)
                self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([sys.executable,str(MODULE),'api-request',str(bundle),'--slot',slot],
                capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            broken=root/'faulted-export.ndjson'; broken.write_text('{"type":"header"}\n')
            result=subprocess.run([sys.executable,str(MODULE),'record',str(bundle),'--slot',slot,
                '--state','failed','--export',str(broken),'--note','synthetic malformed fixture retained'],
                capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            verified=study.verify_bundle(bundle)
            self.assertIsNone(verified['analysis'])
            self.assertEqual(verified['attempt_accounting']['failed'],1)
            self.assertEqual(verified['attempts'][slot]['state'],'failed')
            self.assertFalse(verified['attempts'][slot]['saved_export']['audit_valid'])
            self.assertTrue((bundle/'exports'/f'{slot}.ndjson').is_file())

    def test_complete_synthetic_bundle_recomputes_block_randomization(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); apparatus=root/'apparatus.json'; apparatus.write_text('{"synthetic":true}\n')
            plan=plan_fixture(hashlib.sha256(apparatus.read_bytes()).hexdigest())
            plan_path=root/'plan.json'; plan_path.write_text(json.dumps(plan))
            bundle=root/'bundle'
            subprocess.run([sys.executable,str(MODULE),'init-bundle',str(plan_path),
                '--apparatus',str(apparatus),'--directory',str(bundle),'--seed','f'*64],
                check=True,capture_output=True,text=True)
            plan_hash=study.validate_plan(plan); allocation=study.load_json(bundle/'allocation.json')
            commitment=study.verify_allocation(plan,allocation)
            health={'algorithm':'health-v1-lsb-window-1024-run-64-balance-384-640',
                'words':0,'ones':0,'run':0,'window_bits':0,'window_ones':0,
                'last_valid':False,'last_bit':False,'failed':False}
            for assignment in allocation['assignments']:
                slot=assignment['slot_id']; request_dir=bundle/'requests'; request_dir.mkdir(exist_ok=True)
                subprocess.run([sys.executable,str(MODULE),'record',str(bundle),'--slot',slot,'--state','started'],
                    check=True,capture_output=True,text=True)
                issued=subprocess.run([sys.executable,str(MODULE),'api-request',str(bundle),'--slot',slot],
                    capture_output=True,text=True)
                self.assertEqual(issued.returncode,0,issued.stderr)
                request=study.load_json(request_dir/(slot+'.json'))
                sequence=assignment['sequence']; start=1_000_000+sequence*60_000_000
                header={'type':'header','schema':2,'id':f'{sequence:016x}','firmware':'0.2.1','idf':'v6.1',
                    'source':'esp32s3-hwrng-rf-no-sleep',
                    'entropy_config':'Wi-Fi AP always active; WIFI_PS_NONE; no light sleep; 32-bit unmodified SDK RNG words (application output, not direct physical-noise measurements)',
                    'algorithm':'net-bits-v1-lsb-first','display_algorithm':'walk-render-v1',
                    'display_replay':'raw_bits_only; jitter-dependent LED events are not recorded',
                    'condition':assignment['condition'],'direction':assignment['direction'],'protocol':plan['protocol_id'],
                    'client_utc':'2026-12-08T00:00:00Z','clock':'monotonic microseconds; client UTC is unverified',
                    'planned_samples':32,'planned_attempts':None,'start_us':start,'initial_hue':180,'settings':plan['apparatus']['settings'],
                    'color_outcome':None,
                    'health_initial_state':dict(health),
                    'provenance':{'complete_at_acquisition':False,'synthetic_data':True,'source_commit':'0'*40,'sdk_commit':'1'*40,
                        'source_dirty':False,'firmware_image_sha256':'a'*64,'firmware_image_hash_chars':64,
                        'dependency_lock_sha256':'b'*64,'build_config_sha256':'c'*64,'device_id':'d'*64,
                        'boot_id':'1234abcd','physical_model':plan['apparatus']['board_model'],
                        'pcb_revision_observed':plan['apparatus']['pcb_revision'],
                        'raw_word_definition':'unmodified SDK RNG words returned by application; not direct physical-noise measurements'},
                    'study':{**request['study'],'status':'synthetic_test'},'color_mode_initial_state':None,
                    'walk_initial_state':{'target_hue':180,'rendered_hue':180,
                        'pending_net':0,'pending_samples':0,'window_id':0},
                    'walk_reset':{'reason':'trial_start','reset_count':sequence,'boot_id':'1234abcd'}}
                samples=[{'type':'sample','i':i,'attempt_i':i,'t_us':(i+1)*50000,'word':0xaaaaaaaa,
                    'late_us':0,'missed_slots':0,'healthy':True} for i in range(32)]
                consistent,health=study.analyze.replay_versioned_health(samples,health)
                self.assertTrue(consistent)
                health['algorithm']='health-v1-lsb-window-1024-run-64-balance-384-640'
                footer={'type':'footer','count':32,'ones':512,'reason':'completed','end_us':start+1_700_000,'attempts':32,
                    'rejected_reads':0,'missed_slots':0,'acquisition_fault':False,
                    'acquisition_recovered':False,'io_failed':False,'color_choices_scheduled':0,
                    'color_choices_recorded':0,'color_choices_missed':0,'color_hits':0,'color_outcome_status':'not_configured'}
                output=root/f'{slot}.ndjson'
                output.write_text(''.join(json.dumps(r)+'\n' for r in
                    [header,*samples,footer,{'type':'finalization','state':'committed','algorithm':'close-then-rename-v1'}]))
                completed=subprocess.run([sys.executable,str(MODULE),'record',str(bundle),'--slot',slot,
                    '--state','completed','--export',str(output),'--session-id',header['id']],
                    capture_output=True,text=True)
                self.assertEqual(completed.returncode,0,completed.stderr)
            result=study.verify_bundle(bundle)
            self.assertEqual(result['verified_completed_slots'],4)
            self.assertEqual(result['analysis']['method'],'paired-direction-adjusted-session-randomization-v1')
            self.assertEqual(result['analysis']['mean_intention_minus_control'],0)
            self.assertEqual(result['analysis']['randomization_test']['p_value'],1)
            self.assertTrue(result['synthetic_data'])
            self.assertIn('SYNTHETIC',result['analysis']['interpretation'])


if __name__=='__main__': unittest.main()
