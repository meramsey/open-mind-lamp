"""Independent implementation and null model for window-deviation-palette-v2."""
import math
from collections import Counter

ALGORITHM = 'window-deviation-palette-v2'
DEFAULTS = dict(palette_window_words=16, palette_stage_net=48,
                palette_stage_increment=16, palette_leap_net=96,
                palette_white_words=16, palette_target=0)


def validate(settings):
    if not isinstance(settings,dict) or not set(DEFAULTS)<=settings.keys():
        raise ValueError('incomplete palette protocol parameters')
    p = {key: settings[key] for key in DEFAULTS}
    if any(type(value) is not int for value in p.values()):
        raise ValueError('palette parameters must be integers')
    w, t, inc, leap, white, target = (p[key] for key in DEFAULTS)
    if not (1 <= w <= 1024 and t >= 2 and t % 2 == 0 and inc >= 0 and inc % 2 == 0
            and inc <= 8*w and t+3*inc <= 32*w and t < leap <= 32*w and leap % 2 == 0
            and 1 <= white <= 1024 and 0 <= target < 8):
        raise ValueError('invalid palette protocol parameters')
    return p


def initial():
    state = dict.fromkeys(('index', 'net', 'last_window_net', 'words', 'stage',
        'white_remaining', 'samples', 'selections', 'completed', 'target_selections',
        'target_completed', 'returns', 'steps', 'leaps', 'transitions',
        'displacement_steps', 'last_transition_sample', 'first_activation_sample',
        'first_target_sample', 'maximum_stage', 'transition'), 0)
    state.update(index=-1, selection_pending=False, completed_excursion=False)
    return state


def sample(s, word, mode, p):
    if mode not in (7, 8):
        return
    if type(word) is not int or not 0 <= word <= 0xffffffff:
        raise ValueError('invalid raw word')
    s['samples'] += 1
    s['transition'] = 0

    def transition(kind):
        s['transition'] = kind
        s['transitions'] += 1
        s['last_transition_sample'] = s['samples']

    def select(kind):
        s['index'] = word & 7
        s['selections'] += 1
        if s['index'] == p['palette_target']:
            s['target_selections'] += 1
            if not s['first_target_sample']:
                s['first_target_sample'] = s['samples']
        s.update(selection_pending=False, completed_excursion=False)
        if mode == 7:
            s['stage'] = 1
            s['maximum_stage'] = max(1, s['maximum_stage'])
            if not s['first_activation_sample']:
                s['first_activation_sample'] = s['samples']
        transition(kind)

    if mode == 8 and s['white_remaining']:
        s['white_remaining'] -= 1
        if not s['white_remaining']:
            s['selection_pending'] = True
        return
    if s['selection_pending']:
        select(2 if mode == 7 else 10)
        return
    if mode == 8 and s['index'] < 0:
        select(1)
        return
    s['net'] += 2*word.bit_count()-32
    s['words'] += 1
    if s['words'] < p['palette_window_words']:
        return
    net = s['net']
    magnitude = abs(net)
    s.update(last_window_net=net, net=0, words=0)
    if mode == 7:
        stage = s['stage']
        if not stage:
            if magnitude >= p['palette_stage_net']:
                s['selection_pending'] = True
            return
        threshold = p['palette_stage_net'] + min(stage, 3)*p['palette_stage_increment']
        if magnitude >= threshold:
            if stage < 4:
                s['stage'] += 1
                s['maximum_stage'] = max(s['maximum_stage'], s['stage'])
                transition(5 if s['stage'] == 4 else 3)
                if s['stage'] == 4 and not s['completed_excursion']:
                    s['completed'] += 1
                    s['completed_excursion'] = True
                    s['target_completed'] += int(s['index'] == p['palette_target'])
        else:
            s['stage'] -= 1
            if not s['stage']:
                s.update(index=-1, completed_excursion=False)
                s['returns'] += 1
                transition(6)
            else:
                transition(4)
    elif magnitude >= p['palette_leap_net']:
        s.update(index=-1, white_remaining=p['palette_white_words'])
        s['leaps'] += 1
        transition(9)
    elif magnitude >= p['palette_stage_net']:
        direction = 1 if net < 0 else -1
        s['index'] = (s['index']+direction) % 8
        if s['index'] == p['palette_target'] and not s['first_target_sample']:
            s['first_target_sample'] = s['samples']
        s['steps'] += 1
        s['displacement_steps'] += direction
        transition(7 if direction > 0 else 8)


def window_tail(words, threshold):
    """Exact integer counting, converted to a probability only at the end."""
    bits = 32*words
    ways = 1
    total = 0
    for k in range(bits+1):
        if abs(2*k-bits) >= threshold:
            total += ways
        ways = ways*(bits-k)//(k+1)
    return total / (1 << bits)


def null_model(settings):
    p = validate(settings)
    tail = window_tail(p['palette_window_words'], p['palette_stage_net'])
    leap = window_tail(p['palette_window_words'], p['palette_leap_net'])
    return dict(algorithm=ALGORITHM, assumption='independent fair raw bits',
                window_bits=32*p['palette_window_words'], activation_probability=tail,
                stage_probabilities=[window_tail(p['palette_window_words'],
                    p['palette_stage_net']+i*p['palette_stage_increment']) for i in range(4)],
                rainbow_leap_probability=leap,
                rainbow_each_direction_probability=(tail-leap)/2,
                rainbow_hold_probability=1-tail,
                selection_probability=1/8)


def simulate(mode, settings, words, repetitions, seed):
    """SplitMix64-v1 seeded Monte Carlo; never an acquisition source."""
    p = validate(settings)
    if mode not in (7, 8) or not 1 <= words <= 100000 or not 1 <= repetitions <= 10000:
        raise ValueError('simulation bounds exceeded')
    if words*repetitions > 10000000:
        raise ValueError('simulation work budget exceeded')
    mask = (1 << 64)-1
    stream = seed & mask
    rows = []
    for _ in range(repetitions):
        s = initial()
        run = window_bits = window_ones = 0
        last_bit = None
        health_failed = False
        for _ in range(words):
            stream = (stream+0x9e3779b97f4a7c15) & mask
            value = stream
            value = ((value ^ (value >> 30))*0xbf58476d1ce4e5b9) & mask
            value = ((value ^ (value >> 27))*0x94d049bb133111eb) & mask
            value ^= value >> 31
            word = value & 0xffffffff
            for position in range(32):
                bit = (word >> position) & 1
                run = run+1 if bit == last_bit else 1
                last_bit = bit
                window_bits += 1
                window_ones += bit
                health_failed |= run >= 64
                if window_bits == 1024:
                    health_failed |= not 384 <= window_ones <= 640
                    window_bits = window_ones = 0
            if health_failed:
                break
            sample(s, word, mode, p)
        rows.append(dict(s, health_failed=health_failed))
    metrics=('selections','completed','returns','steps','leaps','displacement_steps',
             'first_activation_sample','first_target_sample','maximum_stage')
    distributions={key:dict(sorted(Counter(row[key] for row in rows).items())) for key in metrics}
    return dict(algorithm=ALGORITHM, synthetic_data=True, generator='splitmix64-low32-v1',
                seed=seed, words=words, repetitions=repetitions, outcomes=rows,
                distributions=distributions,
                time_basis='accepted samples; first-event zero means right-censored at stop/budget',
                health_failures=sum(row['health_failed'] for row in rows),
                initial_health='fresh run/window; failures retained, not resampled',
                probability_resolution=1/repetitions)


def score(samples, settings):
    """Replay healthy raw words in export order; retain actual acquisition times."""
    p = validate(settings)
    mode = settings['mode']
    if mode not in (7, 8):
        raise ValueError('palette scoring requires White-to-Color or Rainbow')
    state = initial()
    history = []
    first_activation = first_target = None
    last_time = 0
    for record in samples:
        if not record['healthy']:
            continue
        sample(state, record['word'], mode, p)
        if state['transition']:
            at = record['t_us']
            row = dict(sample=state['samples'], attempt=record['attempt_i'], t_us=at,
                       transition=state['transition'], index=state['index'], stage=state['stage'],
                       since_previous_transition_us=at-last_time)
            history.append(row)
            last_time = at
            if first_activation is None and state['stage'] > 0:
                first_activation = at
            if first_target is None and state['index'] == p['palette_target']:
                first_target = at
    return dict(algorithm=ALGORITHM, mode=mode, parameters=p, state=state,
                first_activation_us=first_activation, first_target_us=first_target,
                angular_displacement_degrees=45*state['displacement_steps'],
                displacement_convention='unwrapped adjacent steps only; leaps recorded separately',
                transition_history=history, null_model=null_model(settings),
                inferentially_eligible=False)


if __name__ == '__main__':
    import argparse
    import json
    parser = argparse.ArgumentParser(description='Reproducible palette null simulations (synthetic)')
    parser.add_argument('--mode', type=int, choices=(7, 8), required=True)
    parser.add_argument('--settings', help='JSON settings; default v2 parameters when omitted')
    parser.add_argument('--words', type=int, default=4096)
    parser.add_argument('--repetitions', type=int, default=1000)
    parser.add_argument('--seed', type=int, required=True)
    args = parser.parse_args()
    if args.settings:
        with open(args.settings, encoding='utf-8') as handle:
            parameters = json.load(handle)
    else:
        parameters = dict(DEFAULTS)
    print(json.dumps(simulate(args.mode, parameters, args.words, args.repetitions, args.seed),
                     allow_nan=False))
