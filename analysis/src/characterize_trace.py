#!/usr/bin/env python3
"""Offline SDK-output characterization of a verified read-only collector trace.

Never contacts a lamp. Raw exports are refused on gaps, boots, settings changes,
rejected/missed acquisitions or health failures. Original traces remain untouched.
This is descriptive characterization, not an entropy-source certification.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replay_display_trace import verify_collector


def correlation(values):
    if len(values)<3:return None
    left,right=values[:-1],values[1:];n=len(left);sx=sum(left);sy=sum(right)
    denominator=(n*sum(x*x for x in left)-sx*sx)*(n*sum(y*y for y in right)-sy*sy)
    return (n*sum(x*y for x,y in zip(left,right))-sx*sy)/math.sqrt(denominator) if denominator>0 else None


def statistics(words,block_words):
    ones=sum(word.bit_count() for word in words);bits=32*len(words)
    runs=Counter();last=None;length=0;sx=sy=sxy=pairs=0
    for word in words:
        for bit in range(32):
            value=(word>>bit)&1
            if last is not None:sx+=last;sy+=value;sxy+=last*value;pairs+=1
            if value==last:length+=1
            else:
                if last is not None:runs[length]+=1
                last=value;length=1
    if length:runs[length]+=1
    denominator=(pairs*sx-sx*sx)*(pairs*sy-sy*sy)
    blocks=[]
    for start in range(0,len(words),block_words):
        chunk=words[start:start+block_words]
        blocks.append({'first_word':start,'words':len(chunk),'ones':sum(x.bit_count() for x in chunk),'bits':32*len(chunk)})
    return {'words':len(words),'bits':bits,'ones':ones,'one_fraction':ones/bits if bits else None,
            'iid_fair_bit_z':(ones-bits/2)/math.sqrt(bits/4) if bits else None,
            'word_lag1_correlation':correlation(words),
            'popcount_lag1_correlation':correlation([w.bit_count() for w in words]),
            'lsb_first_bit_lag1_correlation':(pairs*sxy-sx*sy)/math.sqrt(denominator) if denominator>0 else None,
            'run_length_histogram':dict(sorted(runs.items())),'maximum_bit_run':max(runs,default=0),
            'nonoverlapping_blocks':blocks}


def characterize(records,allow_synthetic=False,block_words=256):
    result={'schema':'open-mind-lamp-rng-characterization-v1','experimental_record':False,
            'contiguous_output_eligible':False,'raw_format':'uint32 little-endian; bits within words LSB-first',
            'interpretation':'Descriptive SDK-output diagnostics; IID is a reference model, not established by a passing test.'}
    if not all(isinstance(r,dict) for r in records):
        result['integrity_error']='Non-object collector record';return result,[]
    transport=Counter(r.get('type') for r in records if isinstance(r.get('type'),str))
    events=[r['event'] for r in records if r.get('type')=='event' and isinstance(r.get('event'),dict)]
    samples=[e for e in events if e.get('kind')=='sample']
    result['accounting']={'collector_gaps':transport['collector_gap'],'collector_disconnects':transport['collector_disconnect'],
        'collector_reconnects':transport['collector_reconnect'],'boot_boundaries':transport['collector_boot_boundary'],
        'observed_samples':len(samples),'rejected_events':sum(e.get('kind')=='rejected' for e in events),
        'reported_missed_slots':sum(e.get('missed_slots',0) for e in events if e.get('kind') in ('sample','rejected') and type(e.get('missed_slots',0)) is int),
        'unhealthy_samples':sum(e.get('healthy') is not True for e in samples),
        'settings_or_reset_events':sum(e.get('kind') in ('settings','reset') for e in events),
        'active_experiment_or_calibration_frames':sum(e.get('experiment_active') is True or
            (isinstance(e.get('frame'),dict) and type(e['frame'].get('calibration_run')) is int and e['frame']['calibration_run']>0)
            for e in events if e.get('kind')=='frame')}
    try:result['replay']=verify_collector(records,allow_test=allow_synthetic)
    except (ValueError,KeyError,TypeError,AssertionError) as error:
        result['integrity_error']=str(error);return result,[]
    faults=result['accounting'];eligible=bool(samples) and all(faults[k]==0 for k in
        ['collector_gaps','boot_boundaries','rejected_events','reported_missed_slots','unhealthy_samples','settings_or_reset_events','active_experiment_or_calibration_frames'])
    result['contiguous_output_eligible']=eligible
    if not eligible:
        result['integrity_error']='Faulted or changing acquisition conditions; no contiguous raw export or RNG statistics produced.'
        return result,[]
    words=[e['word'] for e in samples]
    if not all(type(word) is int and 0<=word<=0xffffffff for word in words):
        result['contiguous_output_eligible']=False;result['integrity_error']='Invalid uint32 sample';return result,[]
    result['statistics']=statistics(words,block_words)
    times=[e['at_us'] for e in samples];deltas=[b-a for a,b in zip(times,times[1:])]
    result['timing']={'first_us':times[0],'last_us':times[-1],
                      'min_interval_us':min(deltas,default=None),'max_interval_us':max(deltas,default=None)}
    return result,words


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace',type=Path);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--raw',type=Path);parser.add_argument('--bits',type=Path)
    parser.add_argument('--block-words',type=int,default=256)
    parser.add_argument('--allow-synthetic',action='store_true')
    args=parser.parse_args()
    if not 1<=args.block_words<=1000000:parser.error('block-words must be 1..1000000')
    paths=[p for p in [args.output,args.raw,args.bits] if p is not None]
    if len({p.resolve() for p in paths})!=len(paths) or any(p.exists() for p in paths):parser.error('output paths must be distinct and new')
    if args.trace.stat().st_size>512*1024*1024:parser.error('trace exceeds 512 MiB; use shorter separately accounted captures')
    raw=args.trace.read_bytes()
    try:
        records=[json.loads(line) for line in raw.splitlines() if line]
        result,words=characterize(records,args.allow_synthetic,args.block_words)
    except (json.JSONDecodeError,UnicodeDecodeError) as error:
        result={'schema':'open-mind-lamp-rng-characterization-v1','contiguous_output_eligible':False,
                'integrity_error':'Malformed NDJSON: '+type(error).__name__,'input_bytes':len(raw)}
        words=[]
    result['input_sha256']=hashlib.sha256(raw).hexdigest()
    os.umask(0o077)
    with args.output.open('x') as out:json.dump(result,out,indent=2,allow_nan=False);out.write('\n')
    if not result['contiguous_output_eligible']:
        print('Integrity gate failed; accounting report saved, raw exports not written.',file=sys.stderr);return 2
    if args.raw:
        with args.raw.open('xb') as out:
            for word in words:out.write(struct.pack('<I',word))
    if args.bits:
        with args.bits.open('x') as out:
            for word in words:out.write(''.join(str((word>>bit)&1) for bit in range(32)))
    kind='synthetic fixture words' if result['replay']['synthetic_data'] else 'recorded SDK-output words'
    print(f'Verified {len(words)} {kind}; report: {args.output}')
    return 0


if __name__=='__main__':sys.exit(main())
