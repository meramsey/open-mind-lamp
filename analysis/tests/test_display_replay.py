import copy
import importlib.util
import json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import subprocess
import tempfile
import threading
from urllib.parse import parse_qs,urlparse
import unittest

MODULE=Path(__file__).resolve().parents[1]/'src/replay_display_trace.py'
spec=importlib.util.spec_from_file_location('display_replay',MODULE)
display=importlib.util.module_from_spec(spec); spec.loader.exec_module(display)
COLLECTOR_PATH=Path(__file__).resolve().parents[2]/'tools/collect_trace.py'
collector_spec=importlib.util.spec_from_file_location('collect_trace',COLLECTOR_PATH)
collector=importlib.util.module_from_spec(collector_spec); collector_spec.loader.exec_module(collector)


class DisplayReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build=Path(__file__).resolve().parents[2]/'.tools/host-tests'
        if not (build/'display_modes_fixture').exists():
            repository=Path(__file__).resolve().parents[2]
            subprocess.run(['cmake','-S',str(repository/'firmware/test'),'-B',str(build),
                '-DCMAKE_BUILD_TYPE=Debug'],check=True)
            subprocess.run(['cmake','--build',str(build),'--target','display_modes_fixture'],check=True)
        cls.document=json.loads(subprocess.check_output([str(build/'pipeline_fixture')],text=True))
        cls.mode_documents=[json.loads(line) for line in
            subprocess.check_output([str(build/'display_modes_fixture')],text=True).splitlines()]

    def collector_records_from_production_snapshots(self):
        snapshots=self.document['snapshots']
        records=[{'type':'collector_header','schema':1,'experimental_record':False,
                  'poll_interval_seconds':.2,'bounded_ram_events':64}]
        first={key:value for key,value in snapshots[0].items() if key!='events'}
        records.append({'type':'collector_checkpoint','metadata':first})
        cursor=first['latest_seq']
        for snapshot in snapshots[1:]:
            metadata={key:value for key,value in snapshot.items() if key!='events'}
            records.append({'type':'snapshot','metadata':metadata})
            for event in snapshot['events']:
                if event['seq']<=cursor:
                    records.append({'type':'collector_duplicate_ignored','seq':event['seq'],'after_seq':cursor})
                else:
                    records.append({'type':'event','event':event}); cursor=event['seq']
                    if event['seq']==6:
                        records.append({'type':'collector_duplicate_ignored','seq':6,'after_seq':cursor})
        records.append({'type':'collector_end','after_seq':cursor,'gaps':0,'disconnects':0,
                        'checkpointed':True,'complete_sequence':True})
        # The actual append-only NDJSON serializer used by the network collector.
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'collector.ndjson'
            with output.open('w',encoding='utf-8') as handle:
                for record in records: collector.write_record(handle,record)
            return [json.loads(line) for line in output.read_text().splitlines()]

    def test_collector_replay_reconciles_declared_snapshot_and_end_cursors(self):
        complete=self.collector_records_from_production_snapshots()
        result=display.verify_collector(complete,allow_test=True)
        self.assertTrue(result['complete_sequence'])
        self.assertEqual(result['segments'][0]['last_event_sequence'],17)
        self.assertEqual(result['segments'][0]['events_replayed'],12)

        missing_last=copy.deepcopy(complete)
        missing_last.remove(next(r for r in missing_last if r['type']=='event' and r['event']['seq']==17))
        with self.assertRaisesRegex(ValueError,'snapshot declares sequence 17'):
            display.verify_collector(missing_last,allow_test=True)

        missing_all=copy.deepcopy(complete)
        missing_all=[r for r in missing_all if r['type'] not in ('event','collector_duplicate_ignored')]
        with self.assertRaisesRegex(ValueError,'snapshot declares sequence 9'):
            display.verify_collector(missing_all,allow_test=True)

        after_end=copy.deepcopy(complete)
        after_end.append({'type':'collector_disconnect','after_seq':17})
        with self.assertRaisesRegex(ValueError,'after collector_end'):
            display.verify_collector(after_end,allow_test=True)
        contradictory_end=copy.deepcopy(complete)
        contradictory_end[-1]['disconnects']=1
        with self.assertRaisesRegex(ValueError,'summary contradicts'):
            display.verify_collector(contradictory_end,allow_test=True)
        duplicate_end=copy.deepcopy(complete)
        duplicate_end.append(copy.deepcopy(complete[-1]))
        with self.assertRaisesRegex(ValueError,'after collector_end'):
            display.verify_collector(duplicate_end,allow_test=True)

        contradictory=copy.deepcopy(complete)
        contradictory[-1]['after_seq']=18
        with self.assertRaisesRegex(ValueError,'declares 18'):
            display.verify_collector(contradictory,allow_test=True)

    def test_legitimate_checkpoint_snapshot_with_no_new_events_is_complete(self):
        snapshot=self.document['snapshots'][-1]
        metadata={key:value for key,value in snapshot.items() if key!='events'}
        records=[{'type':'collector_header','schema':1,'experimental_record':False},
            {'type':'collector_checkpoint','metadata':metadata},
            {'type':'snapshot','metadata':metadata},
            {'type':'collector_end','after_seq':snapshot['latest_seq'],'gaps':0,
             'disconnects':0,'checkpointed':True,'complete_sequence':True}]
        result=display.verify_collector(records,allow_test=True)
        self.assertTrue(result['complete_sequence'])
        self.assertEqual(result['segments'][0]['events_replayed'],0)
        self.assertEqual(result['final_sequence'],snapshot['latest_seq'])

    def test_collector_boot_boundary_starts_a_new_verified_segment(self):
        snapshots=self.document['snapshots']
        first={key:value for key,value in snapshots[0].items() if key!='events'}
        second={key:value for key,value in snapshots[1].items() if key!='events'}
        next_boot={key:value for key,value in snapshots[-1].items() if key!='events'}
        previous=(first['device_id'],first['boot_id'])
        current=(previous[0]+'-reboot',previous[1]+1)
        next_boot['device_id'],next_boot['boot_id']=current
        records=[{'type':'collector_header','schema':1,'experimental_record':False},
            {'type':'collector_checkpoint','metadata':first},
            {'type':'snapshot','metadata':second}]
        cursor=first['latest_seq']
        for event in snapshots[1]['events']:
            if event['seq']>cursor:
                records.append({'type':'event','event':event}); cursor=event['seq']
        self.assertEqual(cursor,second['latest_seq'])
        records.extend([
            {'type':'collector_boot_boundary','previous_device_boot':list(previous),
             'new_device_boot':list(current),'after_seq':cursor},
            {'type':'collector_checkpoint','metadata':next_boot},
            {'type':'collector_end','after_seq':next_boot['latest_seq'],'gaps':0,
             'disconnects':0,'checkpointed':True,'complete_sequence':True}])
        result=display.verify_collector(records,allow_test=True)
        self.assertEqual(result['boot_boundaries'],1)
        self.assertEqual(len(result['segments']),2)
        self.assertEqual(result['segments'][0]['last_event_sequence'],second['latest_seq'])
        self.assertEqual(result['segments'][1]['events_replayed'],0)

    def test_actual_cpp_trace_serializer_replays_raw_commits_and_frames(self):
        with self.assertRaisesRegex(ValueError,'not genuine supported hardware'):
            display.verify_snapshots(self.document['snapshots'])
        result=display.verify_snapshots(self.document['snapshots'],allow_test=True)
        self.assertTrue(result['synthetic_data'])
        self.assertEqual(result['segments'][0]['accepted_words'],8)
        self.assertEqual(result['segments'][0]['walk_commits'],4)
        self.assertEqual(result['segments'][0]['rendered_frames'],4)
        self.assertTrue(result['display_output_known'])

    def test_command_and_window_tampering_are_detected(self):
        bad=copy.deepcopy(self.document['snapshots'])
        frame=next(e for s in bad for e in s['events'] if e['kind']=='frame')
        frame['frame']['commanded_rgb'][0]^=1
        with self.assertRaisesRegex(ValueError,'commanded_rgb'):
            display.verify_snapshots(bad,allow_test=True)
        bad=copy.deepcopy(self.document['snapshots'])
        commit=next(e for s in bad for e in s['events'] if e['kind']=='commit')
        commit['net']+=1
        with self.assertRaisesRegex(ValueError,'window membership'):
            display.verify_snapshots(bad,allow_test=True)

    def test_sequence_gap_is_rejected(self):
        bad=copy.deepcopy(self.document['snapshots'])
        bad[1]['events'].pop(0)
        with self.assertRaisesRegex(ValueError,'sequence gap'):
            display.verify_snapshots(bad,allow_test=True)

    def test_transmission_failure_is_preserved_as_unknown_display_output(self):
        changed=copy.deepcopy(self.document['snapshots'])
        frame_events=[e for snap in changed for e in snap['events'] if e['kind']=='frame']
        frame_events[0]['transmission_success']=False
        frame_events[0]['frame_id']=0
        for event in frame_events[1:]: event['frame_id']-=1
        result=display.verify_snapshots(changed,allow_test=True)
        self.assertFalse(result['display_output_known'])
        self.assertEqual(result['segments'][0]['failed_transmissions'],1)

    def test_fixed_color_palette_selection_replays_into_the_actual_commanded_frame(self):
        color_document=next(doc for doc in self.mode_documents
                            if doc['settings']['mode']==9)
        result=display.verify_snapshots([color_document],allow_test=True)
        self.assertTrue(result['synthetic_data'])
        self.assertEqual(result['segments'][0]['rendered_frames'],5)
        frames=[event for event in color_document['events'] if event['kind']=='frame']
        self.assertTrue(any(frame['frame']['mode_id']==9 and frame['palette_state']['index']==7
                            and frame['frame']['logical_hue']==315 for frame in frames))

    def test_all_decorative_palette_modes_replay_from_production_dispatch(self):
        expected={7:315,8:315,9:315}
        for document in self.mode_documents:
            mode=document['settings']['mode']
            with self.subTest(mode=mode):
                replay=display.verify_snapshots([document],allow_test=True)
                self.assertEqual(replay['segments'][0]['rendered_frames'],5)
                frames=[e for e in document['events'] if e['kind']=='frame']
                self.assertTrue(all(e['frame']['mode_id']==mode for e in frames))
                self.assertEqual(frames[-1]['frame']['logical_hue'],expected[mode])

    def test_read_only_collector_starts_at_atomic_checkpoint_and_logs_ring_gaps(self):
        initial=copy.deepcopy(self.document['snapshots'][-1])
        initial['events']=[]
        state={'snapshot':initial,'gap_snapshot':None,'gap':False,'responses':0,'queries':[],
               'failures_remaining':1}
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                state['queries'].append(parse_qs(urlparse(self.path).query).get('after',[''])[0])
                if state['failures_remaining']:
                    state['failures_remaining']-=1
                    self.send_response(503); self.end_headers(); return
                self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers()
                state['responses']+=1
                snapshot=state['gap_snapshot'] if state['gap'] and state['responses']>1 else state['snapshot']
                self.wfile.write(json.dumps(snapshot).encode())
            def log_message(self,*args): pass
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                output=Path(tmp)/'trace.ndjson'
                summary=collector.capture(f'http://127.0.0.1:{server.server_port}','a'*64,
                    output,.14,.05,1)
                records=[json.loads(line) for line in output.read_text().splitlines()]
                verified=display.verify_collector(records,allow_test=True)
                self.assertTrue(summary['complete_sequence'])
                self.assertEqual(summary['disconnects'],1)
                self.assertTrue(verified['synthetic_data'])
                self.assertEqual(state['queries'][0],str(2**64-1))
                self.assertTrue(any(r['type']=='collector_reconnect' for r in records))
                self.assertNotIn('a'*64,output.read_text())
            state['gap']=True; state['responses']=0; state['failures_remaining']=0
            state['gap_snapshot']=copy.deepcopy(initial)
            state['gap_snapshot'].update(oldest_seq=20,latest_seq=20,reset_seq=1,
                events=[{'kind':'frame','seq':20,'at_us':100,'frame_id':1}])
            with tempfile.TemporaryDirectory() as tmp:
                output=Path(tmp)/'gap.ndjson'
                summary=collector.capture(f'http://127.0.0.1:{server.server_port}','b'*64,
                    output,.16,.05,0)
                self.assertGreater(summary['gaps'],0)
                records=[json.loads(line) for line in output.read_text().splitlines()]
                self.assertTrue(any(record['type']=='collector_gap' for record in records))
                with self.assertRaisesRegex(ValueError,'dropped device events'):
                    display.verify_collector(records,allow_test=True)
        finally:
            server.shutdown(); server.server_close(); thread.join(timeout=2)


if __name__=='__main__': unittest.main()
