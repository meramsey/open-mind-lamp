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

PALETTE_V1=(0.0,28.0,55.0,120.0,180.0,240.0,275.0,315.0)
HEALTH_ALGORITHM='health-v1-lsb-window-1024-run-64-balance-384-640'
TRACE_CONTRACT='raw-attempts-commits-and-transmitted-frames-v1'


def require(ok,message):
    if not ok: raise ValueError(message)


def close(a,b,tol=1e-7):
    return math.isfinite(a) and math.isfinite(b) and abs(a-b)<=tol


def wrap(hue): return hue%360.0


def palette_reset(mode):
    return {'mode':mode,'index':-1,'level':0,'words':0,'net':0,
            'target':0.0,'rendered':0.0,'saturation':0.0}


def check_palette_state(state,record):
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
    if mode==2: brightness*=.55+.45*math.sin(event['color_seconds']*1.2566370614)
    rgb=command_rgb(hue,saturation,brightness,settings)
    logical=[rounded(channel*255) for channel in hsv_channels(hue,saturation)]
    if mode==3: mask=(1<<settings['pixel']) if settings['enabled'] else 0
    elif mode==5: mask=((event['activity_word']<<32)|event['activity_word']) if settings['enabled'] else 0
    else: mask=(1<<64)-1 if settings['enabled'] else 0
    if not mask or not any(rgb): mask=0; rgb=[0,0,0]
    wire=rgb if settings['rgb_order'] else [rgb[1],rgb[0],rgb[2]]
    return {'mode_id':mode,'walk_hue':(0.0 if mode==4 else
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
    gains=(1,1,1) if mode==4 else (settings['gain_red'],settings['gain_green'],settings['gain_blue'])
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
            state['revision']=event['revision']; state['palette']=palette_reset(state['settings']['mode'])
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
            if event['palette_reset']: state['palette']=palette_reset(new['mode'])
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
            elif event['healthy']:
                require(reason=='','healthy ordinary word was skipped without declared reason')
                palette_sample(state['palette'],word)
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
                require(close(palette['rendered'],event['palette_state']['rendered_hue']),
                        'palette hue interpolation does not replay')
            check_palette_state(state['palette'],event['palette_state'])
            expected=color_frame_expected(settings,state['palette'],step,event)
            frame=event['frame']
            for key,value in expected.items():
                actual=frame[key]
                if isinstance(value,float): require(close(actual,value),f'frame field {key} differs from replay')
                else: require(actual==value,f'frame field {key} differs from replay')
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
        'palette':palette_reset(event['settings']['mode']),'last_frame_id':0,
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
            snapshot.get('trace_contract')==TRACE_CONTRACT and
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
    segments=[]; metadata=None; events=[]; gaps=0; disconnects=0; boot_boundaries=0; end=None
    for record in records[1:]:
        kind=record.get('type')
        if kind=='collector_checkpoint':
            if metadata is not None: segments.append((metadata,events)); events=[]
            metadata=record['metadata']
        elif kind=='event':
            require(metadata is not None,'trace event arrived before initial checkpoint')
            events.append(record['event'])
        elif kind=='collector_gap': gaps+=1
        elif kind in ('collector_disconnect','collector_reconnect'): disconnects+=1
        elif kind=='collector_boot_boundary': boot_boundaries+=1
        elif kind in ('snapshot','collector_duplicate_ignored'): continue
        elif kind=='collector_end': end=record
        else: raise ValueError(f'unknown trace collector record {kind!r}')
    require(end is not None and end.get('gaps')==gaps and
            end.get('checkpointed')==(metadata is not None) and
            end.get('complete_sequence')==(metadata is not None and gaps==0),
            'collector final sequence accounting is inconsistent')
    require(gaps==0,'collector recorded dropped device events; exact replay fails closed')
    if metadata is not None: segments.append((metadata,events))
    require(segments,'collector has no saved replay checkpoint')
    results=[]
    for metadata,segment_events in segments:
        source=metadata['source']
        require(source=='esp32s3-hwrng-rf-no-sleep' or
                (allow_test and source=='deterministic-diagnostic-TEST-ONLY'),
                'trace source is not genuine supported hardware or explicitly permitted synthetic test data')
        require(metadata['schema']==2 and metadata['trace_contract']==TRACE_CONTRACT,
                'unsupported checkpoint replay contract')
        state=init_state(metadata['replay_checkpoint'])
        state=replay_events(segment_events,state)
        results.append(segment_result(source,metadata.get('device_id'),metadata.get('boot_id'),state))
    return {'schema':'open-mind-lamp-display-replay-v1','segments':results,'gaps':gaps,
        'disconnects':disconnects,'boot_boundaries':boot_boundaries,'complete_sequence':True,
        'synthetic_data':any(row['synthetic_data'] for row in results),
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
