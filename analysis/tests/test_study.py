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
        'color_outcome':None,
        'power_calculation':{'method':'paired-exact-randomization-monte-carlo-v1',
            'replicates':200,'seed':'8'*64,'missing_rate':0.0,'fault_rate':0.0,'exclusion_rate':0.0},
        'policies':{'stopping':'fixed_planned_sessions_no_outcome_stopping','missing_data':'retain_missing_slots_no_replacements',
            'fault':'retain_failed_records_exclude_confirmatory','exclusion':'predeclare objective integrity rules',
            'replacement':'none','deviation':'append event and retain original record'},
        'minimum_effect':.03,'target_power':.8,'status':'pilot','external_registration':None,
        'analysis_environment':'python-3.12 stdlib; synthetic test only'}


def color_plan_fixture(apparatus_hash):
    plan=plan_fixture(apparatus_hash)
    plan['primary_outcome']='fixed_eight_way_color_hit_fraction'
    plan['apparatus']['settings']['mode']=9
    plan['allocation']['blocking_factors']=['color_protocol']
    plan['allocation']['direction_levels']=['high']
    plan['analysis']['statistic']='paired_color_session_hit_fraction_difference'
    plan['color_outcome']={'schema':'fixed-eight-way-color-v1','blocks':2,
        'words_per_block':16,'target_index':7,'palette_version':'open-mind-lamp-palette-v1',
        'mapping':'word-low-3-bits-v1','sidedness':'greater',
        'choice_attempt_position':'first_attempt_per_block'}
    return plan


class StudyWorkflowTests(unittest.TestCase):
    def test_validated_plan_power_and_balanced_reproducible_allocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle=Path(tmp); apparatus=b'fixture apparatus manifest\n'
            (bundle/'apparatus_manifest.json').write_bytes(apparatus)
            plan=plan_fixture(hashlib.sha256(apparatus).hexdigest())
            digest=study.validate_plan(plan)
            self.assertEqual(len(digest),64)
            power=study.power_projection(plan)
            self.assertEqual(power['method'],'paired-exact-randomization-monte-carlo-v1')
            self.assertEqual(power['minimum_attainable_p_value_without_ties'],.25)
            self.assertFalse(power['resolution_allows_rejection'])
            self.assertFalse(power['confirmatory_power_gate_passed'])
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

    def test_four_pair_confirmatory_plan_is_rejected_by_exact_p_resolution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); apparatus=root/'apparatus.json'; apparatus.write_text('{"synthetic":true}\n')
            plan=plan_fixture(hashlib.sha256(apparatus.read_bytes()).hexdigest())
            plan['blocks']=4; plan['status']='confirmatory'; plan['external_registration']='synthetic-reference-not-a-real-registration'
            plan_path=root/'plan.json'; plan_path.write_text(json.dumps(plan))
            bundle=root/'bundle'
            projection=study.power_projection(plan)
            self.assertEqual(projection['minimum_attainable_p_value_without_ties'],1/16)
            self.assertEqual(projection['estimated_unconditional_power'],0)
            self.assertFalse(projection['confirmatory_power_gate_passed'])
            completed=subprocess.run([sys.executable,str(MODULE),'init-bundle',str(plan_path),
                '--apparatus',str(apparatus),'--directory',str(bundle),'--seed','1'*64],
                capture_output=True,text=True)
            self.assertNotEqual(completed.returncode,0)
            self.assertIn('exact resolution',completed.stderr)
            self.assertFalse(bundle.exists())

    def test_feasible_design_uses_versioned_exact_test_power_simulation(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan=plan_fixture(hashlib.sha256(b'synthetic power fixture').hexdigest())
            plan['blocks']=8; plan['power_calculation']['replicates']=500
            plan['power_calculation']['seed']='1'*64
            plan['status']='confirmatory'; plan['external_registration']='synthetic-reference-not-real'
            power=study.power_projection(plan)
            self.assertEqual(power['minimum_attainable_p_value_without_ties'],1/256)
            self.assertTrue(power['resolution_allows_rejection'])
            self.assertGreater(power['estimated_unconditional_power'],.8)
            self.assertGreater(power['power_wilson95'][0],.8)
            self.assertTrue(power['confirmatory_power_gate_passed'])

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

    def test_discrete_resolution_ties_and_sidedness_for_actual_test(self):
        four=study.randomization_test([1,1,1,1],'greater','a'*64)
        self.assertEqual(four['permutations'],16)
        self.assertEqual(four['p_value'],1/16)
        self.assertGreater(four['p_value'],.05)
        two_sided=study.randomization_test([1,1,1,1],'two-sided','a'*64)
        self.assertEqual(two_sided['p_value'],2/16)
        tied=study.randomization_test([0,0,0,0],'greater','a'*64)
        self.assertEqual(tied['p_value'],1.0)
        less=study.randomization_test([-1,-1,-1,-1],'less','a'*64)
        self.assertEqual(less['p_value'],1/16)

    def test_synthetic_null_effect_and_failure_policy_simulation_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan=plan_fixture(hashlib.sha256(b'fixture').hexdigest())
            first=study.simulate_design(plan,100,'9'*64,missing_rate=.1,fault_rate=.05)
            second=study.simulate_design(plan,100,'9'*64,missing_rate=.1,fault_rate=.05)
            self.assertEqual(first,second)
            self.assertFalse(first['experimental_record'])
            self.assertIn('conditional_monte_carlo_se',first['monte_carlo']['null'])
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

    def test_api_request_retry_preserves_bytes_timestamp_hash_and_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); apparatus=root/'apparatus.json'; apparatus.write_text('{"synthetic":true}\n')
            plan=plan_fixture(hashlib.sha256(apparatus.read_bytes()).hexdigest())
            plan_path=root/'plan.json'; plan_path.write_text(json.dumps(plan)); bundle=root/'bundle'
            subprocess.run([sys.executable,str(MODULE),'init-bundle',str(plan_path),
                '--apparatus',str(apparatus),'--directory',str(bundle),'--seed','2'*64],
                check=True,capture_output=True,text=True)
            allocation=study.load_json(bundle/'allocation.json'); slot=allocation['assignments'][0]['slot_id']
            subprocess.run([sys.executable,str(MODULE),'record',str(bundle),'--slot',slot,
                '--state','started'],check=True,capture_output=True,text=True)
            request_path=bundle/'requests'/(slot+'.json')
            ledger_path=bundle/'ledger.ndjson'; ledger_before_issue=ledger_path.read_bytes()
            first=subprocess.run([sys.executable,str(MODULE),'api-request',str(bundle),'--slot',slot],
                capture_output=True,text=True)
            self.assertEqual(first.returncode,0,first.stderr)
            original_bytes=request_path.read_bytes(); original_request=json.loads(original_bytes)
            self.assertTrue(original_bytes.endswith(b'\n'))
            # Simulate a crash after exclusive request-file creation but before
            # appending request_issued. The retry must recover without rewriting it.
            ledger_path.write_bytes(ledger_before_issue)
            recovered=subprocess.run([sys.executable,str(MODULE),'api-request',str(bundle),'--slot',slot],
                capture_output=True,text=True)
            self.assertEqual(recovered.returncode,0,recovered.stderr)
            self.assertFalse(json.loads(recovered.stdout)['already_issued'])
            self.assertEqual(request_path.read_bytes(),original_bytes)
            issued_ledger=ledger_path.read_bytes()
            events=study.verify_ledger(ledger_path,allocation)[1][slot]
            request_events=[event for event in events if event['event']=='request_issued']
            self.assertEqual(len(request_events),1)
            digest=hashlib.sha256(original_bytes).hexdigest()
            self.assertEqual(request_events[0]['details']['request_sha256'],digest)
            self.assertEqual(request_events[0]['details']['request_file'],f'requests/{slot}.json')
            repeated=subprocess.run([sys.executable,str(MODULE),'api-request',str(bundle),'--slot',slot],
                capture_output=True,text=True)
            self.assertEqual(repeated.returncode,0,repeated.stderr)
            self.assertTrue(json.loads(repeated.stdout)['already_issued'])
            self.assertEqual(request_path.read_bytes(),original_bytes)
            self.assertEqual(ledger_path.read_bytes(),issued_ledger)
            self.assertEqual(json.loads(request_path.read_bytes())['client_utc'],original_request['client_utc'])

            changed_timestamp=dict(original_request); changed_timestamp['client_utc']='2030-01-01T00:00:00Z'
            changed_timestamp_bytes=(json.dumps(changed_timestamp,indent=2)+'\n').encode()
            request_path.write_bytes(changed_timestamp_bytes)
            rejected=subprocess.run([sys.executable,str(MODULE),'api-request',str(bundle),'--slot',slot],
                capture_output=True,text=True)
            self.assertNotEqual(rejected.returncode,0)
            self.assertIn('request hash',rejected.stderr)
            self.assertEqual(request_path.read_bytes(),changed_timestamp_bytes)
            self.assertEqual(ledger_path.read_bytes(),issued_ledger)

            tampered=dict(original_request); tampered['protocol']='changed'
            tampered_bytes=(json.dumps(tampered,indent=2)+'\n').encode()
            request_path.write_bytes(tampered_bytes)
            rejected=subprocess.run([sys.executable,str(MODULE),'api-request',str(bundle),'--slot',slot],
                capture_output=True,text=True)
            self.assertNotEqual(rejected.returncode,0)
            self.assertIn('conflicts with allocation',rejected.stderr)
            self.assertEqual(request_path.read_bytes(),tampered_bytes)
            self.assertEqual(ledger_path.read_bytes(),issued_ledger)

            request_path.write_bytes(original_bytes)
            changed_allocation=study.load_json(bundle/'allocation.json')
            changed_allocation['assignments'][0]['direction']='low' if allocation['assignments'][0]['direction']=='high' else 'high'
            (bundle/'allocation.json').write_text(json.dumps(changed_allocation)+'\n')
            rejected=subprocess.run([sys.executable,str(MODULE),'api-request',str(bundle),'--slot',slot],
                capture_output=True,text=True)
            self.assertNotEqual(rejected.returncode,0)
            self.assertEqual(request_path.read_bytes(),original_bytes)
            self.assertEqual(ledger_path.read_bytes(),issued_ledger)

            (bundle/'allocation.json').write_text(json.dumps(allocation)+'\n')
            request_path.unlink()
            rejected=subprocess.run([sys.executable,str(MODULE),'api-request',str(bundle),'--slot',slot],
                capture_output=True,text=True)
            self.assertNotEqual(rejected.returncode,0)
            self.assertIn('exact file is missing',rejected.stderr)
            self.assertFalse(request_path.exists())
            self.assertEqual(ledger_path.read_bytes(),issued_ledger)

    def test_unstarted_missing_and_aborted_slots_verify_without_invented_starts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); apparatus=root/'apparatus.json'; apparatus.write_text('{"synthetic":true}\n')
            plan=plan_fixture(hashlib.sha256(apparatus.read_bytes()).hexdigest())
            plan_path=root/'plan.json'; plan_path.write_text(json.dumps(plan)); bundle=root/'bundle'
            initialized=subprocess.run([sys.executable,str(MODULE),'init-bundle',str(plan_path),
                '--apparatus',str(apparatus),'--directory',str(bundle),'--seed','6'*64],
                capture_output=True,text=True)
            self.assertEqual(initialized.returncode,0,initialized.stderr)
            allocation=study.load_json(bundle/'allocation.json')
            missing=allocation['assignments'][0]['slot_id']; aborted=allocation['assignments'][1]['slot_id']
            for slot,state in ((missing,'missing'),(aborted,'aborted')):
                command=subprocess.run([sys.executable,str(MODULE),'record',str(bundle),
                    '--slot',slot,'--state',state,'--note','scheduled but never started'],
                    capture_output=True,text=True)
                self.assertEqual(command.returncode,0,command.stderr)
            verified=study.verify_bundle(bundle)
            self.assertEqual(verified['attempt_accounting']['missing'],1)
            self.assertEqual(verified['attempt_accounting']['aborted'],1)
            self.assertEqual(verified['attempts'][missing]['events'],['scheduled','missing'])
            self.assertEqual(verified['attempts'][aborted]['events'],['scheduled','aborted'])
            self.assertIsNone(verified['analysis'])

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
                        'source_dirty':False,'firmware_elf_sha256':'a'*64,'firmware_elf_hash_chars':64,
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
                partial_footer={'type':'footer','count':1,'ones':16,'reason':'user_stopped',
                    'end_us':start+100000,'attempts':1,'rejected_reads':0,'missed_slots':0,
                    'acquisition_fault':False,'acquisition_recovered':False,'io_failed':False,
                    'color_choices_scheduled':0,'color_choices_recorded':0,'color_choices_missed':0,
                    'color_hits':0,'color_outcome_status':'not_configured'}
                partial=root/f'{slot}-stopped.ndjson'
                partial_records=(header,samples[0],partial_footer,
                    {'type':'finalization','state':'committed','algorithm':'close-then-rename-v1'})
                partial.write_text(''.join(json.dumps(r)+'\n' for r in partial_records))
                rejected=subprocess.run([sys.executable,str(MODULE),'record',str(bundle),'--slot',slot,
                    '--state','completed','--export',str(partial),'--session-id',header['id']],
                    capture_output=True,text=True)
                self.assertNotEqual(rejected.returncode,0)
                self.assertIn('fixed planned word/attempt budget',rejected.stderr)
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

    def test_locked_color_requests_and_paired_color_analysis_recompute_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); apparatus=root/'apparatus.json'; apparatus.write_text('{"synthetic":true}\n')
            plan=color_plan_fixture(hashlib.sha256(apparatus.read_bytes()).hexdigest())
            plan_path=root/'plan.json'; plan_path.write_text(json.dumps(plan)); bundle=root/'bundle'
            initialized=subprocess.run([sys.executable,str(MODULE),'init-bundle',str(plan_path),
                '--apparatus',str(apparatus),'--directory',str(bundle),'--seed','4'*64],
                capture_output=True,text=True)
            self.assertEqual(initialized.returncode,0,initialized.stderr)
            plan_hash=study.validate_plan(plan); allocation=study.load_json(bundle/'allocation.json')
            commitment=study.verify_allocation(plan,allocation)
            health={'algorithm':'health-v1-lsb-window-1024-run-64-balance-384-640',
                'words':0,'ones':0,'run':0,'window_bits':0,'window_ones':0,
                'last_valid':False,'last_bit':False,'failed':False}
            for assignment in allocation['assignments']:
                slot=assignment['slot_id']
                subprocess.run([sys.executable,str(MODULE),'record',str(bundle),'--slot',slot,'--state','started'],
                    check=True,capture_output=True,text=True)
                issued=subprocess.run([sys.executable,str(MODULE),'api-request',str(bundle),'--slot',slot],
                    capture_output=True,text=True)
                self.assertEqual(issued.returncode,0,issued.stderr)
                request=study.load_json(bundle/'requests'/(slot+'.json'))
                self.assertEqual(request['color_outcome']['blocks'],2)
                self.assertEqual(request['color_outcome']['words_per_block'],16)
                sequence=assignment['sequence']; start=1_000_000+sequence*60_000_000
                header={'type':'header','schema':2,'id':f'{sequence:016x}','firmware':'0.2.1','idf':'v6.1',
                    'source':'esp32s3-hwrng-rf-no-sleep',
                    'entropy_config':'Wi-Fi AP always active; WIFI_PS_NONE; no light sleep; 32-bit unmodified SDK RNG words (application output, not direct physical-noise measurements)',
                    'algorithm':'net-bits-v1-lsb-first','display_algorithm':'color-modes-v1',
                    'display_replay':'fixed_color_choices_and_raw_bits; complete LED rendering trace not recorded',
                    'condition':assignment['condition'],'direction':'high','protocol':plan['protocol_id'],
                    'client_utc':'2026-12-08T00:00:00Z','clock':'monotonic microseconds; client UTC is unverified',
                    'planned_samples':32,'planned_attempts':32,'start_us':start,'initial_hue':180,
                    'settings':plan['apparatus']['settings'],'color_outcome':{
                        **request['color_outcome'],'choice_attempt_position':'first_attempt_per_block'},
                    'color_mode_initial_state':{'mode':9,'palette_version':'open-mind-lamp-palette-v1',
                        'state':'await_fixed_scored_choice','palette_index':None,'saturation':0,'level':0,
                        'words_in_step':0,'pending_net':0},
                    'health_initial_state':dict(health),
                    'provenance':{'complete_at_acquisition':False,'synthetic_data':True,
                        'source_commit':'0'*40,'sdk_commit':'1'*40,'source_dirty':False,
                        'firmware_elf_sha256':'a'*64,'firmware_elf_hash_chars':64,
                        'dependency_lock_sha256':'b'*64,'build_config_sha256':'c'*64,'device_id':'d'*64,
                        'boot_id':'1234abcd','physical_model':plan['apparatus']['board_model'],
                        'pcb_revision_observed':plan['apparatus']['pcb_revision'],
                        'raw_word_definition':'unmodified SDK RNG words returned by application; not direct physical-noise measurements'},
                    'study':{**request['study'],'status':'synthetic_test'},
                    'walk_initial_state':{'target_hue':180,'rendered_hue':180,'pending_net':0,
                        'pending_samples':0,'window_id':0},
                    'walk_reset':{'reason':'trial_start','reset_count':sequence,'boot_id':'1234abcd'}}
                stream=[]; choices=[]; event_seq=0; words=[]
                for attempt in range(32):
                    word=(0xffffffff if assignment['condition']=='intention' and attempt%16==0 else 0xaaaaaaaa)
                    words.append(word)
                    if attempt%16==0:
                        index=word&7; hit=index==plan['color_outcome']['target_index']
                        choice={'type':'color_choice','seq':event_seq,'block':attempt//16,
                            'attempt_i':attempt,'t_us':(attempt+1)*50000,'status':'recorded',
                            'color_index':index,'hit':hit,'reason':None}
                        choices.append(choice); stream.append(choice)
                        event_seq+=1
                    stream.append({'type':'sample','i':attempt,'attempt_i':attempt,
                        't_us':(attempt+1)*50000,'word':word,'late_us':0,'missed_slots':0,'healthy':True})
                sample_records=[r for r in stream if r['type']=='sample']
                consistent,health=study.analyze.replay_versioned_health(sample_records,health)
                self.assertTrue(consistent)
                health['algorithm']='health-v1-lsb-window-1024-run-64-balance-384-640'
                records=[header,*stream,
                    {'type':'footer','count':32,'ones':sum(w.bit_count() for w in words),
                     'reason':'completed','end_us':start+1_800_000,'attempts':32,
                     'rejected_reads':0,'missed_slots':0,'acquisition_fault':False,
                     'acquisition_recovered':False,'io_failed':False,
                     'color_choices_scheduled':2,'color_choices_recorded':2,
                     'color_choices_missed':0,
                     'color_hits':2 if assignment['condition']=='intention' else 0,
                     'color_outcome_status':'scheduled_attempt_budget_reached'},
                    {'type':'finalization','state':'committed','algorithm':'close-then-rename-v1'}]
                export=root/(slot+'.ndjson')
                export.write_text(''.join(json.dumps(item)+'\n' for item in records))
                completed=subprocess.run([sys.executable,str(MODULE),'record',str(bundle),'--slot',slot,
                    '--state','completed','--export',str(export),'--session-id',header['id']],
                    capture_output=True,text=True)
                self.assertEqual(completed.returncode,0,completed.stderr)
            result=study.verify_bundle(bundle)
            self.assertTrue(result['synthetic_data'])
            self.assertEqual(result['status'],'pilot')
            self.assertTrue(result['study_bundle_verified'])
            self.assertFalse(result['inferentially_eligible'])
            self.assertEqual(result['inferential_eligibility_reason'],'synthetic_fixture_data')
            self.assertEqual(result['analysis']['method'],'paired-color-hit-fraction-randomization-v1')
            self.assertEqual(result['analysis']['mean_intention_minus_control'],1.0)
            self.assertEqual(result['analysis']['randomization_test']['p_value'],.25)
            self.assertIn('SYNTHETIC',result['analysis']['interpretation'])
            self.assertTrue(all(item['color_outcome']['hits']>=0
                                for item in result['session_accounting'].values()))


if __name__=='__main__': unittest.main()
