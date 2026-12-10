#!/usr/bin/env python3
"""Audit Open Mind Lamp NDJSON trials and compute independently reproducible statistics.

Only the Python standard library is required. P-values assume independent fair bits;
they do not measure the probability of a hypothesis or establish causation.
"""
import argparse
import csv
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import sys


def binomial_lower(n, k):
    """P[X <= k], X ~ Binomial(n, .5), stable log PMF + recurrence sum."""
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    if k >= n / 2:
        return max(0.0, 1.0 - binomial_lower(n, n - k - 1))
    log_p = math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) - n * math.log(2)
    term = total = 1.0
    for j in range(k, 0, -1):
        term *= j / (n - j + 1)
        total += term
        if term < total * 1e-16:
            break
    return min(1.0, math.exp(log_p) * total)


def statistics(n, ones, direction='high'):
    if n <= 0 or not 0 <= ones <= n or direction not in ('high', 'low'):
        raise ValueError('Invalid bit counts or direction')
    p = ones / n
    z = (ones - n / 2) / math.sqrt(n / 4)
    z95 = 1.959963984540054
    d = 1 + z95 * z95 / n
    center = (p + z95 * z95 / (2 * n)) / d
    half = z95 * math.sqrt(p * (1 - p) / n + z95 * z95 / (4 * n * n)) / d
    return dict(bits=n, ones=ones, fraction=p, z=z,
                p_two_sided=min(1.0, 2 * binomial_lower(n, min(ones, n - ones))),
                p_predeclared_one_sided=binomial_lower(n, n - ones if direction == 'high' else ones),
                wilson95=[center - half, center + half])


def binomial_lower_probability(n, k, probability):
    """Exact lower tail for Binomial(n,p), evaluated from a log-PMF recurrence."""
    if k<0: return 0.0
    if k>=n: return 1.0
    if not 0<probability<1: raise ValueError('probability must be in (0,1)')
    if k>n*probability:
        return max(0.0,1.0-binomial_lower_probability(n,n-k-1,1-probability))
    log_term=(math.lgamma(n+1)-math.lgamma(k+1)-math.lgamma(n-k+1)+
              k*math.log(probability)+(n-k)*math.log1p(-probability))
    term=total=1.0
    for j in range(k,0,-1):
        term*=j/(n-j+1)*(1-probability)/probability
        total+=term
        if term<total*1e-16: break
    return min(1.0,math.exp(log_term)*total)


def color_binomial_statistics(n,hits,sidedness,target_probability=1/8):
    if n<=0 or type(hits) is not int or not 0<=hits<=n or sidedness not in ('greater','less','two-sided'):
        raise ValueError('Invalid fixed color choice hit counts or sidedness')
    lower=binomial_lower_probability(n,hits,target_probability)
    upper=binomial_lower_probability(n,n-hits,1-target_probability)
    p={'greater':upper,'less':lower,'two-sided':min(1.0,2*min(lower,upper))}[sidedness]
    fraction=hits/n; z=1.959963984540054
    d=1+z*z/n
    center=(fraction+z*z/(2*n))/d
    half=z*math.sqrt(fraction*(1-fraction)/n+z*z/(4*n*n))/d
    return {'choices':n,'hits':hits,'hit_fraction':fraction,'null_probability':target_probability,
        'risk_difference':fraction-target_probability,'p_value_exact':p,
        'wilson95_hit_fraction':[center-half,center+half],
        'wilson95_risk_difference':[center-half-target_probability,center+half-target_probability],
        'method':'fixed-eight-way-exact-binomial-v1'}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def integer(value, low=0, high=2**63 - 1):
    return type(value) is int and low <= value <= high


def observed_health_contradiction(samples):
    """Only flag 64-bit runs guaranteed by observed words; schema 1 lacks window phase."""
    run = 0
    previous = None
    for sample in samples:
        word = sample['word']
        for bit_index in range(32):
            bit = (word >> bit_index) & 1
            run = run + 1 if previous == bit else 1
            previous = bit
            if run >= 64:
                return True
    return False


SETTINGS_SCHEMA_1 = {
    'brightness': (float, 0, 0.125), 'saturation': (float, 0, 1),
    'sensitivity': (float, 0, 5), 'smoothing_ms': (float, 0, 30000),
    'starting_hue': (float, 0, 360), 'sample_hz': (int, 1, 100),
    'accumulation_ms': (int, 10, 60000), 'frame_hz': (int, 5, 60),
    'pixel': (int, 0, 63), 'gain_red': (float, 0.25, 2),
    'gain_green': (float, 0.25, 2), 'gain_blue': (float, 0.25, 2),
    'mode': (int, 0, 6),
}
BOOL_SETTINGS_SCHEMA_1 = {'enabled', 'rgb_order', 'channel_order_confirmed'}
COLOR_NAMES_V1 = ('red','orange','yellow','green','cyan','blue','purple','magenta')


def named_palette_name(index):
    return COLOR_NAMES_V1[index]


def validate_settings(settings, max_mode=6):
    expected = set(SETTINGS_SCHEMA_1) | BOOL_SETTINGS_SCHEMA_1
    try:
        from palette_dynamics import DEFAULTS, validate as validate_palette
    except ModuleNotFoundError:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from palette_dynamics import DEFAULTS, validate as validate_palette
    if max_mode>=9 and isinstance(settings, dict) and set(DEFAULTS) & settings.keys():
        validate_palette(settings)
        expected |= set(DEFAULTS)
    if not isinstance(settings, dict):
        raise ValueError('Invalid schema-1 settings: expected object')
    missing = expected - settings.keys()
    extra = settings.keys() - expected
    if missing:
        raise ValueError('Incomplete schema-1 settings: ' + ', '.join(sorted(missing)))
    if extra:
        raise ValueError('Invalid schema-1 settings fields: ' + ', '.join(sorted(extra)))
    for key, value in SETTINGS_SCHEMA_1.items():
        primitive, low, high = value
        if key=='mode': high=max_mode
        actual = settings[key]
        if (type(actual) not in (int, float) if primitive is float else type(actual) is not int):
            raise ValueError(f'Invalid schema-1 setting type: {key}')
        if not math.isfinite(actual) or not low <= actual <= high or (key == 'starting_hue' and actual >= 360):
            raise ValueError(f'Invalid schema-1 setting range: {key}')
    for key in BOOL_SETTINGS_SCHEMA_1:
        if type(settings[key]) is not bool:
            raise ValueError(f'Invalid schema-1 setting type: {key}')


def validate_utc(value):
    if not isinstance(value, str) or not value or len(value) > 32:
        raise ValueError('Invalid schema-1 client_utc')
    try:
        parsed = datetime.fromisoformat(value[:-1] + '+00:00' if value.endswith('Z') else value)
    except ValueError:
        raise ValueError('Invalid schema-1 client_utc timestamp') from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError('Schema-1 client_utc must include a timezone')


def validate_health_initial(state):
    required = {'algorithm', 'words', 'ones', 'run', 'window_bits', 'window_ones',
                'last_valid', 'last_bit', 'failed'}
    if not isinstance(state, dict) or state.keys() != required:
        raise ValueError('Invalid or incomplete schema-2 initial health state')
    if state['algorithm'] != 'health-v1-lsb-window-1024-run-64-balance-384-640':
        raise ValueError('Unsupported health algorithm version')
    if (not integer(state['words']) or not integer(state['ones']) or
            state['ones'] > state['words'] * 32 or not integer(state['run'], 0, 63) or
            not integer(state['window_bits'], 0, 1023) or
            not integer(state['window_ones'], 0, state['window_bits'])):
        raise ValueError('Invalid schema-2 health state counts')
    if any(type(state[name]) is not bool for name in ('last_valid', 'last_bit', 'failed')):
        raise ValueError('Invalid schema-2 health state flags')
    if state['last_valid'] != (state['run'] > 0) or state['failed']:
        raise ValueError('Schema-2 session did not begin from a healthy consistent state')
    if (state['window_bits'] != (state['words'] * 32) % 1024 or
            state['window_ones'] > state['ones'] or
            (not state['last_valid'] and (state['last_bit'] or state['window_bits'] or state['ones']))):
        raise ValueError('Initial health state does not reconcile with continuous boot counters')


def replay_versioned_health(samples, initial):
    run = initial['run']
    last_valid, last_bit = initial['last_valid'], initial['last_bit']
    window_bits, window_ones = initial['window_bits'], initial['window_ones']
    failed = initial['failed']
    words, ones = initial['words'], initial['ones']
    consistent = True
    for sample in samples:
        word = sample['word']
        words += 1; ones += word.bit_count()
        for bit_index in range(32):
            bit = (word >> bit_index) & 1
            run = run + 1 if last_valid and bit == last_bit else 1
            last_valid, last_bit = True, bool(bit)
            failed |= run >= 64
            window_bits += 1
            window_ones += bit
            if window_bits == 1024:
                failed |= window_ones < 384 or window_ones > 640
                window_bits = window_ones = 0
        if sample['healthy'] == failed:
            consistent=False
    return consistent, {'words':words,'ones':ones,'run':run,'window_bits':window_bits,
        'window_ones':window_ones,'last_valid':last_valid,'last_bit':last_bit,'failed':failed}


def validate_provenance(provenance):
    required = {'complete_at_acquisition', 'synthetic_data', 'source_commit', 'sdk_commit', 'source_dirty',
                'firmware_elf_sha256', 'firmware_elf_hash_chars', 'dependency_lock_sha256', 'build_config_sha256',
                'device_id', 'boot_id', 'physical_model', 'pcb_revision_observed',
                'raw_word_definition'}
    if not isinstance(provenance, dict) or provenance.keys() != required:
        raise ValueError('Invalid or incomplete schema-2 provenance fields')
    if (type(provenance['complete_at_acquisition']) is not bool or type(provenance['synthetic_data']) is not bool or
            type(provenance['source_dirty']) is not bool):
        raise ValueError('Invalid schema-2 provenance flags')
    for key in ('source_commit', 'sdk_commit', 'firmware_elf_sha256', 'dependency_lock_sha256',
                'build_config_sha256', 'device_id', 'boot_id', 'physical_model',
                'pcb_revision_observed', 'raw_word_definition'):
        if not isinstance(provenance[key], str):
            raise ValueError(f'Invalid schema-2 provenance type: {key}')
    hash_chars=provenance['firmware_elf_hash_chars']
    hash_unavailable=(hash_chars==0 and provenance['firmware_elf_sha256']=='' and
                      provenance['complete_at_acquisition'] is False)
    if (not hash_unavailable and (not integer(hash_chars,16,64) or hash_chars%2 or
            len(provenance['firmware_elf_sha256'])!=hash_chars)):
        raise ValueError('Invalid firmware image hash length declaration')
    if provenance['firmware_elf_sha256'] and not re.fullmatch(r'[0-9a-f]+',provenance['firmware_elf_sha256']):
        raise ValueError('Invalid firmware ELF hash prefix')
    for key in ('dependency_lock_sha256', 'build_config_sha256', 'device_id'):
        if provenance[key] and not re.fullmatch(r'[0-9a-f]{64}', provenance[key]):
            raise ValueError(f'Invalid schema-2 hash field: {key}')
    if provenance['source_commit'] != 'unknown' and not re.fullmatch(r'[0-9a-f]{40}', provenance['source_commit']):
        raise ValueError('Invalid schema-2 source commit')
    if provenance['sdk_commit'] != 'unknown' and not re.fullmatch(r'[0-9a-f]{40}', provenance['sdk_commit']):
        raise ValueError('Invalid schema-2 SDK commit')
    if provenance['boot_id'] and not re.fullmatch(r'[0-9a-f]{8}', provenance['boot_id']):
        raise ValueError('Invalid schema-2 boot ID')
    if provenance['raw_word_definition'] != 'unmodified SDK RNG words returned by application; not direct physical-noise measurements':
        raise ValueError('Unsupported schema-2 raw-word declaration')
    return bool(provenance['complete_at_acquisition'] and not provenance['synthetic_data'] and not provenance['source_dirty'] and
                provenance['source_commit'] != 'unknown' and provenance['sdk_commit'] != 'unknown' and
                provenance['firmware_elf_hash_chars']==64 and all(provenance[key] for key in
                ('firmware_elf_sha256', 'dependency_lock_sha256', 'build_config_sha256', 'device_id', 'boot_id')))


def audit(path, recover_truncated=False):
    raw = Path(path).read_bytes()
    if len(raw) > 2_000_000:
        raise ValueError('Export exceeds bounded device session size')
    lines = raw.splitlines()
    records = []
    truncated = False
    for i, line in enumerate(lines):
        try:
            record = json.loads(line, object_pairs_hook=unique_object,
                                parse_constant=lambda x: (_ for _ in ()).throw(ValueError(f'Nonfinite {x}')))
        except (ValueError, UnicodeDecodeError):
            if recover_truncated and i == len(lines) - 1 and not raw.endswith(b'\n'):
                truncated = True
                continue
            raise ValueError(f'Invalid NDJSON at line {i + 1}') from None
        if not isinstance(record, dict):
            raise ValueError(f'Expected JSON object at line {i + 1}')
        records.append(record)
    if not records or records[0].get('type') != 'header':
        raise ValueError('Missing header')
    header = records[0]
    schema = header.get('schema')
    if type(schema) is not int or schema not in (1, 2):
        raise ValueError(f'Unsupported schema: {schema!r}')
    base_keys = {'type', 'schema', 'id', 'firmware', 'idf', 'source', 'entropy_config',
                 'algorithm', 'condition', 'direction', 'protocol', 'client_utc', 'clock',
                 'planned_samples', 'start_us', 'initial_hue', 'settings'}
    v2_keys = {'health_initial_state', 'provenance', 'study', 'walk_initial_state',
               'walk_reset','display_replay','display_algorithm','planned_attempts','color_outcome','color_mode_initial_state'}
    expected_header = base_keys | (v2_keys if schema == 2 else set())
    visual_policy=header.get('visual_policy')
    if visual_policy is not None:
        if schema!=2 or visual_policy!='output-layer-intervals-v1':raise ValueError('Unknown visual output audit policy')
        expected_header.add('visual_policy')
    missing = sorted(expected_header - header.keys())
    if missing:
        raise ValueError(f'Incomplete schema-{schema} header: ' + ', '.join(missing))
    extra = header.keys() - expected_header
    if extra:
        raise ValueError(f'Unsupported schema-{schema} header fields: ' + ', '.join(sorted(extra)))
    if not isinstance(header['id'], str) or not re.fullmatch(r'[0-9a-fA-F]{16}', header['id']):
        raise ValueError(f'Invalid schema-{schema} session identifier')
    for key in ('firmware', 'idf'):
        if not isinstance(header[key], str) or not header[key] or len(header[key]) > 32:
            raise ValueError(f'Invalid schema-{schema} {key} version')
    if not isinstance(header['source'], str) or header['source'] != 'esp32s3-hwrng-rf-no-sleep':
        raise ValueError(f'Unsupported schema-{schema} source declaration')
    accepted_entropy = {
        'Wi-Fi AP always active; WIFI_PS_NONE; no light sleep; unconditioned 32-bit esp_random words',
        'Wi-Fi AP always active; WIFI_PS_NONE; no light sleep; 32-bit unmodified SDK RNG words (application output, not direct physical-noise measurements)',
    }
    if not isinstance(header['entropy_config'], str) or header['entropy_config'] not in accepted_entropy:
        raise ValueError(f'Unsupported schema-{schema} entropy configuration declaration')
    if header['algorithm'] != 'net-bits-v1-lsb-first':
        raise ValueError('Unknown random-walk algorithm')
    if schema==2 and header['display_replay'] not in (
            'raw_bits_only; jitter-dependent LED events are not recorded',
            'fixed_color_choices_and_raw_bits; complete LED rendering trace not recorded'):
        raise ValueError('Unknown schema-2 display replay contract')
    if header['condition'] not in ('baseline', 'control', 'intention') or header['direction'] not in ('high', 'low'):
        raise ValueError('Invalid experimental condition or direction')
    if not isinstance(header['protocol'], str) or not header['protocol'].strip() or len(header['protocol']) > 160:
        raise ValueError(f'Invalid schema-{schema} protocol label')
    validate_utc(header['client_utc'])
    if not integer(header['planned_samples'], 32, 4096) or not integer(header['start_us']):
        raise ValueError(f'Invalid schema-{schema} acquisition counts or monotonic start time')
    if schema==2 and header['planned_attempts'] is not None and (
            not integer(header['planned_attempts'],1,4096) or header['planned_attempts']!=header['planned_samples']):
        raise ValueError('Invalid fixed acquisition-attempt budget')
    color_plan=header.get('color_outcome') if schema==2 else None
    if schema==2 and color_plan is not None:
        color_keys={'schema','blocks','words_per_block','target_index','palette_version','mapping',
                    'sidedness','choice_attempt_position'}
        if not isinstance(color_plan,dict) or color_plan.keys()!=color_keys:
            raise ValueError('Invalid fixed-N color outcome protocol fields')
        if (color_plan['schema']!='fixed-eight-way-color-v1' or not integer(color_plan['blocks'],1,4096) or
                not integer(color_plan['words_per_block'],1,4096) or
                color_plan['blocks']*color_plan['words_per_block']!=header['planned_samples'] or
                header['planned_attempts']!=header['planned_samples'] or
                not integer(color_plan['target_index'],0,7) or
                color_plan['palette_version']!='open-mind-lamp-palette-v1' or
                color_plan['mapping']!='word-low-3-bits-v1' or
                color_plan['choice_attempt_position']!='first_attempt_per_block' or
                color_plan['sidedness'] not in ('greater','less','two-sided')):
            raise ValueError('Invalid fixed-N color outcome budget/mapping/target')
    elif schema==2 and header['planned_attempts'] is not None:
        raise ValueError('Fixed attempt budgets require the fixed-N color outcome protocol')
    hue = header['initial_hue']
    if type(hue) not in (int, float) or not math.isfinite(hue) or not 0 <= hue < 360:
        raise ValueError(f'Invalid schema-{schema} initial hue')
    validate_settings(header['settings'],6 if schema==1 else 9)
    if schema==2:
        color_visual=header['settings']['mode'] in (7,8,9)
        palette_v2=header['settings']['mode'] in (7,8) and 'palette_window_words' in header['settings']
        if header['display_algorithm']!=('window-deviation-palette-v2' if palette_v2 else
                'color-modes-v1' if color_visual else 'walk-render-v1'):
            raise ValueError('Display algorithm version is inconsistent with visual mode')
    if schema==2 and ((header['settings']['mode']==9)!=(color_plan is not None)):
        raise ValueError('Color Outcome visual mode and fixed-N protocol metadata must be paired')
    if schema==2:
        color_mode_state=header['color_mode_initial_state']
        if header['settings']['mode'] in (7,8,9):
            expected_state={7:'await_color_choice',8:'await_random_initial_choice',9:'await_fixed_scored_choice'}[header['settings']['mode']]
            required_state={'mode','palette_version','state','palette_index','saturation','level','words_in_step','pending_net'}
            if palette_v2:
                required_state.add('algorithm')
                if not isinstance(color_mode_state,dict) or color_mode_state.get('algorithm')!='window-deviation-palette-v2':
                    raise ValueError('unsupported palette algorithm')
            if (not isinstance(color_mode_state,dict) or color_mode_state.keys()!=required_state or
                    type(color_mode_state['mode']) is not int or
                    color_mode_state['mode']!=header['settings']['mode'] or
                    color_mode_state['palette_version']!='open-mind-lamp-palette-v1' or
                    color_mode_state['state']!=expected_state or color_mode_state['palette_index'] is not None or
                    type(color_mode_state['saturation']) not in (int,float) or color_mode_state['saturation']!=0 or
                    type(color_mode_state['level']) is not int or color_mode_state['level']!=0 or
                    type(color_mode_state['words_in_step']) is not int or color_mode_state['words_in_step']!=0 or
                    type(color_mode_state['pending_net']) is not int or color_mode_state['pending_net']!=0):
                raise ValueError('Invalid versioned palette initial state')
        elif color_mode_state is not None:
            raise ValueError('Palette initial state unexpectedly present for this visual mode')
    if hue != header['settings']['starting_hue']:
        raise ValueError('Initial hue does not match recorded starting_hue')
    if header['clock'] != 'monotonic microseconds; client UTC is unverified':
        raise ValueError('Unsupported timing declaration')

    health_initial = None
    provenance_complete = False
    study_status = 'legacy_schema1_unverified'
    if schema == 2:
        validate_health_initial(header['health_initial_state'])
        health_initial = header['health_initial_state']
        provenance_complete = validate_provenance(header['provenance'])
        study = header['study']
        expected_study = {'status', 'study_id', 'plan_sha256', 'allocation_id', 'allocation_sha256'}
        if not isinstance(study, dict) or study.keys() != expected_study:
            raise ValueError('Invalid or incomplete schema-2 study reference')
        if study['status'] not in ('exploratory_unplanned', 'locked_pilot', 'locked_confirmatory', 'synthetic_test'):
            raise ValueError('Invalid schema-2 study status')
        for key in ('study_id', 'plan_sha256', 'allocation_id', 'allocation_sha256'):
            if study[key] is not None and (not isinstance(study[key], str) or not study[key]):
                raise ValueError(f'Invalid schema-2 study reference: {key}')
        if study['status'] == 'exploratory_unplanned' and any(study[k] is not None for k in expected_study - {'status'}):
            raise ValueError('Unplanned schema-2 record contains study/allocation identifiers')
        if study['status']=='synthetic_test' and not header['provenance']['synthetic_data']:
            raise ValueError('synthetic_test records must explicitly mark synthetic provenance')
        if study['status']=='synthetic_test':
            values=[study[k] for k in expected_study-{'status'}]
            if not (all(value is None for value in values) or all(isinstance(value,str) for value in values)):
                raise ValueError('synthetic_test study references must be all absent or complete')
            if all(isinstance(value,str) for value in values):
                if (not re.fullmatch(r'[0-9a-f]{64}',study['plan_sha256']) or
                        not re.fullmatch(r'[0-9a-f]{64}',study['allocation_sha256'])):
                    raise ValueError('invalid synthetic-test plan/allocation hashes')
        if study['status'] in ('locked_pilot','locked_confirmatory'):
            if any(not isinstance(study[k], str) for k in expected_study - {'status'}):
                raise ValueError('Locked schema-2 record has incomplete plan/allocation references')
            for key in ('plan_sha256', 'allocation_sha256'):
                if not re.fullmatch(r'[0-9a-f]{64}', study[key]):
                    raise ValueError(f'Invalid locked study hash: {key}')
            if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}',study['study_id']) or
                    not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}',study['allocation_id'])):
                raise ValueError('Invalid locked study/allocation identifier')
        study_status = study['status']
        walk = header['walk_initial_state']
        if (not isinstance(walk, dict) or walk.keys() != {'target_hue', 'rendered_hue', 'pending_net', 'pending_samples', 'window_id'} or
                type(walk['target_hue']) not in (int, float) or type(walk['rendered_hue']) not in (int, float) or
                not math.isfinite(walk['target_hue']) or not math.isfinite(walk['rendered_hue']) or
                not 0 <= walk['target_hue'] < 360 or not 0 <= walk['rendered_hue'] < 360 or
                not integer(walk['pending_samples']) or not integer(walk['window_id']) or
                type(walk['pending_net']) is not int or abs(walk['pending_net']) > 32 * walk['pending_samples'] or
                walk['target_hue'] != hue or walk['rendered_hue'] != hue or walk['pending_net'] != 0 or
                walk['pending_samples'] != 0 or walk['window_id'] != 0):
            raise ValueError('Invalid schema-2 initial walk state')
        reset=header['walk_reset']
        if (not isinstance(reset,dict) or reset.keys()!={'reason','reset_count','boot_id'} or
                reset['reason']!='trial_start' or not integer(reset['reset_count'],1) or
                reset['boot_id']!=header['provenance']['boot_id']):
            raise ValueError('Schema-2 trial initialization/reset provenance is invalid')

    samples, events, color_choices, footer, finalization = [], [], [], None, None
    visual_outputs=[]
    previous_time = last_sample_time = -1
    event_missed_cumulative=sample_missed_after_event=0
    next_attempt=0; next_event_sequence=0
    allowed_reasons = {'completed', 'user_stopped', 'health_failure', 'entropy_unavailable',
                       'storage_error', 'led_failure', 'network_recovery'}
    for record in records[1:]:
        kind = record.get('type')
        if kind == 'finalization':
            if schema != 2 or footer is None or finalization is not None or record.keys() != {'type', 'state', 'algorithm'}:
                raise ValueError('Invalid or out-of-order finalization record')
            if record['state'] != 'committed' or record['algorithm'] != 'close-then-rename-v1':
                raise ValueError('Record was not durably finalized by the supported writer')
            finalization = record
            continue
        if footer is not None:
            raise ValueError('Records found after footer')
        if kind=='visual_output':
            from output_layers import validate_audit,AUDIT_KEYS
            if visual_policy is None or set(record)!=AUDIT_KEYS|{'type','seq','t_us','transmitted'}:raise ValueError('Unexpected visual audit record')
            validate_audit({k:record[k] for k in AUDIT_KEYS})
            if not integer(record['seq']) or record['seq']!=len(visual_outputs) or len(visual_outputs)>=64 or type(record['transmitted']) is not bool or not integer(record['t_us']) or record['t_us']<previous_time:raise ValueError('Invalid visual audit sequence/timing')
            previous_time=record['t_us'];visual_outputs.append(record);continue
        if kind == 'footer':
            expected_footer = {'type', 'count', 'ones', 'reason'} if schema == 1 else {
                'type', 'count', 'ones', 'reason', 'end_us', 'attempts', 'rejected_reads', 'missed_slots',
                'acquisition_fault', 'acquisition_recovered', 'io_failed',
                'color_choices_scheduled','color_choices_recorded','color_choices_missed',
                'color_hits','color_outcome_status'}
            if record.keys() != expected_footer:
                raise ValueError(f'Invalid schema-{schema} footer fields')
            if not isinstance(record.get('reason'), str) or record['reason'] not in allowed_reasons:
                raise ValueError('Invalid footer reason')
            footer = record
            continue
        if kind == 'event':
            if schema != 2 or record.keys() != {'type', 'seq', 'kind', 't_us', 'attempt_i', 'rejected_reads', 'missed_slots'}:
                raise ValueError('Invalid or unsupported event record')
            if not integer(record['seq']) or record['seq'] != next_event_sequence:
                raise ValueError('Event sequence gap/duplicate')
            if record['kind'] not in ('acquisition_rejected', 'source_unready', 'acquisition_recovered'):
                raise ValueError('Unknown schema-2 event kind')
            if not integer(record['t_us']) or record['t_us'] < previous_time:
                raise ValueError('Nonmonotonic acquisition/event time')
            if not integer(record['rejected_reads']) or not integer(record['missed_slots']):
                raise ValueError('Invalid event counters')
            if record['kind']=='acquisition_rejected':
                if not integer(record['attempt_i']) or record['attempt_i']!=next_attempt:
                    raise ValueError('Rejected attempt sequence gap/duplicate')
                next_attempt+=1
            elif record['kind']=='acquisition_recovered':
                if not integer(record['attempt_i']) or record['attempt_i']!=next_attempt:
                    raise ValueError('Recovery is not paired with the next acquisition attempt')
            elif record['attempt_i'] is not None:
                raise ValueError('Source-unready events cannot claim an RNG attempt')
            if record['missed_slots'] < event_missed_cumulative+sample_missed_after_event:
                raise ValueError('Event missed-slot counter is inconsistent')
            event_missed_cumulative=record['missed_slots']; sample_missed_after_event=0
            next_event_sequence+=1
            previous_time=record['t_us']; events.append(record); continue
        if kind=='color_choice':
            required_color={'type','seq','block','attempt_i','t_us','status','color_index','hit','reason'}
            if schema!=2 or color_plan is None or record.keys()!=required_color:
                raise ValueError('Unexpected or malformed fixed color outcome event')
            if not integer(record['seq']) or record['seq']!=next_event_sequence:
                raise ValueError('Color event sequence gap/duplicate')
            if (not integer(record['block'],0,color_plan['blocks']-1) or
                    record['block']!=len(color_choices) or
                    record['attempt_i']!=record['block']*color_plan['words_per_block'] or
                    not integer(record['t_us']) or record['t_us']<previous_time):
                raise ValueError('Color outcome block/attempt/time ordering is invalid')
            if record['status']=='recorded':
                if (not integer(record['color_index'],0,7) or type(record['hit']) is not bool or
                        record['hit']!=(record['color_index']==color_plan['target_index']) or record['reason'] is not None):
                    raise ValueError('Recorded color choice does not match its fixed target')
            elif record['status']=='missed':
                if record['color_index'] is not None or record['hit'] is not None or record['reason'] not in ('acquisition_rejected','session_interrupted'):
                    raise ValueError('Invalid missed color outcome record')
            else: raise ValueError('Unknown fixed color choice status')
            next_event_sequence+=1; previous_time=record['t_us']; color_choices.append(record); continue
        expected_sample = {'type', 'i', 't_us', 'word', 'late_us', 'healthy'} if schema == 1 else {
            'type', 'i', 'attempt_i', 't_us', 'word', 'late_us', 'missed_slots', 'healthy'}
        if kind != 'sample' or record.keys() != expected_sample:
            raise ValueError(f'Invalid schema-{schema} sample record')
        if not integer(record.get('i')) or record['i'] != len(samples):
            raise ValueError('Sample sequence gap/duplicate')
        if not integer(record.get('word'), 0, 2**32 - 1):
            raise ValueError('Invalid raw RNG word')
        if (not integer(record.get('t_us')) or record['t_us'] < previous_time or
                record['t_us'] <= last_sample_time):
            raise ValueError('Nonmonotonic sample time')
        if (not integer(record.get('late_us'), 0, 2**64 - 1) or type(record.get('healthy')) is not bool or
                (schema == 2 and (not integer(record.get('missed_slots')) or
                                  not integer(record.get('attempt_i')) or record['attempt_i']!=next_attempt))):
            raise ValueError('Missing or invalid scheduler/health measurement')
        if schema==2: sample_missed_after_event+=record['missed_slots']; next_attempt+=1
        previous_time=last_sample_time=record['t_us']; samples.append(record)

    if len(samples) > header['planned_samples']:
        raise ValueError('More samples than predeclared')
    ones = sum(bin(s['word']).count('1') for s in samples)
    raw_complete = len(samples) == header['planned_samples']
    reason = footer.get('reason') if footer else 'interrupted'
    attempts=footer['attempts'] if schema==2 and footer else next_attempt
    schedule_complete=(attempts==header['planned_attempts'] if schema==2 and header['planned_attempts'] is not None else raw_complete)
    if footer and (not integer(footer.get('count')) or not integer(footer.get('ones')) or
                   footer['ones'] > footer['count'] * 32 or footer['count'] != len(samples) or footer['ones'] != ones):
        raise ValueError('Footer does not match raw sample accounting')
    if schema==2 and footer and (not integer(footer['end_us']) or footer['end_us']<header['start_us'] or
            (samples and footer['end_us']-header['start_us']<samples[-1]['t_us']) or
            (visual_outputs and footer['end_us']-header['start_us']<visual_outputs[-1]['t_us'])):
        raise ValueError('Schema-2 footer absolute monotonic end time precedes the recorded session')
    if schema==2 and footer and (not integer(footer['attempts']) or footer['attempts']!=next_attempt):
        raise ValueError('Footer attempt count does not reconcile to samples and rejected reads')
    if schema==2 and footer and header['planned_attempts'] is not None and footer['attempts']!=header['planned_attempts'] and reason=='completed':
        raise ValueError('Completed fixed-attempt protocol used the wrong number of acquisition attempts')
    if schema==2 and footer and header['planned_attempts'] is None and reason=='completed' and not raw_complete:
        raise ValueError('Completed raw-word session has wrong sample count')
    if reason == 'completed' and not raw_complete and not (schema==2 and header['planned_attempts'] is not None):
        raise ValueError('Completed trial has wrong sample count')
    sample_failure = any(not sample['healthy'] for sample in samples)
    footer_health_reason_consistent=(reason == 'health_failure') == sample_failure
    if schema==1 and not footer_health_reason_consistent:
        raise ValueError('Legacy footer health reason contradicts sample health flags')
    if schema == 1:
        health_contradiction = sample_failure or observed_health_contradiction(samples)
        health_consistent = False if health_contradiction else None
        health_balance = 'unknown_legacy_window_alignment'
        integrity = 'contradicted_by_observed_words' if health_contradiction else 'unknown_legacy_health_window_state'
        fault = False
        rejected_reads = missed_slots = 0
        finalization_ok = None
        provenance_ok = False
        health_final_state = None
        health_replay_agrees = None
        health_failed = sample_failure
    else:
        health_replay_agrees,health_final_state = replay_versioned_health(samples,health_initial)
        health_consistent=health_replay_agrees
        health_failed=health_final_state['failed']
        health_contradiction = not health_replay_agrees
        health_balance = 'replayed_exact_initial_window_state'
        integrity = ('contradicted_by_replay' if health_contradiction else
            ('health_failure_replayed' if health_failed else 'consistent_with_recorded_health_state'))
        rejected_events=[event for event in events if event['kind']=='acquisition_rejected']
        source_faults=[event for event in events if event['kind']=='source_unready']
        recoveries=[event for event in events if event['kind']=='acquisition_recovered']
        rejected_reads=len(rejected_events)
        event_fault=bool(rejected_events or source_faults)
        prior_rejected=0; recovery_pending=False
        for event in events:
            expected_rejected=prior_rejected+(event['kind']=='acquisition_rejected')
            if event['rejected_reads'] != expected_rejected:
                raise ValueError('Event rejected-read counters are inconsistent')
            if event['kind'] in ('acquisition_rejected','source_unready'):
                recovery_pending=True
            elif not recovery_pending:
                raise ValueError('Recovery event does not follow an acquisition fault')
            else:
                recovery_pending=False
            prior_rejected=event['rejected_reads']
        missed_slots=event_missed_cumulative+sample_missed_after_event
        if footer:
            if (not integer(footer['rejected_reads']) or not integer(footer['missed_slots']) or
                    type(footer['acquisition_fault']) is not bool or
                    type(footer['acquisition_recovered']) is not bool or type(footer['io_failed']) is not bool or
                    footer['rejected_reads'] != rejected_reads or footer['missed_slots'] != missed_slots or
                    type(footer['acquisition_fault']) is not bool or footer['acquisition_fault'] != event_fault or
                    type(footer['acquisition_recovered']) is not bool or footer['acquisition_recovered'] != bool(recoveries) or
                    footer['io_failed'] not in (True,False)):
                raise ValueError('Footer does not reconcile acquisition/storage event history')
            scheduled=color_plan['blocks'] if color_plan else 0
            choice_recorded=sum(choice['status']=='recorded' for choice in color_choices)
            choice_missed=sum(choice['status']=='missed' for choice in color_choices)
            choice_hits=sum(choice['status']=='recorded' and choice['hit'] for choice in color_choices)
            if (not integer(footer['color_choices_scheduled']) or not integer(footer['color_choices_recorded']) or
                    not integer(footer['color_choices_missed']) or not integer(footer['color_hits']) or
                    footer['color_choices_scheduled']!=scheduled or footer['color_choices_recorded']!=choice_recorded or
                    footer['color_choices_missed']!=choice_missed or footer['color_hits']!=choice_hits):
                raise ValueError('Footer color outcome counts do not match recorded block choices')
            expected_color_status=('not_configured' if color_plan is None else
                ('scheduled_attempt_budget_reached' if attempts>=header['planned_attempts'] else 'interrupted_before_budget'))
            if footer['color_outcome_status']!=expected_color_status:
                raise ValueError('Footer color-outcome schedule status is inconsistent')
        fault=(event_fault or (footer is not None and footer['io_failed']) or
            reason in ('entropy_unavailable','storage_error','health_failure') or health_failed or
            sample_failure or health_contradiction)
        if fault: integrity='failed_session_integrity'
        finalization_ok=finalization is not None
        if finalization_ok and (footer is None or footer['io_failed'] or reason=='storage_error'):
            raise ValueError('Committed finalization contradicts footer storage status')
        provenance_ok=provenance_complete
    confirmatory=False # No standalone exporter currently verifies a locked study plan/allocation bundle.
    health_or_fault = health_contradiction or (fault if schema==2 else False)
    synthetic_data=bool(schema==2 and header['provenance']['synthetic_data'])
    color_outcome_result=None
    if schema==2 and color_plan is not None:
        sample_by_attempt={sample['attempt_i']:sample for sample in samples}
        rejected_attempts={event['attempt_i'] for event in events if event['kind']=='acquisition_rejected'}
        block_reports=[]
        for choice in color_choices:
            block_complete=attempts>=(choice['block']+1)*color_plan['words_per_block']
            sample=sample_by_attempt.get(choice['attempt_i'])
            if choice['status']=='recorded' and (sample is None or (sample['word']&7)!=choice['color_index']):
                raise ValueError('Scored color is not reproducible from the fixed allocated raw word')
            if choice['status']=='missed' and choice['reason']=='acquisition_rejected' and choice['attempt_i'] not in rejected_attempts:
                raise ValueError('Missed scored color lacks the rejected acquisition record')
            if choice['status']=='missed' and choice['reason']=='session_interrupted' and choice['attempt_i']<attempts:
                raise ValueError('Color choice was marked interrupted after its attempt slot was consumed')
            block_reports.append({'block':choice['block'],'attempt_i':choice['attempt_i'],
                'status':('incomplete_budget' if not block_complete else choice['status']),
                'color_index':choice['color_index'],'hit':choice['hit'],'budget_complete':block_complete})
        score_computable=(len(color_choices)==color_plan['blocks'] and
            all(item['status']=='recorded' and item['budget_complete'] for item in block_reports) and
            schedule_complete)
        color_outcome_result={'schema':'fixed-eight-way-color-score-v1',
            'palette_version':color_plan['palette_version'],'target_index':color_plan['target_index'],
            'target_name':named_palette_name(color_plan['target_index']),
            'sidedness':color_plan['sidedness'],'scheduled_blocks':color_plan['blocks'],
            'words_per_block':color_plan['words_per_block'],'choice_attempt_position':color_plan['choice_attempt_position'],
            'recorded_choices':sum(c['status']=='recorded' for c in color_choices),
            'missed_choices':sum(c['status']=='missed' for c in color_choices),
            'hits':sum(c['status']=='recorded' and c['hit'] for c in color_choices),
            'blocks':block_reports,'exact_score_computable':score_computable,
            'declared_study_status':study_status,'study_bundle_verified':False,
            'inferentially_eligible':False,
            'assumption':'Independent uniform 32-bit unmodified SDK words imply an unbiased low-three-bit index; file labels do not authenticate a physical source.',
            'interpretation':'Scored choices are fixed by attempt index, not by display saturation or participant observation; misses remain in the schedule.'}
        color_outcome_result['statistics']=(color_binomial_statistics(color_plan['blocks'],
            color_outcome_result['hits'],color_plan['sidedness']) if score_computable else None)
    exploratory_ok, exploratory_reason = exploratory_suitability(
        header,samples,reason,raw_complete,health_or_fault,truncated,
        finalization_ok if schema==2 else None,synthetic_data)
    gaps=[samples[i]['t_us']-samples[i-1]['t_us'] for i in range(1,len(samples))]
    report=dict(file=str(path),sha256=hashlib.sha256(raw).hexdigest(),id=header['id'],schema=schema,
        condition=header['condition'],direction=header['direction'],source=header['source'],protocol=header['protocol'],
        firmware=header['firmware'],idf=header['idf'],
        start_us=header['start_us'],
        end_us=footer['end_us'] if schema==2 and footer else None,
        reason=reason,count=len(samples),structural_valid=True,raw_count_complete=raw_complete,
        attempts=attempts,schedule_complete=schedule_complete,
        acquisition_integrity=integrity,health_consistent=health_consistent,
        health_replay_agrees=health_replay_agrees,health_failed=health_failed,
        health_failure_reason_consistent=footer_health_reason_consistent,
        health_window_balance=health_balance,provenance_complete=provenance_ok,
        protocol_eligibility=('unknown_schema1_protocol_not_independently_verified' if schema==1 else
                              'not_established_without_verified_study_bundle'),fixed_n_eligible=confirmatory,
        eligibility_reason='A validated study plan/allocation bundle is required; record source labels alone do not authenticate provenance.',
        truncated_last_line=truncated,
        finalization_complete=finalization_ok,acquisition_fault=fault if schema==2 else None,
        synthetic_data=synthetic_data,
        health_initial_state=health_initial,health_final_state=health_final_state,
        color_outcome=color_outcome_result if schema==2 else None,
        rejected_reads=rejected_reads,missed_slots=missed_slots,
        exploratory_comparison_eligible=exploratory_ok,exploratory_comparison_reason=exploratory_reason,
        settings=header['settings'],algorithm=header['algorithm'],planned_samples=header['planned_samples'],
        study=header.get('study'),provenance=header.get('provenance'),
        walk_reset=header.get('walk_reset'),
        max_interval_us=max(gaps,default=0),max_late_us=max((s['late_us'] for s in samples),default=0),
        statistics=statistics(32*len(samples),ones,header['direction']) if samples else None,
        interpretation='Descriptive/exploratory only unless a separately verified plan/allocation and acquisition-integrity bundle supports confirmatory analysis; no source authenticity or causal effect is established.')
    if schema==2 and palette_v2:
        import palette_dynamics
        scored=palette_dynamics.score(samples,header['settings'])
        if header['settings']['mode']==7:
            state=scored['state']
            scored['selection_statistics']=(color_binomial_statistics(state['selections'],
                state['target_selections'],'two-sided') if state['selections'] else None)
            scored['completed_statistics']=(color_binomial_statistics(state['completed'],
                state['target_completed'],'two-sided') if state['completed'] else None)
            for name in ('selection_statistics','completed_statistics'):
                if scored[name]:
                    scored[name]['method']='conditional-independent-color-label-binomial-v1'
                    scored[name]['sampling_assumption']='uniform independent labels; no target-dependent stopping or exclusions'
        scored['acquisition_fault']=fault
        scored['finalization_complete']=finalization_ok
        report['palette_score']=scored
    if visual_policy is not None:
        if not visual_outputs and finalization_ok:raise ValueError('Missing initial visual audit record')
        if header['study']['status'] not in ('exploratory_unplanned','synthetic_test'):raise ValueError('Locked studies do not permit output-layer interventions')
        report['visual_policy']=visual_policy;report['visual_outputs']=visual_outputs
        report['visual_intervention']=any(r['layer']!='ambient' for r in visual_outputs)
        report['visual_interval_transmissions_succeeded']=bool(visual_outputs) and all(r['transmitted'] for r in visual_outputs)
        report['exploratory_comparison_eligible']=False
        report['exploratory_comparison_reason']='Visual-output audit: descriptive only; interventions are not a locked study protocol'
        report['fixed_n_eligible']=False
    return report,samples


def exploratory_suitability(header, samples, reason, raw_complete, health_contradicted, truncated,
                            finalization_ok=None,synthetic_data=False):
    if synthetic_data:
        return False,'synthetic_or_fixture_input_not_a_genuine_acquisition'
    if reason != 'completed' or not raw_complete:
        return False, 'not_a_completed_fixed_word_count_record'
    if truncated:
        return False, 'truncated_export'
    if finalization_ok is False:
        return False, 'schema2_finalization_not_committed'
    if header['settings']['mode'] == 9:
        return False, 'fixed_color_protocol_is_not_a_pooled_bit_comparison'
    if health_contradicted:
        return False, 'observed_acquisition_health_contradiction'
    if header['source'] != 'esp32s3-hwrng-rf-no-sleep':
        return False, 'source_label_not_supported_for_this_exploratory_comparison'
    if not samples:
        return False, 'no_raw_samples'
    if not all(sample['healthy'] for sample in samples):
        return False, 'sample_health_flagged_failure'
    return True, ('complete_schema1_record; health-window phase and provenance remain unknown; exploratory only'
                  if header['schema'] == 1 else
                  'complete_schema2_record; source/protocol labels remain unauthenticated; exploratory only')


def compare(reports):
    """Exploratory pooled-bit comparison; never uses confirmatory eligibility."""
    groups = {}
    excluded = {}
    for condition in ('control', 'intention'):
        candidates = [r for r in reports if r['condition'] == condition]
        selected = [r for r in candidates if r['exploratory_comparison_eligible']]
        excluded[condition] = [{"id": r['id'], "reason": r['exploratory_comparison_reason']}
                               for r in candidates if not r['exploratory_comparison_eligible']]
        groups[condition] = dict(sessions=len(selected), bits=sum(r['statistics']['bits'] for r in selected),
                                 ones=sum(r['statistics']['ones'] for r in selected))
    c, i = groups['control'], groups['intention']
    if not c['bits'] or not i['bits']:
        return dict(method='legacy-pooled-bit-two-proportion-normal-v1', groups=groups,
                    excluded=excluded, comparison_eligible=False,
                    note='Need complete, non-contradicted schema-1 control and intention records; this is exploratory, not confirmatory.')
    selected = [r for r in reports if r['condition'] in ('control', 'intention') and r['exploratory_comparison_eligible']]
    compatibility = ('schema', 'source', 'protocol', 'direction', 'settings', 'algorithm', 'planned_samples')
    mismatches = [key for key in compatibility if len({json.dumps(r[key], sort_keys=True) for r in selected}) != 1]
    if mismatches:
        return dict(method='legacy-pooled-bit-two-proportion-normal-v1', groups=groups,
                    excluded=excluded, comparison_eligible=False,
                    note='Control/intention records have incompatible declared fields: ' + ', '.join(mismatches))
    pooled = (c['ones'] + i['ones']) / (c['bits'] + i['bits'])
    difference = i['ones'] / i['bits'] - c['ones'] / c['bits']
    se = math.sqrt(pooled * (1-pooled) * (1/c['bits'] + 1/i['bits']))
    z = difference / se if se else 0.0
    schema = selected[0]['schema']
    method = ('legacy-pooled-bit-two-proportion-normal-v1' if schema==1 else
              'schema2-exploratory-pooled-bit-two-proportion-normal-v1')
    return dict(method=method, groups=groups,
                excluded=excluded, comparison_eligible=True,
                intention_minus_control=difference, exploratory_z=z,
                exploratory_p_two_sided=math.erfc(abs(z) / math.sqrt(2)),
                note='Exploratory pooled-bit normal approximation only; assumes independent bits and comparable declared conditions. Unknown legacy health-window state and unverifiable protocol/source provenance prevent confirmatory interpretation.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+', type=Path)
    parser.add_argument('--csv', type=Path, help='Export raw samples from one file as CSV')
    parser.add_argument('--raw', type=Path, help='Export uint32 words in little-endian order from one file')
    parser.add_argument('--compare', action='store_true',
                        help='Run labeled exploratory pooled-bit comparison; never confirmatory inference')
    parser.add_argument('--recover-truncated', action='store_true', help='Explicitly salvage incomplete final line; always marked ineligible')
    args = parser.parse_args()
    if (args.csv or args.raw) and len(args.files) != 1:
        parser.error('CSV/raw export requires one input')
    try:
        reports = []
        for path in args.files:
            report, samples = audit(path, args.recover_truncated)
            reports.append(report)
        if len({r['sha256'] for r in reports}) != len(reports) or len({r['id'] for r in reports}) != len(reports):
            raise ValueError('Duplicate session input detected')
        if args.csv:
            with args.csv.open('x', newline='') as handle:
                writer = csv.DictWriter(handle, ['i', 't_us', 'word', 'late_us', 'healthy'])
                writer.writeheader()
                for s in samples:
                    writer.writerow({key: s[key] for key in writer.fieldnames})
        if args.raw:
            with args.raw.open('xb') as handle:
                for s in samples:
                    handle.write(s['word'].to_bytes(4, 'little'))
        print(json.dumps(dict(trials=reports, **({'comparison': compare(reports)} if args.compare else {})), indent=2, allow_nan=False))
    except (ValueError, KeyError, OSError) as error:
        print(f'Audit failed: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
