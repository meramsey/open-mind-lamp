#!/usr/bin/env python3
"""Independently replay a collected schema-2 RNG, walk, palette, frame and RMT trace.

Trace gaps fail closed. A command is not evidence that a pixel emitted that color;
failed RMT transmissions and missing optical measurements remain explicit.
"""
import argparse
import json
import math
import os
from pathlib import Path
import sys
try:
    import palette_dynamics
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import palette_dynamics

PALETTE_V1=(0.0,28.0,55.0,120.0,180.0,240.0,275.0,315.0)
HEALTH_ALGORITHM='health-v1-lsb-window-1024-run-64-balance-384-640'
TRACE_CONTRACT='raw-attempts-commits-and-transmitted-frames-v1'
OUTPUT_CONTRACT='raw-attempts-commits-and-output-layers-v2'


def require(ok,message):
    if not ok: raise ValueError(message)


def close(a,b,tol=1e-7):
    return math.isfinite(a) and math.isfinite(b) and abs(a-b)<=tol


def wrap(hue): return hue%360.0


def palette_reset(mode, settings=None):
    state={'mode':mode,'index':-1,'level':0,'words':0,'net':0,
           'target':0.0,'rendered':0.0,'saturation':0.0}
    if settings and 'palette_window_words' in settings:
        state.update(dynamics=palette_dynamics.initial(), target_saturation=0.0,
                     protocol=palette_dynamics.validate(settings))
    return state


def check_palette_state(state,record):
    if 'dynamics' in state:
        require(record.get('algorithm')==palette_dynamics.ALGORITHM,
                'unsupported palette algorithm')
        require(record.get('dynamics')==state['dynamics'],'palette dynamics differs from replay')
        require(close(record['target_saturation'],state['target_saturation']),
                'palette saturation target differs from replay')
    fields=(('index','index'),('level','level'),('words_in_step','words'),
            ('pending_net','net'),('target_hue','target'),('rendered_hue','rendered'),
            ('saturation','saturation'))
    for recorded,internal in fields:
        value=record[recorded]
        if isinstance(value,float) or isinstance(state[internal],float):
            require(close(value,state[internal]),f'palette {recorded} differs from replay')
        else: require(value==state[internal],f'palette {recorded} differs from replay')


def palette_sample(state,word,reason=''):
    mode=state['mode']
    if mode in (7,8) and 'dynamics' in state:
        d=state['dynamics']
        palette_dynamics.sample(d,word,mode,state['protocol'])
        state.update(index=d['index'],level=d['stage'],words=d['words'],net=d['net'])
        if d['index']>=0: state['target']=PALETTE_V1[d['index']]
        state['target_saturation']=0 if d['index']<0 else .25*d['stage'] if mode==7 else 1.0
        return
    if reason=='fixed_color_scored_word':
        require(mode==9,'fixed color scored-word disposition outside Color Outcome mode')
        index=word&7
        state.update(index=index,target=PALETTE_V1[index],rendered=state['rendered'],
                     level=1,words=0,net=0,saturation=.25)
        return
    if mode not in (7,8,9): return
    if state['index']<0:
        if mode==9: return
        index=word&7
        state.update(index=index,target=PALETTE_V1[index],level=1 if mode==7 else 0,
                     words=1 if mode==7 else 0,net=0,saturation=.25 if mode==7 else 1.0)
        return
    if mode in (7,9):
        state['words']+=1
        if state['words']==16:
            state['words']=0
            if state['level']<4:
                state['level']+=1; state['saturation']=.25*state['level']
            else:
                state.update(index=-1,level=0,target=0.0,saturation=0.0)
        return
    state['net']+=2*word.bit_count()-32
    state['words']+=1
    if state['words']==16:
        state['words']=0
        if state['net']>0: state['index']=(state['index']+1)%8
        elif state['net']<0: state['index']=(state['index']+7)%8
        state['net']=0; state['target']=PALETTE_V1[state['index']]


def hsv_channels(hue,saturation):
    sector=(wrap(hue)/60.0); chroma=saturation
    x=chroma*(1-abs(sector%2-1)); m=1-chroma
    values=((chroma,x,0),(x,chroma,0),(0,chroma,x),(0,x,chroma),(x,0,chroma),(chroma,0,x))
    return tuple(component+m for component in values[int(sector)])


def rounded(value): return int(math.floor(value+.5))


def command_rgb(hue,saturation,brightness,settings):
    channels=hsv_channels(hue,saturation)
    gains=(settings['gain_red'],settings['gain_green'],settings['gain_blue'])
    return [rounded(min(32.0,max(0.0,(channel**2.2)*min(.125,max(0.0,brightness))*gain*255)))
            for channel,gain in zip(channels,gains)]


def color_frame_expected(settings,palette,walk_render,event):
    mode=settings['mode']; active=event['experiment_active']
    if mode in (0,4): hue=settings['starting_hue']
    elif mode==6: hue=120.0 if active else 220.0
    elif mode in (7,8,9): hue=palette['rendered']
    else: hue=walk_render['after']
    saturation=settings['saturation']
    if mode in (7,8,9): saturation*=palette['saturation']
    brightness=settings['brightness'] if settings['enabled'] else 0.0
    if mode==2: brightness*=.55+.45*math.sin(event['frame']['color_seconds']*1.2566370614)
    rgb=command_rgb(hue,saturation,brightness,settings)
    logical=[rounded(channel*255) for channel in hsv_channels(hue,saturation)]
    if mode==3: mask=(1<<settings['pixel']) if settings['enabled'] else 0
    elif mode==5: mask=((event['activity_word']<<32)|event['activity_word']) if settings['enabled'] else 0
    else: mask=(1<<64)-1 if settings['enabled'] else 0
    if not mask or not any(rgb): mask=0; rgb=[0,0,0]
    wire=rgb if settings['rgb_order'] else [rgb[1],rgb[0],rgb[2]]
    return {'mode_id':mode,'walk_hue':(0.0 if mode==4 and event['frame'].get('calibration_run',0)>0 else
        palette['rendered'] if mode in (7,8,9) else walk_render['after']),
        'logical_hue':wrap(hue),'saturation':saturation,'brightness':brightness,
        'logical_rgb':logical,'commanded_rgb':rgb,'wire_bytes':wire,
        'lit_mask':f'{mask:016x}','lit_pixels':mask.bit_count(),
        'rgb_order':settings['rgb_order'],'channel_order':'RGB' if settings['rgb_order'] else 'GRB'}


def verify_checkpoint_frame(checkpoint):
    frame=checkpoint['last_transmitted_frame']
    if not frame['valid']: return False
    settings=checkpoint['settings']; mode=frame['mode']; hue=frame['logical_hue']; sat=frame['saturation']
    rgb_order=frame['channel_order']=='RGB'
    gains=(1,1,1) if mode==4 and frame.get('calibration_run',0)>0 else (settings['gain_red'],settings['gain_green'],settings['gain_blue'])
    channels=hsv_channels(hue,sat)
    logical=[rounded(channel*255) for channel in channels]
    commanded=[rounded(min(32,max(0,channel**2.2*min(.125,max(0,frame['brightness']))*gain*255)))
        for channel,gain in zip(channels,gains)]
    mask=int(frame['lit_mask'],16)
    if not frame['lit_pixels'] or not any(commanded): mask=0; commanded=[0,0,0]
    wire=commanded if rgb_order else [commanded[1],commanded[0],commanded[2]]
    require(frame['logical_rgb']==logical and frame['commanded_rgb']==commanded and
            frame['wire_bytes']==wire and frame['lit_pixels']==mask.bit_count(),
            'checkpoint last-successful frame command does not replay from its captured RGB/power/order fields')
    return True


def init_state(checkpoint):
    walk={'target':checkpoint['target_hue'],'rendered':checkpoint['rendered_hue'],
          'net':checkpoint['pending_net'],'count':checkpoint['pending_samples'],
          'window':checkpoint['window_id']}
    health=checkpoint['health_state']
    require(health['algorithm']==HEALTH_ALGORITHM,'unsupported checkpoint health algorithm')
    state={'walk':walk,'health':dict(words=health['words'],ones=health['ones'],run=health['run'],
        bits=health['window_bits'],ones_window=health['window_ones'],last_valid=health['last_valid'],
        last_bit=health['last_bit'],failed=health['failed']),
        'attempt_id':checkpoint['attempt_id'],'last_event_seq':checkpoint['event_seq'],
        'last_at_us':checkpoint['captured_at_us'],'settings':checkpoint['settings'],
        'revision':checkpoint['revision'],'palette':None,'last_frame_id':0,
        'accepted':0,'rejected':0,'commits':0,'frames':0,'transmission_failures':0,
        'pending_color_samples':0,'event_count':0}
    palette_input=checkpoint['palette_state']
    state['palette']={'mode':state['settings']['mode'],'index':palette_input['index'],
        'level':palette_input['level'],'words':palette_input['words_in_step'],
        'net':palette_input['pending_net'],'target':palette_input['target_hue'],
        'rendered':palette_input['rendered_hue'],'saturation':palette_input['saturation']}
    if 'palette_window_words' in state['settings']:
        require(palette_input.get('algorithm')==palette_dynamics.ALGORITHM,'unknown palette algorithm')
        state['palette'].update(dynamics=dict(palette_input['dynamics']),
            protocol=palette_dynamics.validate(state['settings']),
            target_saturation=palette_input['target_saturation'])
    last_frame=checkpoint['last_transmitted_frame']
    state['checkpoint_frame_valid']=verify_checkpoint_frame(checkpoint)
    state['last_frame_id']=last_frame['frame_id']
    state['transmission_failures']=int(not checkpoint['led_transmission_valid'] or
                                       not state['checkpoint_frame_valid'])
    state['settings']=checkpoint['settings']
    return state


def replay_events(events,state):
    for event in events:
        seq=event['seq']; at=event['at_us']
        require(type(seq) is int and seq==state['last_event_seq']+1,'trace event sequence gap/duplicate')
        require(type(at) is int and at>=state['last_at_us'],'trace monotonic timestamp regressed')
        state['last_event_seq']=seq; state['last_at_us']=at
        state['event_count']+=1
        kind=event['kind']
        if kind=='reset':
            health=event['health_state']
            require(health['algorithm']==HEALTH_ALGORITHM,'unsupported reset health algorithm')
            require(health['words']>=state['health']['words'] and health['ones']>=state['health']['ones'],
                    'continuous health counters reset at a walk-only reset')
            state['walk']={'target':event['target_after'],'rendered':event['target_after'],
                'net':0,'count':0,'window':0}
            state['health']=dict(words=health['words'],ones=health['ones'],run=health['run'],
                bits=health['window_bits'],ones_window=health['window_ones'],last_valid=health['last_valid'],
                last_bit=health['last_bit'],failed=health['failed'])
            state['attempt_id']=event['attempt_id']; state['settings']=event['settings']
            state['revision']=event['revision']; state['palette']=palette_reset(state['settings']['mode'],state['settings'])
            check_palette_state(state['palette'],event['palette_state'])
        elif kind=='settings':
            require(event['sample_id']==state['health']['words'],'settings event sample cursor mismatch')
            old=state['settings']; new=event['settings']
            boundary_changed=any(old[key]!=new[key] for key in ('sensitivity','sample_hz','accumulation_ms'))
            if boundary_changed and state['walk']['count']:
                require(event['pending_committed_with_old_sensitivity'],'settings change dropped pending random history')
            if event['pending_committed_with_old_sensitivity']:
                require(state['walk']['count']==0,'pending commit event did not precede the settings update')
                require(close(event['previous_sensitivity'],old['sensitivity']),'pending commit used wrong prior sensitivity')
            require(event['revision']==state['revision']+1,'settings revision sequence gap')
            state['revision']=event['revision']; state['settings']=new
            if event['palette_reset']: state['palette']=palette_reset(new['mode'],new)
            check_palette_state(state['palette'],event['palette_state'])
        elif kind=='rejected':
            require(event['attempt_id']==state['attempt_id'],'rejected read attempt sequence gap')
            require(event['sample_id']==state['health']['words'],'rejected read changed accepted sample count')
            require(event['settings']==state['settings'] and event['revision']==state['revision'],
                    'rejected read settings revision mismatch')
            state['attempt_id']+=1; state['rejected']+=1
            check_palette_state(state['palette'],event['palette_state'])
        elif kind=='sample':
            require(event['attempt_id']==state['attempt_id'],'sample attempt sequence gap')
            require(event['sample_id']==state['health']['words']+1,'successful word sequence gap')
            require(event['settings']==state['settings'] and event['revision']==state['revision'],
                    'sample settings revision mismatch')
            word=event['word']; health=state['health']
            require(type(word) is int and 0<=word<=0xffffffff and event['net']==2*word.bit_count()-32,
                    'raw SDK word or net-bit count is invalid')
            health['words']+=1; health['ones']+=word.bit_count()
            for bit_index in range(32):
                bit=(word>>bit_index)&1
                health['run']=health['run']+1 if health['last_valid'] and bit==health['last_bit'] else 1
                health['last_valid']=True; health['last_bit']=bool(bit)
                health['failed']|=health['run']>=64
                health['bits']+=1; health['ones_window']+=bit
                if health['bits']==1024:
                    health['failed']|=health['ones_window']<384 or health['ones_window']>640
                    health['bits']=health['ones_window']=0
            require(type(event['healthy']) is bool and event['healthy']==(not health['failed']),
                    'recorded health flag disagrees with independently replayed continuous health')
            reason=event['application_reason']; scored=event['color_choice']
            expected_applied=event['healthy'] and not scored
            require(event['applied']==expected_applied,'word-to-walk application disposition is inconsistent')
            if scored:
                require(state['settings']['mode']==9,'fixed color word allocated outside mode 9')
                require(event['color_index']==(word&7),'scored color index differs from fixed low-three-bit mapping')
                state['palette'].update(index=word&7,target=PALETTE_V1[word&7],level=1,words=0,net=0,saturation=.25)
                if 'dynamics' in state['palette']: state['palette']['target_saturation']=.25
            elif event['healthy']:
                require(reason=='','healthy ordinary word was skipped without declared reason')
                palette_sample(state['palette'],word)
                if state['settings']['mode']==9 and 'dynamics' in state['palette']:
                    state['palette']['target_saturation']=state['palette']['saturation']
            else:
                require(reason=='health_failure','health-triggering word was not explicitly marked')
            if expected_applied:
                require(event['applied'],'accepted word missing from Walk history')
                require(event['window_id']==state['walk']['window'],'sample assigned to wrong accumulation window')
                state['walk']['net']+=event['net']; state['walk']['count']+=1
            else:
                require(event['window_id']==state['walk']['window'],'excluded sample reports wrong walk window')
            check_palette_state(state['palette'],event['palette_state'])
            state['attempt_id']+=1; state['accepted']+=1
        elif kind=='commit':
            walk=state['walk']
            require(event['window_id']==walk['window'] and event['samples']==walk['count'] and
                    event['net']==walk['net'],'committed window membership/count/net differs from raw trace')
            require(close(event['target_before'],walk['target']) and
                    close(event['target_after'],wrap(event['target_before']+event['sensitivity']*event['net'])),
                    'target did not follow the committed net-bit increment')
            require(event['settings']==state['settings'] and event['revision']==state['revision'],
                    'commit settings revision mismatch')
            walk.update(target=event['target_after'],window=walk['window']+1,net=0,count=0)
            state['commits']+=1
        elif kind=='frame':
            require(event['settings']==state['settings'] and event['revision']==state['revision'],
                    'frame settings/revision identity mismatch')
            step=event['walk_render']; walk=state['walk']; settings=event['render_settings']
            require(close(step['before'],walk['rendered']) and close(step['target'],walk['target']) and
                    step['dt_ms']>=0 and close(step['smoothing_ms'],settings['smoothing_ms']),
                    'render input does not match replayed walk state')
            delta=(step['target']-step['before']+180)%360-180
            alpha=1 if step['smoothing_ms']<=0 else -math.expm1(-step['dt_ms']/step['smoothing_ms'])
            rendered=wrap(step['before']+delta*alpha)
            require(close(rendered,step['after']),'Walk render output does not match exponential smoothing')
            walk['rendered']=rendered
            if settings['mode'] in (7,8,9):
                palette=state['palette']; smoothing=settings['smoothing_ms']
                pd=(palette['target']-palette['rendered']+180)%360-180
                pa=1 if smoothing<=0 else -math.expm1(-step['dt_ms']/smoothing)
                palette['rendered']=wrap(palette['rendered']+pd*pa)
                if settings['mode'] in (7,8) and 'dynamics' in palette:
                    palette['saturation']+=(palette['target_saturation']-palette['saturation'])*pa
                    if settings['mode']==8 and palette['index']<0:
                        palette['saturation']=0.0
                require(close(palette['rendered'],event['palette_state']['rendered_hue']),
                        'palette hue interpolation does not replay')
            check_palette_state(state['palette'],event['palette_state'])
            expected=color_frame_expected(settings,state['palette'],step,event)
            frame=event['frame']
            for key,value in expected.items():
                actual=frame[key]
                if isinstance(value,float): require(close(actual,value),f'frame field {key} differs from replay')
                else: require(actual==value,f'frame field {key} differs from replay')
            if 'output_audit' in event:
                from output_layers import validate_audit,output_brightness
                audit=validate_audit(event['output_audit']);actual=event['effective_frame']
                require(actual['valid'] is event['transmission_success'] and actual['frame_id']==event['frame_id'],'Effective frame transmission accounting differs')
                effective=dict(expected)
                if audit['layer'] not in ('ambient','calibration','duo'):
                    now=round(event['frame']['color_seconds']*1e6)
                    brightness,on=output_brightness(audit,now,expected['brightness'])
                    progress=min(1,max(0,now-audit['start_us'])/audit['transition_us']) if audit['transition_us'] else 1
                    target_hue=expected['logical_hue'] if audit['follow_ambient'] else audit['hue']
                    hue=wrap(audit['start_hue']+((target_hue-audit['start_hue']+180)%360-180)*progress)
                    saturation=audit['start_saturation']+((expected['saturation'] if audit['follow_ambient'] else audit['saturation'])-audit['start_saturation'])*progress
                    output_settings=dict(settings,mode=0,starting_hue=hue,saturation=saturation,brightness=brightness,enabled=on)
                    effective=color_frame_expected(output_settings,state['palette'],step,event)
                    effective['walk_hue']=expected['walk_hue']
                for key,value in effective.items():
                    if key=='rgb_order':continue
                    mapped='mode' if key=='mode_id' else key
                    if isinstance(value,float):require(close(actual[mapped],value),'effective output does not replay: '+key)
                    else:require(actual[mapped]==value,'effective output does not replay: '+key)
            require(event['frame_id']==state['last_frame_id']+(1 if event['transmission_success'] else 0),
                    'frame identity does not match transmission success/failure')
            state['last_frame_id']=event['frame_id']; state['frames']+=1
            if not event['transmission_success']: state['transmission_failures']+=1
        else:
            raise ValueError(f'unknown display trace event: {kind!r}')
    return state


def reset_state(event):
    health=event['health_state']
    state={'walk':{'target':event['target_after'],'rendered':event['target_after'],
        'net':0,'count':0,'window':0},
        'health':dict(words=health['words'],ones=health['ones'],run=health['run'],
            bits=health['window_bits'],ones_window=health['window_ones'],last_valid=health['last_valid'],
            last_bit=health['last_bit'],failed=health['failed']),
        'attempt_id':event['attempt_id'],'last_event_seq':event['seq']-1,
        'last_at_us':event['at_us']-1,'settings':event['settings'],'revision':event['revision'],
        'palette':palette_reset(event['settings']['mode'],event['settings']),'last_frame_id':0,
        'accepted':0,'rejected':0,'commits':0,'frames':0,'transmission_failures':0,'event_count':0}
    check_palette_state(state['palette'],event['palette_state'])
    return state


def segment_result(source,device_id,boot_id,state):
    return {'source':source,'device_id':device_id,'boot_id':boot_id,
        'events_replayed':state['event_count'],'last_event_sequence':state['last_event_seq'],
        'accepted_words':state['accepted'],
        'rejected_attempts':state['rejected'],'walk_commits':state['commits'],
        'rendered_frames':state['frames'],'failed_transmissions':state['transmission_failures'],
        'display_output_known':state['transmission_failures']==0,
        'synthetic_data':source!='esp32s3-hwrng-rf-no-sleep'}


def verify_snapshots(snapshots,allow_test=False):
    require(bool(snapshots),'empty display trace')
    first=snapshots[0]; source=first['source']; identity=(first.get('device_id'),first.get('boot_id'))
    require(source=='esp32s3-hwrng-rf-no-sleep' or (allow_test and source=='deterministic-diagnostic-TEST-ONLY'),
            'trace source is not genuine supported hardware or explicitly permitted synthetic test data')
    state=None; last_seq=None; results=[]
    for snapshot in snapshots:
        require(snapshot.get('type')=='rng_pipeline_trace' and snapshot.get('schema')==2 and
            snapshot.get('trace_contract') in (TRACE_CONTRACT,OUTPUT_CONTRACT) and snapshot.get('trace_contract')==first.get('trace_contract') and
            (snapshot.get('device_id'),snapshot.get('boot_id'))==identity,
            'unsupported trace schema/identity or a boot change occurred')
        snapshot_events=snapshot.get('events',[])
        if state is None and not snapshot_events:
            checkpoint=snapshot.get('replay_checkpoint')
            require(isinstance(checkpoint,dict) and checkpoint.get('event_seq')==snapshot.get('latest_seq'),
                    'snapshot has no complete atomic replay checkpoint')
            state=init_state(checkpoint); last_seq=checkpoint['event_seq']
            continue
        for event in snapshot_events:
            if snapshot.get('trace_contract')==OUTPUT_CONTRACT and event.get('kind')=='frame':require('output_audit' in event and 'effective_frame' in event,'Missing effective output evidence')
            if state is None:
                require(event.get('kind')=='reset','trace does not begin from an actual production walk reset')
                state=reset_state(event)
            if last_seq is not None and event['seq']<=last_seq: continue
            state=replay_events([event],state); last_seq=event['seq']
        require(last_seq==snapshot['latest_seq'],'snapshot event range is incomplete')
    require(state is not None,'trace has no events')
    results.append(segment_result(source,identity[0],identity[1],state))
    return {'schema':'open-mind-lamp-display-replay-v1','segments':results,
        'gaps':0,'complete_sequence':True,'synthetic_data':source!='esp32s3-hwrng-rf-no-sleep',
        'display_output_known':all(row['display_output_known'] for row in results),
        'interpretation':'Exact software replay of the checkpointed raw/commit/frame/transmission record; not an optical measurement or proof of physical RNG quality.'}


def verify_collector(records,allow_test=False):
    require(records and records[0].get('type')=='collector_header' and
            records[0].get('schema')==1 and records[0].get('experimental_record') is False,
            'trace collector header is missing or unsupported')
    segments=[]; metadata=None; segment_events=[]; cursor=None
    pending_snapshot=None; expected_boot_boundary=None
    gap_records=disconnects=boot_boundaries=0; ended=False; end=None

    def finish_snapshot():
        nonlocal pending_snapshot
        if pending_snapshot is None: return
        require(cursor==pending_snapshot['latest_seq'],
                f"snapshot declares sequence {pending_snapshot['latest_seq']} but records replay only through {cursor}")
        pending_snapshot=None

    def validate_metadata(candidate,checkpoint):
        require(isinstance(candidate,dict) and candidate.get('type')=='rng_pipeline_trace' and
                candidate.get('schema')==2 and candidate.get('trace_contract') in (TRACE_CONTRACT,OUTPUT_CONTRACT),
                 'unsupported collector checkpoint/snapshot contract')
        if not checkpoint and metadata is not None:
            require(candidate['trace_contract']==metadata['trace_contract'],'Trace contract changed within a boot segment')
        require(type(candidate.get('latest_seq')) is int and candidate['latest_seq']>=1 and
                type(candidate.get('oldest_seq')) is int and
                1<=candidate['oldest_seq']<=candidate['latest_seq'],
                'invalid declared snapshot event range')
        require(isinstance(candidate.get('device_id'),str) and
                type(candidate.get('boot_id')) is int and candidate['boot_id']>=0,
                'checkpoint/snapshot device and boot identity is malformed')
        require(candidate.get('source')=='esp32s3-hwrng-rf-no-sleep' or
                (allow_test and candidate.get('source')=='deterministic-diagnostic-TEST-ONLY'),
                'trace source is not genuine supported hardware or explicitly permitted synthetic test data')
        if checkpoint:
            replay=candidate.get('replay_checkpoint')
            require(isinstance(replay,dict) and replay.get('event_seq')==candidate['latest_seq'],
                    'checkpoint sequence does not match the declared device cursor')

    for index,record in enumerate(records[1:],start=1):
        require(not ended,'collector records appear after collector_end')
        require(isinstance(record,dict) and isinstance(record.get('type'),str),
                f'malformed collector record at index {index}')
        kind=record['type']
        if kind=='collector_checkpoint':
            finish_snapshot()
            if metadata is None:
                require(expected_boot_boundary is None and not segments,
                        'initial checkpoint has an unexplained preceding boot boundary')
            else:
                require(expected_boot_boundary is not None,
                        'new checkpoint silently skips an interval without a boot-boundary record')
                actual=(record.get('metadata',{}).get('device_id'),record.get('metadata',{}).get('boot_id'))
                require(actual==expected_boot_boundary['new_device_boot'],
                        'boot-boundary declaration does not match the next checkpoint identity')
                segments.append((metadata,segment_events,cursor))
            metadata=record.get('metadata'); segment_events=[]
            validate_metadata(metadata,checkpoint=True)
            checkpoint=metadata['replay_checkpoint']
            cursor=checkpoint['event_seq']
            require(record['metadata'].get('oldest_seq')<=cursor<=record['metadata'].get('latest_seq'),
                    'checkpoint cursor lies outside its declared device range')
            expected_boot_boundary=None
        elif kind=='snapshot':
            finish_snapshot()
            require(metadata is not None and expected_boot_boundary is None,
                    'snapshot arrived before an initial or post-boot checkpoint')
            snapshot=record.get('metadata')
            validate_metadata(snapshot,checkpoint=False)
            require((snapshot.get('device_id'),snapshot.get('boot_id'))==
                    (metadata.get('device_id'),metadata.get('boot_id')),
                    'snapshot device/boot identity changed without a boot boundary')
            require(snapshot['latest_seq']>=cursor,
                    'snapshot latest sequence regressed behind the already collected cursor')
            pending_snapshot=snapshot
        elif kind=='event':
            require(metadata is not None and pending_snapshot is not None,
                    'event lacks a preceding checkpoint and snapshot range declaration')
            event=record.get('event')
            require(isinstance(event,dict) and type(event.get('seq')) is int,
                    'collector event has no integer sequence')
            seq=event['seq']
            require(pending_snapshot['oldest_seq']<=seq<=pending_snapshot['latest_seq'],
                    'event lies outside the snapshot range that declares it')
            require(seq==cursor+1,
                    f'event sequence {seq} does not continue verified cursor {cursor}; an explicit gap record is required')
            cursor=seq; segment_events.append(event)
        elif kind=='collector_gap':
            require(metadata is not None and pending_snapshot is not None,
                    'gap lacks a preceding checkpoint and snapshot range declaration')
            first,last=record.get('first_missing_seq'),record.get('last_missing_seq')
            require(type(first) is int and type(last) is int and first==cursor+1 and last>=first and
                    last<=pending_snapshot['latest_seq'] and type(record.get('after_seq')) is int and
                    record.get('after_seq')==cursor and
                    type(record.get('reported_oldest_seq')) is int and
                    record.get('reported_oldest_seq')==pending_snapshot['oldest_seq'],
                    'gap declaration does not exactly continue the cursor within its snapshot range')
            cursor=last; gap_records+=1
        elif kind=='collector_duplicate_ignored':
            require(metadata is not None and pending_snapshot is not None,
                    'duplicate record lacks a preceding checkpoint and snapshot range declaration')
            seq=record.get('seq')
            require(type(seq) is int and pending_snapshot['oldest_seq']<=seq<=cursor and
                    seq<=pending_snapshot['latest_seq'] and type(record.get('after_seq')) is int and
                    record.get('after_seq')==cursor,
                    'duplicate record is not an already collected sequence from this snapshot')
        elif kind in ('collector_disconnect','collector_reconnect'):
            if metadata is None:
                require(expected_boot_boundary is None and cursor is None and
                        type(record.get('after_seq')) is int and
                        record.get('after_seq')==2**64-1,
                        'pre-checkpoint disconnect/reconnect has an invalid initial cursor')
            else:
                finish_snapshot()
                require(expected_boot_boundary is None and type(record.get('after_seq')) is int and
                        record.get('after_seq')==cursor,
                        'disconnect/reconnect cursor disagrees with the verified stream')
            disconnects+=1
        elif kind=='collector_boot_boundary':
            finish_snapshot()
            require(metadata is not None and expected_boot_boundary is None and
                    tuple(record.get('previous_device_boot',()))==
                    (metadata.get('device_id'),metadata.get('boot_id')) and
                    type(record.get('after_seq')) is int and record.get('after_seq')==cursor,
                    'boot boundary does not close the current device segment')
            new_identity=record.get('new_device_boot')
            require(isinstance(new_identity,(list,tuple)) and len(new_identity)==2 and
                    new_identity!=(metadata.get('device_id'),metadata.get('boot_id')),
                    'boot boundary has an invalid or unchanged next identity')
            expected_boot_boundary={'new_device_boot':tuple(new_identity)}
            boot_boundaries+=1
        elif kind=='collector_end':
            finish_snapshot()
            require(metadata is not None and expected_boot_boundary is None,
                    'collector ended without an active checkpointed segment')
            require(type(record.get('after_seq')) is int and record.get('after_seq')==cursor,
                    f"collector_end declares {record.get('after_seq')} but the verified cursor is {cursor}")
            computed_complete=(gap_records==0)
            require(record.get('checkpointed') is True and type(record.get('gaps')) is int and
                    record.get('gaps')==gap_records and type(record.get('disconnects')) is int and
                    record.get('disconnects')==disconnects and
                    record.get('complete_sequence') is computed_complete,
                    'collector_end summary contradicts independently recomputed sequence accounting')
            end=record; ended=True
        else:
            raise ValueError(f'unknown collector record {kind!r}')

    require(ended and end is not None,'collector end record is missing')
    if metadata is not None: segments.append((metadata,segment_events,cursor))
    require(segments,'collector has no saved replay checkpoint')
    require(gap_records==0,'collector recorded dropped device events; exact replay fails closed')
    results=[]
    for segment_metadata,segment_stream,segment_endpoint in segments:
        if segment_metadata.get('trace_contract')==OUTPUT_CONTRACT:
            require(all('output_audit' in e and 'effective_frame' in e for e in segment_stream if e.get('kind')=='frame'),'Missing effective output evidence')
        state=init_state(segment_metadata['replay_checkpoint'])
        state=replay_events(segment_stream,state)
        require(state['last_event_seq']==segment_endpoint,
                'replayed segment endpoint differs from its last declared snapshot/checkpoint cursor')
        results.append(segment_result(segment_metadata['source'],segment_metadata.get('device_id'),
            segment_metadata.get('boot_id'),state))
    return {'schema':'open-mind-lamp-display-replay-v1','segments':results,'gaps':gap_records,
        'disconnects':disconnects,'boot_boundaries':boot_boundaries,'complete_sequence':True,
        'final_sequence':cursor,'synthetic_data':any(row['synthetic_data'] for row in results),
        'display_output_known':all(row['display_output_known'] for row in results),
        'interpretation':'Exact software replay from recorded checkpoints and raw/commit/frame/transmission events; not an optical measurement or proof of physical RNG quality.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace',type=Path); parser.add_argument('--allow-synthetic',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    try:
        text=args.trace.read_text(encoding='utf-8')
        try:
            document=json.loads(text)
            if document.get('type')=='open_mind_lamp_live_validation':
                result=verify_snapshots(document['snapshots'],args.allow_synthetic)
            elif document.get('type')=='rng_pipeline_trace':
                result=verify_snapshots([document],args.allow_synthetic)
            else:
                result=verify_collector([json.loads(line) for line in text.splitlines() if line],args.allow_synthetic)
        except json.JSONDecodeError:
            result=verify_collector([json.loads(line) for line in text.splitlines() if line],args.allow_synthetic)
        output=json.dumps(result,indent=2,allow_nan=False)
        if args.output:
            fd=os.open(args.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'w',encoding='utf-8') as handle: handle.write(output+'\n')
        print(output); return 0
    except (OSError,ValueError,KeyError,TypeError) as error:
        print(f'Display replay failed: {error}',file=sys.stderr); return 1


if __name__=='__main__': sys.exit(main())
