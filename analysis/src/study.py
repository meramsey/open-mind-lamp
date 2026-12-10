#!/usr/bin/env python3
"""Validate, allocate, ledger and independently analyze a locked paired study bundle.

Allocations use a committed, revealed HMAC-SHA256 counter stream and are generated
before outcomes exist. This is tamper-evident relative to a trusted external copy;
it is not a trusted timestamp, source authentication or preregistration service.
"""
import argparse
import hashlib
import hmac
import json
import math
from datetime import datetime, timezone
from pathlib import Path, PurePath
import re
import random
import secrets
import shutil
import statistics
import subprocess
import sys

# Offline bundle verification must not mutate the archived source tree.
sys.dont_write_bytecode=True
try:
    import analyze
except ModuleNotFoundError:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import analyze

SOURCE_ROOT=Path(__file__).resolve().parent
REPOSITORY_ROOT=SOURCE_ROOT.parents[1] if SOURCE_ROOT.name=='src' else None


PLAN_SCHEMA = 'open-mind-lamp-study-plan-v1'
ALLOCATION_SCHEMA = 'open-mind-lamp-allocation-v1'
LEDGER_SCHEMA = 'open-mind-lamp-ledger-event-v1'
HEX64 = re.compile(r'[0-9a-f]{64}')
PLAN_KEYS = {
    'schema','study_id','protocol_id','hypothesis','primary_outcome','target','sidedness',
    'words_per_session','blocks','inter_session_pause_seconds','initial_walk_state','source',
    'apparatus','allocation','analysis','power_calculation','color_outcome','policies',
    'minimum_effect','target_power','status',
    'external_registration','analysis_environment'
}
APPARATUS_KEYS = {
    'hardware_design','firmware_version','board_model','pcb_revision','board_placement',
    'settings','power','cables','shade','baffle','viewing','manifest_path','manifest_sha256'
}
POLICY_KEYS = {'stopping','missing_data','fault','exclusion','replacement','deviation'}
TRANSITIONS = {
    'scheduled': {'started','missing','aborted'},
    'started': {'completed','failed','aborted'},
    'completed': {'excluded'}, 'failed': {'excluded'}, 'aborted': {'excluded'},
    'missing': set(), 'excluded': set()
}


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate JSON key: {key}')
        result[key] = value
    return result


def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique_object,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(f'nonfinite JSON value {x}')))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_sha256(path):
    return sha256(Path(path).read_bytes())


def archive_export(bundle,slot,source):
    source=Path(source)
    if source.is_symlink() or not source.is_file():
        raise ValueError('export source must be a regular, non-symlink file')
    destination=Path(bundle)/'exports'/(slot+'.ndjson')
    if destination.exists(): raise FileExistsError(f'refusing to overwrite bundle export for {slot}')
    shutil.copyfile(source,destination)
    return destination


def nonempty(value, name, limit=4096):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f'{name} must be a nonempty string of at most {limit} characters')


def validate_plan(plan):
    if not isinstance(plan, dict) or plan.keys() != PLAN_KEYS:
        missing=PLAN_KEYS-plan.keys() if isinstance(plan,dict) else PLAN_KEYS
        extra=plan.keys()-PLAN_KEYS if isinstance(plan,dict) else set()
        raise ValueError(f'incomplete/unknown study-plan fields; missing={sorted(missing)}, extra={sorted(extra)}')
    if plan['schema'] != PLAN_SCHEMA:
        raise ValueError('unsupported study plan schema')
    if not isinstance(plan['study_id'],str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}',plan['study_id']):
        raise ValueError('invalid study_id')
    nonempty(plan['protocol_id'],'protocol_id',160); nonempty(plan['hypothesis'],'hypothesis')
    if plan['primary_outcome'] not in ('direction_adjusted_bit_fraction','fixed_eight_way_color_hit_fraction'):
        raise ValueError('unsupported primary outcome')
    if plan['target'] != 'intention_minus_control':
        raise ValueError('target must be intention_minus_control')
    if plan['sidedness'] not in ('greater','less','two-sided'):
        raise ValueError('sidedness must be greater, less or two-sided')
    if type(plan['words_per_session']) is not int or not 32 <= plan['words_per_session'] <= 4096:
        raise ValueError('words_per_session must be an integer from 32 through 4096')
    if type(plan['blocks']) is not int or not 1 <= plan['blocks'] <= 12:
        raise ValueError('this versioned exact paired-randomization implementation supports 1 through 12 blocks')
    if type(plan['inter_session_pause_seconds']) is not int or not 0 <= plan['inter_session_pause_seconds'] <= 86400:
        raise ValueError('invalid inter_session_pause_seconds')
    if plan['initial_walk_state'] != 'reset_to_start_each_session':
        raise ValueError('initial_walk_state must explicitly state reset_to_start_each_session')
    if plan['source'] != 'esp32s3-hwrng-rf-no-sleep':
        raise ValueError('unsupported declared source')
    apparatus=plan['apparatus']
    if not isinstance(apparatus,dict) or apparatus.keys()!=APPARATUS_KEYS:
        raise ValueError('apparatus must contain every required version/configuration field')
    for key in APPARATUS_KEYS-{'settings','manifest_sha256'}:
        nonempty(apparatus[key],f'apparatus.{key}')
    if not isinstance(apparatus['settings'],dict) or not apparatus['settings']:
        raise ValueError('apparatus.settings must be a complete settings object')
    analyze.validate_settings(apparatus['settings'],max_mode=9)
    color_plan=plan['color_outcome']
    if plan['primary_outcome']=='direction_adjusted_bit_fraction':
        if color_plan is not None or apparatus['settings'].get('mode')==9:
            raise ValueError('directional bit plans must not mix the fixed-N color-outcome mode')
    else:
        color_keys={'schema','blocks','words_per_block','target_index','palette_version','mapping',
                    'sidedness','choice_attempt_position'}
        if not isinstance(color_plan,dict) or color_plan.keys()!=color_keys:
            raise ValueError('fixed color plans must lock the complete color-outcome protocol')
        if (color_plan['schema']!='fixed-eight-way-color-v1' or
                type(color_plan['blocks']) is not int or not 1<=color_plan['blocks']<=4096 or
                type(color_plan['words_per_block']) is not int or not 1<=color_plan['words_per_block']<=4096 or
                color_plan['blocks']*color_plan['words_per_block']!=plan['words_per_session'] or
                type(color_plan['target_index']) is not int or not 0<=color_plan['target_index']<8 or
                color_plan['palette_version']!='open-mind-lamp-palette-v1' or
                color_plan['mapping']!='word-low-3-bits-v1' or
                color_plan['choice_attempt_position']!='first_attempt_per_block' or
                color_plan['sidedness']!=plan['sidedness'] or apparatus['settings'].get('mode')!=9):
            raise ValueError('invalid color-study palette, choice mapping, target, sidedness or fixed word budget')
    if not isinstance(apparatus['manifest_sha256'],str) or not HEX64.fullmatch(apparatus['manifest_sha256']):
        raise ValueError('apparatus.manifest_sha256 must be SHA-256')
    if PurePath(apparatus['manifest_path']).is_absolute() or '..' in PurePath(apparatus['manifest_path']).parts:
        raise ValueError('apparatus manifest path must be a safe relative path')
    allocation=plan['allocation']
    if not isinstance(allocation,dict) or allocation.keys()!={'unit','blocking_factors','direction_levels','algorithm'}:
        raise ValueError('invalid allocation specification')
    expected_factors=['direction'] if plan['primary_outcome']=='direction_adjusted_bit_fraction' else ['color_protocol']
    expected_directions=['high','low'] if plan['primary_outcome']=='direction_adjusted_bit_fraction' else ['high']
    if allocation['unit']!='matched_pair_block' or allocation['blocking_factors']!=expected_factors:
        raise ValueError('unsupported matched-pair blocking factors for the selected outcome')
    if allocation['direction_levels']!=expected_directions or allocation['algorithm']!='hmac-sha256-counter-reject-v1':
        raise ValueError('unsupported direction allocation or RNG algorithm')
    analysis_spec=plan['analysis']
    if not isinstance(analysis_spec,dict) or analysis_spec.keys()!={'statistic','sidedness','alpha','multiplicity','interval_method'}:
        raise ValueError('invalid analysis specification')
    expected_statistic=('paired_direction_adjusted_mean_difference'
        if plan['primary_outcome']=='direction_adjusted_bit_fraction' else
        'paired_color_session_hit_fraction_difference')
    if analysis_spec['statistic']!=expected_statistic or analysis_spec['sidedness']!=plan['sidedness']:
        raise ValueError('analysis statistic/sidedness does not match the supported paired design')
    if (type(analysis_spec['alpha']) not in (int,float) or not math.isfinite(analysis_spec['alpha']) or
            not 0 < analysis_spec['alpha'] < .5):
        raise ValueError('analysis alpha must be between 0 and 0.5')
    if analysis_spec['multiplicity']!='none_single_primary_outcome':
        raise ValueError('this workflow currently supports one primary outcome and no multiplicity family only')
    if analysis_spec['interval_method']!='paired-t95-table-then-asymptotic-v1':
        raise ValueError('unsupported interval method')
    power_spec=plan['power_calculation']
    expected_power_keys={'method','replicates','seed','missing_rate','fault_rate','exclusion_rate'}
    if not isinstance(power_spec,dict) or power_spec.keys()!=expected_power_keys:
        raise ValueError('power_calculation must lock its Monte Carlo method, seed, replicates and failure rates')
    if power_spec['method']!='paired-exact-randomization-monte-carlo-v1':
        raise ValueError('unsupported power calculation method')
    if type(power_spec['replicates']) is not int or not 100 <= power_spec['replicates'] <= 100000:
        raise ValueError('power replicates must be from 100 through 100000')
    if not isinstance(power_spec['seed'],str) or not re.fullmatch(r'[0-9a-f]{64}',power_spec['seed']):
        raise ValueError('power Monte Carlo seed must be 32 revealed bytes in lowercase hex')
    for name in ('missing_rate','fault_rate','exclusion_rate'):
        rate=power_spec[name]
        if type(rate) not in (int,float) or not math.isfinite(rate) or not 0 <= rate < 1:
            raise ValueError(f'power_calculation.{name} must be a declared rate in [0,1)')
    policies=plan['policies']
    if not isinstance(policies,dict) or policies.keys()!=POLICY_KEYS:
        raise ValueError('all stopping/missing/fault/exclusion/replacement/deviation policies are required')
    for key,value in policies.items(): nonempty(value,f'policies.{key}')
    if (policies['stopping']!='fixed_planned_sessions_no_outcome_stopping' or
            policies['missing_data']!='retain_missing_slots_no_replacements' or
            policies['fault']!='retain_failed_records_exclude_confirmatory' or
            policies['replacement']!='none'):
        raise ValueError('this implementation requires fixed-N, retained failures/missing slots and no replacement sessions')
    if type(plan['minimum_effect']) not in (int,float) or not math.isfinite(plan['minimum_effect']) or not 0 < plan['minimum_effect'] < .5:
        raise ValueError('minimum_effect must be meaningfully specified in (0, 0.5)')
    if plan['primary_outcome']=='fixed_eight_way_color_hit_fraction' and plan['minimum_effect']>=1/8:
        raise ValueError('color minimum_effect is a risk difference and must be smaller than the 1/8 null rate')
    if type(plan['target_power']) not in (int,float) or not math.isfinite(plan['target_power']) or not .5 < plan['target_power'] < 1:
        raise ValueError('target_power must be specified in (0.5, 1)')
    if plan['status'] not in ('pilot','confirmatory'):
        raise ValueError('status must be pilot or confirmatory')
    if plan['status']=='confirmatory':
        nonempty(plan['external_registration'],'external_registration',2048)
    elif plan['external_registration'] is not None and not isinstance(plan['external_registration'],str):
        raise ValueError('external_registration must be a URL/identifier or null')
    nonempty(plan['analysis_environment'],'analysis_environment',256)
    return sha256(canonical(plan))


class CounterRandom:
    def __init__(self, seed):
        self.key=bytes.fromhex(seed); self.counter=0

    def uint64(self):
        block=hmac.new(self.key,self.counter.to_bytes(8,'big'),hashlib.sha256).digest()
        self.counter+=1
        return int.from_bytes(block[:8],'big')

    def randbelow(self,n):
        span=1<<64; limit=span-(span%n)
        while True:
            value=self.uint64()
            if value<limit: return value%n

    def shuffle(self,values):
        for i in range(len(values)-1,0,-1):
            j=self.randbelow(i+1); values[i],values[j]=values[j],values[i]


def create_allocation(plan, seed=None):
    plan_hash=validate_plan(plan)
    seed=seed or secrets.token_hex(32)
    if not isinstance(seed,str) or not re.fullmatch(r'[0-9a-f]{64}',seed):
        raise ValueError('allocation seed must be 32 revealed bytes in lowercase hex')
    rng=CounterRandom(seed)
    if plan['primary_outcome']=='direction_adjusted_bit_fraction':
        directions=['high']*((plan['blocks']+1)//2)+['low']*(plan['blocks']//2)
        rng.shuffle(directions)
    else:
        directions=['high']*plan['blocks']
    assignments=[]
    for block,direction in enumerate(directions,1):
        conditions=['control','intention']; rng.shuffle(conditions)
        for slot_in_block,condition in enumerate(conditions,1):
            assignments.append({'slot_id':f'B{block:04d}-S{slot_in_block}',
                'sequence':len(assignments)+1,'block':block,'slot_in_block':slot_in_block,'condition':condition,
                'direction':direction,'words':plan['words_per_session']})
    payload={'schema':ALLOCATION_SCHEMA,'study_id':plan['study_id'],'plan_sha256':plan_hash,
        'algorithm':'hmac-sha256-counter-reject-v1','seed_commitment':sha256(bytes.fromhex(seed)),
        'assignments':assignments}
    commitment=sha256(canonical(payload))
    return {**payload,'seed_reveal':seed,'commitment_sha256':commitment}


def verify_allocation(plan, allocation):
    plan_hash=validate_plan(plan)
    keys={'schema','study_id','plan_sha256','algorithm','seed_commitment','assignments','seed_reveal','commitment_sha256'}
    if not isinstance(allocation,dict) or allocation.keys()!=keys:
        raise ValueError('invalid allocation fields')
    if allocation['schema']!=ALLOCATION_SCHEMA or allocation['study_id']!=plan['study_id'] or allocation['plan_sha256']!=plan_hash:
        raise ValueError('allocation does not bind to this plan')
    expected=create_allocation(plan,allocation['seed_reveal'])
    if canonical(expected)!=canonical(allocation):
        raise ValueError('allocation reveal/commitment/assignments do not recompute')
    return allocation['commitment_sha256']


def append_hash_event(handle,seq,event_name,slot_id,state,details,previous):
    event={'schema':LEDGER_SCHEMA,'seq':seq,'event':event_name,'slot_id':slot_id,'state':state,
           'time_utc':datetime.now(timezone.utc).isoformat(),'previous_sha256':previous,'details':details}
    event['event_sha256']=sha256(canonical(event))
    handle.write(canonical(event)+b'\n'); handle.flush()
    import os
    os.fsync(handle.fileno())
    return event['event_sha256']


def verify_ledger(path,allocation):
    previous='0'*64; states={}; last_seq=0; details={}; last_event=''
    for line_no,line in enumerate(Path(path).read_bytes().splitlines(),1):
        event=json.loads(line,object_pairs_hook=unique_object)
        expected={'schema','seq','event','slot_id','state','time_utc','previous_sha256','details','event_sha256'}
        if not isinstance(event,dict) or event.keys()!=expected or event['schema']!=LEDGER_SCHEMA:
            raise ValueError(f'invalid ledger event on line {line_no}')
        if not isinstance(event['details'],dict) or not isinstance(event['time_utc'],str):
            raise ValueError(f'invalid ledger event metadata on line {line_no}')
        if event['seq']!=last_seq or event['previous_sha256']!=previous:
            raise ValueError(f'ledger sequence/hash-chain gap on line {line_no}')
        supplied=event['event_sha256']; payload=dict(event); del payload['event_sha256']
        if supplied!=sha256(canonical(payload)):
            raise ValueError(f'ledger hash mismatch on line {line_no}')
        slot=event['slot_id']; state=event['state']
        if slot not in {a['slot_id'] for a in allocation['assignments']}:
            raise ValueError(f'ledger references unknown allocation slot {slot}')
        if event['event']=='scheduled':
            if slot in states or state!='scheduled': raise ValueError(f'duplicate/invalid scheduled slot {slot}')
            if event['details']!={'plan_sha256':allocation['plan_sha256'],
                                  'allocation_commitment':allocation['commitment_sha256']}:
                raise ValueError(f'scheduled slot {slot} is not bound to plan/allocation')
            states[slot]=state
        elif event['event'] in ('deviation','request_issued'):
            if slot not in states or state!=states[slot]: raise ValueError('ledger annotation changed trial state')
            if event['event']=='request_issued' and (state!='started' or any(
                    prior['event']=='request_issued' for prior in details.get(slot,[]))):
                raise ValueError('request can only be issued once for a started allocation slot')
        else:
            if slot not in states or event['event']!=state or state not in TRANSITIONS[states[slot]]:
                raise ValueError(f'invalid ledger transition for {slot}: {states.get(slot)} -> {state}')
            if state=='completed' and not any(prior['event']=='request_issued' for prior in details.get(slot,[])):
                raise ValueError('cannot complete a slot without its pre-acquisition request commitment')
            states[slot]=state
        details.setdefault(slot,[]).append(event)
        previous=supplied; last_seq+=1; last_event=event['event']
    expected_slots={a['slot_id'] for a in allocation['assignments']}
    if set(states)!=expected_slots or not states:
        raise ValueError('ledger does not schedule every allocated trial exactly once')
    return states,details,previous


def initialize_ledger(path,plan,allocation):
    path=Path(path)
    if path.exists(): raise FileExistsError(f'refusing to overwrite ledger: {path}')
    verify_allocation(plan,allocation)
    path.parent.mkdir(parents=True,exist_ok=True)
    previous='0'*64
    with path.open('xb') as handle:
        for seq,assignment in enumerate(allocation['assignments']):
            previous=append_hash_event(handle,seq,'scheduled',assignment['slot_id'],'scheduled',
                {'plan_sha256':allocation['plan_sha256'],'allocation_commitment':allocation['commitment_sha256']},previous)
    return previous


def wilson_interval(successes,total,z=1.959963984540054):
    if total<=0: return [None,None]
    fraction=successes/total; scale=1+z*z/total
    center=(fraction+z*z/(2*total))/scale
    radius=z*math.sqrt(fraction*(1-fraction)/total+z*z/(4*total*total))/scale
    return [max(0.0,center-radius),min(1.0,center+radius)]


def power_projection(plan):
    validate_plan(plan)
    spec=plan['power_calculation']; alpha=float(plan['analysis']['alpha'])
    suite=simulate_design(plan,spec['replicates'],spec['seed'],spec['missing_rate'],
                          spec['fault_rate'],spec['exclusion_rate'])['monte_carlo']
    exact_resolution=(1 if plan['sidedness']!='two-sided' else 2)/(1<<plan['blocks'])
    injected=suite['injected_user_minimum_effect']
    power=injected['unconditional_rejection_rate']
    lower=injected['unconditional_wilson95'][0]
    return {'method':'paired-exact-randomization-monte-carlo-v1',
        'source_model':('Independent fair bits, actual within-pair sign-flip test, production continuous health state, and user-declared missing/fault/exclusion rates.'
            if plan['primary_outcome']=='direction_adjusted_bit_fraction' else
            'Independent uniform eight-way choices under p0=1/8, injected risk difference for intention, separate production-v1 health-stream simulation, and user-declared missing/fault/exclusion rates.'),
        'minimum_effect_user_specified':float(plan['minimum_effect']),'alpha':alpha,
        'target_power':float(plan['target_power']),'words_per_session':plan['words_per_session'],
        'bits_per_session':32*plan['words_per_session'],'planned_blocks':plan['blocks'],
        'planned_sessions':2*plan['blocks'],'minimum_attainable_p_value_without_ties':exact_resolution,
        'resolution_allows_rejection':exact_resolution<=alpha,
        'replicates':spec['replicates'],'seed':spec['seed'],
        'failure_rates':{name:spec[name] for name in ('missing_rate','fault_rate','exclusion_rate')},
        'estimated_unconditional_power':power,'power_monte_carlo_se':injected['unconditional_monte_carlo_se'],
        'power_wilson95':injected['unconditional_wilson95'],
        'estimated_conditional_power':injected['conditional_rejection_rate'],
        'estimated_null_type_i_error':suite['null']['conditional_rejection_rate'],
        'null_type_i_monte_carlo_se':suite['null']['conditional_monte_carlo_se'],
        'confirmatory_power_gate_passed':bool(exact_resolution<=alpha and lower>=plan['target_power']),
        'warning':'Monte Carlo power uses the actual discrete paired randomization test and counts any planned missing/fault/exclusion replicate as unavailable. It is conditional on the stated source model and declared failure rates; it does not establish an effect or source quality.'}


def simulate_design(plan,replicates,seed,missing_rate=0.0,fault_rate=0.0,exclusion_rate=0.0):
    validate_plan(plan)
    if not 100<=replicates<=100000 or not isinstance(seed,str) or not re.fullmatch(r'[0-9a-f]{64}',seed):
        raise ValueError('simulation requires 100..100000 replicates and a revealed 256-bit hexadecimal seed')
    rates=(missing_rate,fault_rate,exclusion_rate)
    if any(type(rate) not in (int,float) or not math.isfinite(rate) or not 0<=rate<1 for rate in rates):
        raise ValueError('failure/exclusion sensitivity rates must each be in [0,1)')
    blocks=plan['blocks']
    if blocks>12: raise ValueError('synthetic acceptance simulation is capped at 12 paired blocks for exact per-replicate randomization tests')
    if replicates*4*blocks*plan['words_per_session']*32>20_000_000:
        raise ValueError('synthetic acceptance simulation work exceeds 20 million generated bits')
    rng=random.Random(int(seed,16)); nbits=32*plan['words_per_session']; alpha=plan['analysis']['alpha']
    directions=['high']*((blocks+1)//2)+['low']*(blocks//2)
    rng.shuffle(directions)
    output={}
    for label,effect in (('null',0.0),('injected_user_minimum_effect',float(plan['minimum_effect']))):
        if label!='null' and plan['sidedness']=='less': effect=-effect
        rejected=health_rejected=analysable=significant=0
        pvalues=[]
        for _ in range(replicates):
            bad=False; health_failed=False; pairs=[]
            run=window_bits=window_ones=0; previous=None; previous_valid=False
            differences=[]
            for direction in directions:
                d=1 if direction=='high' else -1
                pair=[]
                for condition in ('control','intention'):
                    missing=rng.random()<missing_rate
                    injected_fault=rng.random()<fault_rate
                    excluded=rng.random()<exclusion_rate
                    if missing or injected_fault or excluded: bad=True
                    if missing:
                        pair.append(None)
                        continue
                    color_study=plan['primary_outcome']=='fixed_eight_way_color_hit_fraction'
                    probability=(1/8 if condition=='control' else min(1.0/8+effect,1.0)) if color_study else (
                        .5 if condition=='control' else min(1.0,max(0.0,.5+d*effect)))
                    acquisition_bit_probability=.5 if color_study else probability
                    ones=0; observed=0
                    for _word_index in range(plan['words_per_session']):
                        word=0
                        for bit_index in range(32):
                            bit=int(rng.random()<acquisition_bit_probability); word|=bit<<bit_index
                            run=run+1 if previous_valid and bit==previous else 1
                            previous=bit; previous_valid=True
                            window_bits+=1; window_ones+=bit
                            if run>=64: health_failed=True
                            if window_bits==1024:
                                if window_ones<384 or window_ones>640: health_failed=True
                                window_bits=window_ones=0
                        ones+=word.bit_count(); observed+=1
                        if health_failed: break
                    if health_failed:
                        bad=True
                        break
                    if color_study:
                        pair.append(sum(rng.random()<probability for _ in range(plan['color_outcome']['blocks']))/
                                     plan['color_outcome']['blocks'])
                    else:
                        pair.append(ones/observed if observed else None)
                if health_failed: break
                pairs.append((direction,pair))
            if health_failed: health_rejected+=1
            if bad:
                rejected+=1
                continue
            for direction,pair in pairs:
                if plan['primary_outcome']=='fixed_eight_way_color_hit_fraction':
                    differences.append(pair[1]-pair[0])
                else:
                    d=1 if direction=='high' else -1
                    control=d*(pair[0]-.5)
                    intention=d*(pair[1]-.5)
                    differences.append(intention-control)
            test=randomization_test(differences,plan['sidedness'],seed)
            p=test.get('p_value',test.get('p_value_plus_one'))
            pvalues.append(p); analysable+=1; significant+=p<=alpha
        conditional=significant/analysable if analysable else None
        unconditional=significant/replicates
        output[label]={'replicates':replicates,'analysable':analysable,
            'rejected_by_prespecified_missing_fault_or_exclusion_policy':rejected,
            'rejected_by_continuous_versioned_health_monitor':health_rejected,
            'conditional_rejection_rate':conditional,
            'conditional_monte_carlo_se':None if conditional is None else math.sqrt(conditional*(1-conditional)/analysable),
            'conditional_wilson95':wilson_interval(significant,analysable),
            'unconditional_rejection_rate':unconditional,
            'unconditional_monte_carlo_se':math.sqrt(unconditional*(1-unconditional)/replicates),
            'unconditional_wilson95':wilson_interval(significant,replicates),
            'pvalue_mean':None if not pvalues else sum(pvalues)/len(pvalues)}
    return {'type':'SYNTHETIC_STUDY_DESIGN_SIMULATION','experimental_record':False,
        'rng':'Python random.Random MT19937; seed is supplied, no lamp entropy used',
        'design':{'study_id':plan['study_id'],'blocks':blocks,'words_per_session':plan['words_per_session'],
            'alpha':alpha,'sidedness':plan['sidedness'],'minimum_effect_user_specified':plan['minimum_effect'],
            'failure_sensitivity_rates':{'missing':missing_rate,'fault':fault_rate,'exclusion':exclusion_rate},
            'stopping':'fixed words; any missing/fault/exclusion makes the study-level confirmatory statistic unavailable; no replacement'},
        'monte_carlo':output,'numeric_tolerance':1e-12,
        'health_model':'Production v1 continuous LSB-first run-64 and complete 1024-bit 384..640 window checks, state carried across sessions; a failure stops subsequent acquisitions.',
        'outcome_model':plan['primary_outcome'],
        'limits':'This ideal-bit synthetic suite does not establish source quality, a physical effect, an effect size, or external registration.'}


def t_critical_975(df):
    table=(None,12.706204736,4.302652730,3.182446305,2.776445105,2.570581836,
        2.446911851,2.364624252,2.306004135,2.262157163,2.228138852,
        2.200985160,2.178812830,2.160368656,2.144786688,2.131449546,
        2.119905299,2.109815578,2.100922040,2.093024054,2.085963447,
        2.079613845,2.073873068,2.068657610,2.063898562,2.059538553,
        2.055529439,2.051830516,2.048407142,2.045229642,2.042272456)
    if type(df) is not int or df<1: raise ValueError('paired t interval needs at least two complete blocks')
    if df<len(table): return table[df]
    z=statistics.NormalDist().inv_cdf(.975); v=float(df)
    return z+(z**3+z)/(4*v)+(5*z**5+16*z**3+3*z)/(96*v*v)+(3*z**7+19*z**5+17*z**3-15*z)/(384*v**3)


def randomization_test(differences, sidedness, seed, draws=100000):
    observed=sum(differences)/len(differences); n=len(differences)
    total=1<<n
    if n<=20:
        extreme=0
        for mask in range(total):
            value=sum(x if mask&(1<<i) else -x for i,x in enumerate(differences))/n
            if (value>=observed-1e-15 if sidedness=='greater' else
                value<=observed+1e-15 if sidedness=='less' else abs(value)>=abs(observed)-1e-15): extreme+=1
        p=extreme/total
        return {'method':'exact-paired-block-randomization-v1','permutations':total,'p_value':p,'monte_carlo_se':0.0}
    rng=CounterRandom(seed); extreme=0
    for _ in range(draws):
        value=sum(x if rng.randbelow(2) else -x for x in differences)/n
        if (value>=observed-1e-15 if sidedness=='greater' else
            value<=observed+1e-15 if sidedness=='less' else abs(value)>=abs(observed)-1e-15): extreme+=1
    p=(extreme+1)/(draws+1)
    return {'method':'monte-carlo-paired-block-randomization-v1','permutations':draws,
            'p_value_plus_one':p,'monte_carlo_se':math.sqrt(p*(1-p)/(draws+1))}


def compare_expected(expected,actual,path='$'):
    if isinstance(actual,dict):
        if not isinstance(expected,dict) or expected.keys()!=actual.keys(): raise ValueError(f'expected output structure differs at {path}')
        for key in actual: compare_expected(expected[key],actual[key],f'{path}.{key}')
    elif isinstance(actual,list):
        if not isinstance(expected,list) or len(expected)!=len(actual): raise ValueError(f'expected output list differs at {path}')
        for index,(left,right) in enumerate(zip(expected,actual)): compare_expected(left,right,f'{path}[{index}]')
    elif isinstance(actual,(int,float)) and type(actual) is not bool:
        if type(expected) not in (int,float) or not math.isfinite(expected) or abs(actual-expected)>1e-12:
            raise ValueError(f'expected output numeric tolerance exceeded at {path}')
    elif expected!=actual: raise ValueError(f'expected output differs at {path}')


def verify_bundle(bundle):
    bundle=Path(bundle)
    plan=load_json(bundle/'plan.json'); allocation=load_json(bundle/'allocation.json')
    plan_hash=validate_plan(plan); commitment=verify_allocation(plan,allocation)
    projection=power_projection(plan)
    if plan['status']=='confirmatory' and not projection['confirmatory_power_gate_passed']:
        raise ValueError('confirmatory plan fails exact resolution or its versioned power lower-bound gate')
    if canonical(load_json(bundle/'power_plan.json'))!=canonical(projection):
        raise ValueError('saved power/sample-size calculation does not match the locked plan')
    apparatus=bundle/'apparatus_manifest.json'
    if not apparatus.is_file() or file_sha256(apparatus)!=plan['apparatus']['manifest_sha256']:
        raise ValueError('bundled apparatus manifest is missing or hash-mismatched')
    states,events,ledger_sha=verify_ledger(bundle/'ledger.ndjson',allocation)
    expected_roots={'plan.json','allocation.json','ledger.ndjson','power_plan.json','apparatus_manifest.json',
                    'README.md','LICENSE','source_manifest.json'}
    actual_files=set()
    for path in bundle.rglob('*'):
        if path.is_symlink(): raise ValueError(f'bundle contains forbidden symlink: {path.relative_to(bundle)}')
        if path.is_file():
            relative=path.relative_to(bundle).as_posix(); actual_files.add(relative)
            if relative=='results.json': continue
            if relative not in expected_roots and not relative.startswith(('exports/','requests/','source/')):
                raise ValueError(f'unexpected/private file in reproducibility bundle: {relative}')
    if not expected_roots<=actual_files: raise ValueError('bundle missing a required plan/allocation/ledger/apparatus file')
    bundle_files={name:file_sha256(bundle/name) for name in sorted(actual_files) if name!='results.json'}
    source_manifest=load_json(bundle/'source_manifest.json')
    if source_manifest.get('schema')!='open-mind-lamp-analysis-source-v1':
        raise ValueError('bundled analysis source hashes do not match source manifest')
    source_hashes=source_manifest.get('files',{})
    expected_source_files={name for name in bundle_files if name.startswith('source/') or
                           name in ('LICENSE','apparatus_manifest.json')}
    if set(source_hashes)!=expected_source_files:
        raise ValueError('bundle source manifest inventory mismatch: '
            f'missing={sorted(expected_source_files-set(source_hashes))}; '
            f'extra={sorted(set(source_hashes)-expected_source_files)}')
    if any(name not in bundle_files or bundle_files[name]!=digest for name,digest in source_hashes.items()):
        raise ValueError('bundled source checksum mismatch')
    if (file_sha256(Path(__file__))!=source_hashes.get('source/analysis/src/study.py') or
            file_sha256(Path(__file__).with_name('analyze.py'))!=source_hashes.get('source/analysis/src/analyze.py')):
        raise ValueError('running analysis code differs from the bundled sources; run analysis/study.py from the bundle')
    assignments={a['slot_id']:a for a in allocation['assignments']}
    trial_reports={}; accounting={key:0 for key in ('scheduled','started','completed','failed','aborted','missing','excluded')}
    attempt_records={}
    for slot_events in events.values():
        for event in slot_events:
            if event['event'] in accounting: accounting[event['event']]+=1
    for slot,state in states.items():
        assignment=next(a for a in allocation['assignments'] if a['slot_id']==slot)
        start_events=[e for e in events[slot] if e['event']=='started']
        if start_events:
            expected_assignment={k:assignment[k] for k in ('sequence','condition','direction','block','words')}
            if start_events[0]['details'].get('assignment')!=expected_assignment:
                raise ValueError(f'start event does not match committed allocation for {slot}')
        elif state not in ('scheduled','missing','aborted'):
            raise ValueError(f'terminal state {state} for {slot} requires a ledgered started event')
        request_events=[e for e in events[slot] if e['event']=='request_issued']
        if request_events:
            request_name=request_events[0]['details'].get('request_file')
            if request_name!=f'requests/{slot}.json' or file_sha256(bundle/request_name)!=request_events[0]['details'].get('request_sha256'):
                raise ValueError(f'committed API request is missing or changed for {slot}')
        export_events=[event for event in events[slot] if event['details'].get('export_file')]
        saved_export=None
        if export_events:
            export_event=export_events[-1]
            filename=export_event['details']['export_file']
            if (not isinstance(filename,str) or PurePath(filename).name!=filename or filename!=(slot+'.ndjson')):
                raise ValueError(f'unsafe export filename recorded for slot {slot}')
            export_path=bundle/'exports'/filename
            if file_sha256(export_path)!=export_event['details'].get('export_sha256'):
                raise ValueError(f'export hash mismatch for {slot}')
            saved_export={'file':filename,'sha256':export_event['details']['export_sha256'],
                          'event':export_event['event'],'audit_valid':False}
            try:
                export_report,_=analyze.audit(export_path)
                saved_export.update(audit_valid=True,session_id=export_report['id'],
                    reason=export_report['reason'],count=export_report['count'],
                    acquisition_fault=export_report['acquisition_fault'],
                    health_consistent=export_report['health_consistent'],
                    finalization_complete=export_report['finalization_complete'])
            except (ValueError,KeyError,TypeError) as error:
                saved_export['audit_error']=str(error)
        attempt_records[slot]={'state':state,'condition':assignment['condition'],
            'direction':assignment['direction'],'block':assignment['block'],
            'events':[event['event'] for event in events[slot]],'saved_export':saved_export}
        if state!='completed': continue
        completed=[e for e in events[slot] if e['event']=='completed'][-1]
        filename=completed['details'].get('export_file')
        if saved_export is None or saved_export['event']!='completed' or filename!=saved_export['file']:
            raise ValueError(f'completed slot has no archived export: {slot}')
        path=bundle/'exports'/filename
        if not saved_export['audit_valid']:
            raise ValueError(f'completed export is structurally invalid for {slot}: {saved_export.get("audit_error")}')
        report,_=analyze.audit(path)
        assign=assignments[slot]
        verify_export(plan,plan_hash,commitment,slot,assign,report)
        trial_reports[slot]=report
    firmware_identities={canonical({'firmware':r['firmware'],'source_commit':r['provenance']['source_commit'],
        'source_dirty':r['provenance']['source_dirty'],'firmware_elf_sha256':r['provenance']['firmware_elf_sha256'],
        'sdk_commit':r['provenance']['sdk_commit'],'dependency_lock_sha256':r['provenance']['dependency_lock_sha256'],
        'build_config_sha256':r['provenance']['build_config_sha256']}).decode():
        {'firmware':r['firmware'],'source_commit':r['provenance']['source_commit'],
        'source_dirty':r['provenance']['source_dirty'],'firmware_elf_sha256':r['provenance']['firmware_elf_sha256'],
        'sdk_commit':r['provenance']['sdk_commit'],'dependency_lock_sha256':r['provenance']['dependency_lock_sha256'],
        'build_config_sha256':r['provenance']['build_config_sha256']} for r in trial_reports.values()}
    if len(firmware_identities)>1:
        raise ValueError('completed exports do not share one firmware/source/SDK/dependency/config identity')
    bundle_synthetic=any(r.get('synthetic_data',False) for r in trial_reports.values())
    complete_bundle=(len(trial_reports)==2*plan['blocks'] and
                     all(state=='completed' for state in states.values()))
    eligibility_reason=('synthetic_fixture_data' if bundle_synthetic else
        'pilot_plan' if plan['status']=='pilot' else
        'incomplete_or_failed_attempts' if not complete_bundle else
        'external_registration_and_acquisition_origin_not_independently_authenticated')
    result={'schema':'open-mind-lamp-study-results-v1','study_id':plan['study_id'],
        'study_bundle_verified':True,'inferentially_eligible':False,
        'inferential_eligibility_reason':eligibility_reason,
        'plan_sha256':plan_hash,'allocation_commitment_sha256':commitment,
        'ledger_sha256':ledger_sha,'attempt_accounting':accounting,
        'attempts':attempt_records,
        'bundle_file_sha256':bundle_files,'bundle_inventory_sha256':sha256(canonical(bundle_files)),
        'analysis_environment':{'python':sys.version.split()[0],
            'analyzer_sha256':file_sha256(Path(__file__).with_name('analyze.py')),
            'study_tool_sha256':file_sha256(__file__)},
        'firmware_build_identities':[firmware_identities[k] for k in sorted(firmware_identities)],
        'export_sha256':{slot:next(e['details']['export_sha256'] for e in reversed(events[slot]) if e['event']=='completed') for slot in trial_reports},
        'session_accounting':{slot:{'condition':assignments[slot]['condition'],
            'palette_score':report.get('palette_score'),
            'direction':assignments[slot]['direction'],'block':assignments[slot]['block'],
            'reason':report['reason'],'raw_samples':report['count'],'planned_samples':report['planned_samples'],
            'attempts':report['attempts'],'rejected_reads':report['rejected_reads'],
            'missed_slots':report['missed_slots'],'health_consistent':report['health_consistent'],
            'acquisition_fault':report['acquisition_fault'],'finalization_complete':report['finalization_complete'],
            'ones':report['statistics']['ones'],'bits':report['statistics']['bits'],
            'color_outcome':None if report.get('color_outcome') is None else {
                'hits':report['color_outcome']['hits'],'scheduled_blocks':report['color_outcome']['scheduled_blocks'],
                'risk_difference_vs_one_eighth':report['color_outcome']['statistics']['risk_difference'],
                'p_value_exact_single_session':report['color_outcome']['statistics']['p_value_exact'],
                'wilson95_risk_difference':report['color_outcome']['statistics']['wilson95_risk_difference']}}
            for slot,report in trial_reports.items()},
        'status':plan['status'],'planned_blocks':plan['blocks'],
        'verified_completed_slots':len(trial_reports),'analysis':None,
        'synthetic_data':any(r.get('synthetic_data',False) for r in trial_reports.values()),
        'numeric_tolerance':1e-12}
    if len(trial_reports)!=2*plan['blocks'] or any(state!='completed' for state in states.values()):
        result['analysis_note']='Incomplete/missing/failed/excluded attempts remain in the ledger; no confirmatory statistic computed.'
        expected_path=bundle/'results.json'
        if expected_path.is_file(): compare_expected(load_json(expected_path),result)
        return result
    timeline=sorted(trial_reports,key=lambda slot:assignments[slot]['sequence'])
    for earlier,later in zip(timeline,timeline[1:]):
        before,after=trial_reports[earlier],trial_reports[later]
        if before['provenance']['boot_id']!=after['provenance']['boot_id']:
            raise ValueError('boot boundary between confirmatory sessions; retain as deviation, do not pool')
        pause_us=after['start_us']-before['end_us']
        if pause_us<plan['inter_session_pause_seconds']*1_000_000:
            raise ValueError(f'inter-session pause/order rule violated between {earlier} and {later}')
        final_health=before['health_final_state']; initial_health=after['health_initial_state']
        if initial_health['words']<final_health['words'] or initial_health['ones']<final_health['ones']:
            raise ValueError('continuous health counters reset/backtracked across sessions')
    by_block={}
    for slot,report in trial_reports.items():
        assignment=assignments[slot]
        if plan['primary_outcome']=='fixed_eight_way_color_hit_fraction':
            score=(report['color_outcome']['hits']/report['color_outcome']['scheduled_blocks'])-1/8
        else:
            d=1 if assignment['direction']=='high' else -1
            score=d*(report['statistics']['fraction']-.5)
        by_block.setdefault(assignment['block'],{})[assignment['condition']]=score
    if any(set(pair)!={'control','intention'} for pair in by_block.values()):
        raise ValueError('Each randomized block must contain exactly one control and one intention outcome')
    differences=[pair['intention']-pair['control'] for _,pair in sorted(by_block.items())]
    mean=sum(differences)/len(differences)
    variance=sum((x-mean)**2 for x in differences)/(len(differences)-1) if len(differences)>1 else None
    half=None if variance is None else t_critical_975(len(differences)-1)*math.sqrt(variance/len(differences))
    test=randomization_test(differences,plan['sidedness'],allocation['seed_reveal'])
    color_study=plan['primary_outcome']=='fixed_eight_way_color_hit_fraction'
    result['analysis']={'method':('paired-color-hit-fraction-randomization-v1' if color_study else
                                 'paired-direction-adjusted-session-randomization-v1'),
        'score_definition':('hits/scheduled_color_choices - 1/8; compare intention minus control' if color_study else
                            'direction*(ones/bits - 0.5), high=+1, low=-1'),
        'color_target_index':plan['color_outcome']['target_index'] if color_study else None,
        'color_null_probability':1/8 if color_study else None,
        'mean_intention_minus_control':mean,'paired_t95_interval':None if half is None else [mean-half,mean+half],
        'paired_t95_method':'paired-t95-table-then-asymptotic-v1',
        'paired_t95_interval_status':'estimable' if half is not None else 'not_estimable_below_two_blocks',
        'block_differences':differences,'randomization_test':test,
        'interpretation':('SYNTHETIC test only; this is not a genuine acquisition or experimental result.'
            if result['synthetic_data'] else
            ('Pilot randomization check; do not treat as confirmatory.' if plan['status']=='pilot' else
            'Computed for the locked allocation; external registration and participant masking are not independently authenticated. Hashes do not authenticate acquisition or timestamp registration.'))}
    expected_path=bundle/'results.json'
    if expected_path.is_file(): compare_expected(load_json(expected_path),result)
    return result


def verify_export(plan,plan_hash,commitment,slot,assignment,report):
    if (report.get('reason')!='completed' or not report.get('raw_count_complete') or
            not report.get('schedule_complete') or report.get('count')!=plan['words_per_session'] or
            report.get('planned_samples')!=plan['words_per_session']):
        raise ValueError(f'export did not complete the fixed planned word/attempt budget for slot {slot}')
    study=report.get('study'); provenance=report.get('provenance')
    synthetic=bool(isinstance(provenance,dict) and provenance.get('synthetic_data'))
    expected_status=('synthetic_test' if synthetic else
        ('locked_confirmatory' if plan['status']=='confirmatory' else 'locked_pilot'))
    if (report['schema']!=2 or report['condition']!=assignment['condition'] or
            report['direction']!=assignment['direction'] or report['planned_samples']!=plan['words_per_session'] or
            report['protocol']!=plan['protocol_id'] or not isinstance(study,dict) or
            study.get('status')!=expected_status or study.get('study_id')!=plan['study_id'] or
            study.get('plan_sha256')!=plan_hash or study.get('allocation_id')!=slot or
            study.get('allocation_sha256')!=commitment):
        raise ValueError(f'export does not reconcile with locked plan/allocation slot {slot}')
    if report['acquisition_fault'] or not report['health_consistent'] or not report['finalization_complete']:
        raise ValueError(f'faulted, unhealthy, or unfinalized export cannot be confirmatory: {slot}')
    if synthetic and plan['status']!='pilot':
        raise ValueError('synthetic fixtures cannot be used for confirmatory data collection')
    if report.get('visual_policy') is not None:
        raise ValueError('Visual output interventions are not supported by locked study plans')
    if (not report['provenance_complete'] and not synthetic) or not isinstance(provenance,dict):
        raise ValueError(f'incomplete/dirty provenance cannot be confirmatory: {slot}')
    apparatus=plan['apparatus']
    if (report['settings']!=apparatus['settings'] or
            provenance['physical_model']!=apparatus['board_model'] or
            provenance['pcb_revision_observed']!=apparatus['pcb_revision'] or
            report['firmware']!=apparatus['firmware_version']):
        raise ValueError(f'apparatus/settings/firmware mismatch for {slot}')
    if plan['primary_outcome']=='fixed_eight_way_color_hit_fraction':
        color=report.get('color_outcome'); protocol=plan['color_outcome']
        if (not isinstance(color,dict) or not color.get('exact_score_computable') or
                color.get('palette_version')!=protocol['palette_version'] or
                color.get('target_index')!=protocol['target_index'] or
                color.get('sidedness')!=protocol['sidedness'] or
                color.get('scheduled_blocks')!=protocol['blocks'] or
                color.get('words_per_block')!=protocol['words_per_block'] or
                color.get('recorded_choices')!=protocol['blocks'] or color.get('missed_choices')!=0):
            raise ValueError(f'export does not contain every scheduled valid color choice for {slot}')
    elif report.get('color_outcome') is not None:
        raise ValueError(f'bit-fraction study received fixed-color protocol data in slot {slot}')


def main():
    parser=argparse.ArgumentParser(description=__doc__); sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('validate'); p.add_argument('plan',type=Path)
    p=sub.add_parser('power'); p.add_argument('plan',type=Path)
    p=sub.add_parser('simulate'); p.add_argument('plan',type=Path); p.add_argument('--replicates',type=int,default=1000); p.add_argument('--seed',required=True); p.add_argument('--missing-rate',type=float,default=0.0); p.add_argument('--fault-rate',type=float,default=0.0); p.add_argument('--exclusion-rate',type=float,default=0.0)
    p=sub.add_parser('allocate'); p.add_argument('plan',type=Path); p.add_argument('--output',required=True,type=Path); p.add_argument('--seed')
    p=sub.add_parser('init-bundle'); p.add_argument('plan',type=Path); p.add_argument('--apparatus',required=True,type=Path); p.add_argument('--directory',required=True,type=Path); p.add_argument('--seed')
    p=sub.add_parser('verify-bundle'); p.add_argument('bundle',type=Path); p.add_argument('--output',type=Path)
    p=sub.add_parser('record'); p.add_argument('bundle',type=Path); p.add_argument('--slot',required=True); p.add_argument('--state',required=True,choices=('started','completed','failed','aborted','missing','excluded','deviation')); p.add_argument('--session-id'); p.add_argument('--export',type=Path); p.add_argument('--note',default='')
    p=sub.add_parser('api-request'); p.add_argument('bundle',type=Path); p.add_argument('--slot',required=True)
    args=parser.parse_args()
    try:
        if args.command=='validate':
            plan=load_json(args.plan); print(json.dumps({'study_id':plan['study_id'],'plan_sha256':validate_plan(plan),'status':plan['status']},indent=2))
        elif args.command=='power': print(json.dumps(power_projection(load_json(args.plan)),indent=2,allow_nan=False))
        elif args.command=='simulate':
            print(json.dumps(simulate_design(load_json(args.plan),args.replicates,args.seed,
                args.missing_rate,args.fault_rate,args.exclusion_rate),indent=2,allow_nan=False))
        elif args.command=='allocate':
            plan=load_json(args.plan); allocation=create_allocation(plan,args.seed)
            out=args.output
            if out.exists(): raise FileExistsError(f'refusing to overwrite allocation: {out}')
            out.parent.mkdir(parents=True,exist_ok=True)
            with out.open('x',encoding='utf-8') as h: json.dump(allocation,h,indent=2,allow_nan=False); h.write('\n')
            print(json.dumps({'output':str(out),'commitment_sha256':allocation['commitment_sha256'],'slots':len(allocation['assignments'])},indent=2))
        elif args.command=='init-bundle':
            plan=load_json(args.plan); digest=validate_plan(plan)
            apparatus=Path(args.apparatus)
            if file_sha256(apparatus)!=plan['apparatus']['manifest_sha256']:
                raise ValueError('apparatus manifest hash does not match plan')
            if args.directory.exists(): raise FileExistsError(f'refusing to overwrite bundle directory: {args.directory}')
            projection=power_projection(plan)
            if plan['status']=='confirmatory' and not projection['confirmatory_power_gate_passed']:
                raise ValueError('confirmatory plan fails exact resolution or its versioned power lower-bound gate; increase planned blocks/words or classify as pilot')
            args.directory.mkdir(parents=True)
            allocation=create_allocation(plan,args.seed)
            (args.directory/'exports').mkdir()
            (args.directory/'requests').mkdir()
            (args.directory/'plan.json').write_text(json.dumps(plan,indent=2,allow_nan=False)+'\n')
            (args.directory/'allocation.json').write_text(json.dumps(allocation,indent=2,allow_nan=False)+'\n')
            (args.directory/'power_plan.json').write_text(json.dumps(projection,indent=2,allow_nan=False)+'\n')
            (args.directory/'source').mkdir()
            source_hashes={}
            if REPOSITORY_ROOT is None or not (REPOSITORY_ROOT/'LICENSE').is_file():
                raise ValueError('project license not found for this reproducibility bundle')
            import_files=['LICENSE','THIRD_PARTY_NOTICES.md','VERSION','README.md',
                'docs/experiments.md','docs/statistics.md','docs/study-workflow.md',
                'docs/color-modes.md','docs/build-reproducibility.md','docs/api.md','docs/validation.md',
                'analysis/src/study.py',
                'firmware/CMakeLists.txt','firmware/dependencies.lock',
                'firmware/partitions.csv','firmware/sdkconfig.defaults','tools/build.sh','tools/common.sh',
                'tools/test.sh','tools/test-web.sh','tools/collect_trace.py','.github/workflows/test.yml',
                'hardware/enclosures/LICENSE.txt','hardware/enclosures/manifest.json',
                'hardware/enclosures/apparatus_manifest.json','hardware/enclosures/physical_status.json']
            tracked=subprocess.run(['git','-C',str(REPOSITORY_ROOT),'ls-files','--','firmware/main','firmware/test','web','analysis/src','analysis/tests'],
                check=True,capture_output=True,text=True).stdout.splitlines()
            untracked=subprocess.run(['git','-C',str(REPOSITORY_ROOT),'ls-files','--others','--exclude-standard','--',
                'firmware/main','firmware/test','web','analysis/src','analysis/tests'],
                check=True,capture_output=True,text=True).stdout.splitlines()
            import_files.extend(tracked+untracked)
            for relative in sorted(set(import_files)):
                source=REPOSITORY_ROOT/relative
                if not source.is_file() or source.is_symlink(): raise ValueError(f'missing/unsafe reproducibility source: {relative}')
                if relative=='README.md': destination=args.directory/'source/project_README.md'
                elif relative=='LICENSE': destination=args.directory/'LICENSE'
                else: destination=args.directory/'source'/relative
                destination.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(source,destination)
                source_hashes[destination.relative_to(args.directory).as_posix()]=file_sha256(destination)
            shutil.copyfile(apparatus,args.directory/'apparatus_manifest.json')
            source_hashes['apparatus_manifest.json']=file_sha256(args.directory/'apparatus_manifest.json')
            (args.directory/'README.md').write_text(
                '# Open Mind Lamp reproducibility bundle\n\n'
                'Verify the archived inputs and recompute results offline with:\n\n'
                '`python3 source/analysis/src/study.py verify-bundle . --output /tmp/study-results.json`\n\n'
                'The bundle contains complete tracked firmware/web/analysis source, exact standard-library analysis scripts, locked plan, committed/revealed allocation, '
                'append-only attempt ledger, apparatus manifest and raw exports. Do not clear/delete board records until '
                'their exported copies have been verified. Study/allocation hashes are tamper-evident only relative to a '
                'trusted reference; they are not a trusted timestamp or acquisition authentication.\n')
            source_manifest={'schema':'open-mind-lamp-analysis-source-v1','python_minimum':'3.10',
                'python_used_to_create':sys.version.split()[0],'dependencies':'Python standard library only',
                'source_git_commit':subprocess.run(['git','-C',str(REPOSITORY_ROOT),'rev-parse','HEAD'],
                    check=True,capture_output=True,text=True).stdout.strip(),
                'source_dirty':bool(subprocess.run(['git','-C',str(REPOSITORY_ROOT),'status','--porcelain'],
                    check=True,capture_output=True,text=True).stdout.strip()),
                'files':source_hashes}
            (args.directory/'source_manifest.json').write_text(json.dumps(source_manifest,indent=2)+'\n')
            initialize_ledger(args.directory/'ledger.ndjson',plan,allocation)
            print(json.dumps({'bundle':str(args.directory),'plan_sha256':digest,'allocation_commitment_sha256':allocation['commitment_sha256']},indent=2))
        elif args.command=='record':
            bundle=args.bundle; plan=load_json(bundle/'plan.json'); allocation=load_json(bundle/'allocation.json')
            verify_allocation(plan,allocation); states,events,prev=verify_ledger(bundle/'ledger.ndjson',allocation)
            if args.slot not in states: raise ValueError('unknown allocation slot')
            current=states[args.slot]
            new_state=current if args.state=='deviation' else args.state
            if args.state!='deviation' and args.state not in TRANSITIONS[current]:
                raise ValueError(f'invalid attempt transition {current} -> {args.state}')
            detail={'note':args.note}
            assignment=next(a for a in allocation['assignments'] if a['slot_id']==args.slot)
            if args.state=='started':
                detail['assignment']={k:assignment[k] for k in ('sequence','condition','direction','block','words')}
            if args.state=='completed':
                if not any(e['event']=='request_issued' for e in events[args.slot]):
                    raise ValueError('issue/ledger the allocation-specific API request before recording a completion')
                if not args.export: raise ValueError('completed requires --export to the verified saved copy')
                report,_=analyze.audit(args.export)
                if report['id']!=args.session_id and args.session_id is not None:
                    raise ValueError('provided session ID does not match export')
                verify_export(plan,validate_plan(plan),verify_allocation(plan,allocation),args.slot,assignment,report)
                dest=archive_export(bundle,args.slot,args.export)
                detail.update(export_file=dest.name,export_sha256=file_sha256(dest),session_id=report['id'])
            elif args.export:
                dest=archive_export(bundle,args.slot,args.export)
                detail.update(export_file=dest.name,export_sha256=file_sha256(dest))
                try:
                    failed_report,_=analyze.audit(dest)
                    detail['session_id']=failed_report['id']
                except (ValueError,KeyError,TypeError) as error:
                    detail['export_audit_error']=str(error)
            with (bundle/'ledger.ndjson').open('ab') as handle:
                append_hash_event(handle,sum(len(v) for v in events.values()),args.state,args.slot,new_state,detail,prev)
            print(json.dumps({'slot':args.slot,'state':new_state},indent=2))
        elif args.command=='api-request':
            bundle=args.bundle; plan=load_json(bundle/'plan.json'); allocation=load_json(bundle/'allocation.json')
            commitment=verify_allocation(plan,allocation); states,events,prev=verify_ledger(bundle/'ledger.ndjson',allocation)
            if states.get(args.slot)!='started': raise ValueError('slot must be recorded started before creating its API request')
            started=[e for e in events[args.slot] if e['event']=='started']
            assignment=next(a for a in allocation['assignments'] if a['slot_id']==args.slot)
            if not started or started[-1]['details'].get('assignment')!={k:assignment[k] for k in ('sequence','condition','direction','block','words')}:
                raise ValueError('ledger start event does not match committed allocation')
            request={'condition':assignment['condition'],'direction':assignment['direction'],
                'protocol':plan['protocol_id'],'samples':plan['words_per_session'],
                'study':{'status':'locked_confirmatory' if plan['status']=='confirmatory' else 'locked_pilot',
                    'study_id':plan['study_id'],'plan_sha256':validate_plan(plan),
                    'allocation_id':args.slot,'allocation_sha256':commitment}}
            if plan['primary_outcome']=='fixed_eight_way_color_hit_fraction':
                color=plan['color_outcome']
                request['color_outcome']={key:color[key] for key in
                    ('schema','blocks','words_per_block','target_index','palette_version','mapping','sidedness')}
            request_dir=bundle/'requests'; request_dir.mkdir(exist_ok=True)
            request_path=request_dir/(args.slot+'.json')
            already=[e for e in events[args.slot] if e['event']=='request_issued']
            if len(already)>1: raise ValueError('multiple request_issued events exist for this slot; preserve ledger and investigate')
            request['client_utc']=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
            if request_path.exists():
                if request_path.is_symlink(): raise ValueError('refusing symlinked API request; preserve it and investigate')
                saved=load_json(request_path)
                if saved.keys()!=request.keys(): raise ValueError('existing request file has unsupported fields; preserve it and investigate')
                for key in request.keys()-{'client_utc'}:
                    if saved.get(key)!=request[key]: raise ValueError('existing request file conflicts with allocation; preserved without overwrite')
                timestamp=saved.get('client_utc')
                if not isinstance(timestamp,str) or not timestamp.endswith('Z'):
                    raise ValueError('existing request timestamp is malformed; preserve it and investigate')
                try: parsed_timestamp=datetime.fromisoformat(timestamp[:-1]+'+00:00')
                except ValueError as error: raise ValueError('existing request timestamp is malformed; preserve it and investigate') from error
                if parsed_timestamp.utcoffset()!=timezone.utc.utcoffset(parsed_timestamp):
                    raise ValueError('existing request timestamp is not UTC; preserve it and investigate')
                request=saved
            elif already:
                raise ValueError('ledger records an issued request but its exact file is missing; do not regenerate it')
            else:
                request['client_utc']=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
                with request_path.open('x',encoding='utf-8') as handle:
                    json.dump(request,handle,indent=2,allow_nan=False); handle.write('\n'); handle.flush()
                    import os
                    os.fsync(handle.fileno())
            request_hash=file_sha256(request_path)
            if already:
                if (already[-1]['details'].get('request_file')!=request_path.relative_to(bundle).as_posix() or
                        already[-1]['details'].get('request_sha256')!=request_hash):
                    raise ValueError('ledger request hash does not match the preserved request file')
                print(json.dumps({'request_file':str(request_path),'already_issued':True},indent=2))
            else:
                with (bundle/'ledger.ndjson').open('ab') as handle:
                    append_hash_event(handle,sum(len(v) for v in events.values()),'request_issued',args.slot,'started',
                        {'request_sha256':request_hash,'request_file':request_path.relative_to(bundle).as_posix()},prev)
                print(json.dumps({'request_file':str(request_path),'already_issued':False},indent=2))
        else:
            result=verify_bundle(args.bundle)
            text=json.dumps(result,indent=2,allow_nan=False)
            if args.output:
                if args.output.exists(): raise FileExistsError(f'refusing to overwrite results: {args.output}')
                args.output.parent.mkdir(parents=True,exist_ok=True)
                with args.output.open('x',encoding='utf-8') as h: h.write(text+'\n')
            print(text)
    except (OSError,ValueError,KeyError,TypeError) as error:
        print(f'Study workflow failed: {error}',file=sys.stderr); return 1
    return 0


if __name__=='__main__': sys.exit(main())
