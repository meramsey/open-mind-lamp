#!/usr/bin/env python3
"""Check optimized ESP32-S3 application call paths, without accessing a device.

Xtensa `entry` includes locals, outgoing arguments and compiler-generated clones.
This is a conservative application-frame budget, NOT a whole-SDK stack proof:
task dispatch, library/driver calls and interrupts have separate reviewed reserves.
See docs/stack-budget.md for assumptions and required hardware high-water checks.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def application(name):
    return name == 'app_main' or bool(re.match(r'_Z(?:N|NK|ZN|ZNK)3oml', name))


def disassembly(text):
    functions = {}
    current = None
    registers = {}
    for line in text.splitlines():
        symbol = re.match(r'^([0-9a-f]+) <(.+)>:$', line)
        if symbol:
            current = int(symbol[1], 16)
            functions[current] = dict(name=symbol[2], frame=None, calls=set(), indirect=0, dynamic=False)
            registers = {}
            continue
        instruction = re.match(r'^\s*[0-9a-f]+:\s+[0-9a-f]+\s+(\S+)\s*(.*)', line)
        if current is None or not instruction:
            continue
        op, args = instruction.groups()
        node = functions[current]
        if op == 'entry' and node['frame'] is None:
            match = re.fullmatch(r'a1,\s*(0x[0-9a-f]+|\d+)', args)
            if not match and application(node['name']):
                raise ValueError('Unrecognized Xtensa frame: ' + line)
            if match:
                node['frame'] = int(match[1], 0)
        elif op == 'movsp' or re.match(r'a1\s*,', args) and op in ('sub', 'subx2', 'addi', 'add', 'mov', 'mov.n'):
            node['dynamic'] = True
        if op.startswith('callx'):
            target = registers.get(args.strip())
            if target is None:
                node['indirect'] += 1
            else:
                node['calls'].add(target)
            registers = {}
        elif op.startswith('call') or op == 'j':
            target = re.match(r'([0-9a-f]+)\s+<', args)
            if target:
                node['calls'].add(int(target[1], 16))
            registers = {}
        elif op == 'l32r':
            reg = args.split(',')[0]
            literal = re.search(r'\(([0-9a-f]+) <.+>\)', args)
            registers.pop(reg, None)
            if literal:
                registers[reg] = int(literal[1], 16)
        elif op.startswith(('b', 'ret')):
            registers = {}
        elif not op.startswith(('s8', 's16', 's32')):
            registers.pop(args.split(',')[0], None)
    return functions


def peak(functions, root, path=()):
    node = functions[root]
    # JSON is pre-scanned to at most eight containers, plus a primitive leaf.
    recursive_json = 'unique_recovered_keys' in node['name'] or 'unique_json_keys' in node['name']
    if root in path:
        # stop() sets stopping_ before finalization; an I/O-failure reentry returns
        # at its guard without entering the compiler-generated stop body again.
        if node['name'] == '_ZN3oml7Session4stopEPKc':
            return node['frame'], [node['name']]
        finalization_reentry = ('color_choice' in node['name'] or 'finish_missing_color_choices' in node['name']) and any(
            functions[parent]['name'] == '_ZN3oml7Session4stopEPKc' for parent in path)
        if not recursive_json and not (finalization_reentry and path.count(root) == 1):
            raise ValueError('Unbudgeted application recursion: ' + node['name'])
        if recursive_json and path.count(root) >= 9:
            return 0, []
    if node['frame'] is None or node['dynamic']:
        raise ValueError('Unknown/dynamic application frame: ' + node['name'])
    best = (0, [])
    for callee in node['calls']:
        if callee in functions and application(functions[callee]['name']):
            candidate = peak(functions, callee, path + (root,))
            if candidate[0] > best[0]:
                best = candidate
    return node['frame'] + best[0], [node['name']] + best[1]


def evaluate(functions, config, http_stack):
    app = {address: node for address, node in functions.items() if application(node['name'])}
    errors = []
    for node in app.values():
        if node['frame'] is None or node['dynamic'] or node['frame'] > 3072:
            errors.append('Application frame exceeds 3072 bytes or is unknown/dynamic: ' + node['name'])
        reviewed_indirect = node['name'].startswith(tuple('_ZN3oml7Session' + suffix for suffix in
            ('10write_lineE', '4syncE', '5startE', '4stopE', '5clearE'))) or node['name'] == '_ZN3oml14HardwareSource4readERm'
        if node['indirect'] and not (reviewed_indirect and node['indirect'] <= 2):
            errors.append('New indirect application call requires explicit stack review: ' + node['name'])
    # Indirect library callbacks are covered by the reserves, not silently assigned zero stack.
    # main/run_lamp also invokes the small readiness callback; its budget is included in reserve.
    groups = [
        ('main', lambda n: n == 'app_main', config['CONFIG_ESP_MAIN_TASK_STACK_SIZE'], 3072, config['CONFIG_ESP_MAIN_TASK_STACK_SIZE']//4),
        ('http', lambda n: n.startswith(('_ZN3omlL3getE', '_ZN3omlL4postE')), http_stack, 3072, http_stack//4),
        ('system_event', lambda n: n.startswith('_ZN3omlL6eventsE'), config['CONFIG_ESP_SYSTEM_EVENT_TASK_STACK_SIZE'], 1024, 512),
        ('timer', lambda n: 'network_init' in n and ('clE' in n or '_FUN' in n), config['CONFIG_ESP_TIMER_TASK_STACK_SIZE'], 1536, 896),
        ('wifi_callback', lambda n: 'receive_callback' in n or 'send_callback' in n, None, 0, 0),
    ]
    report = []
    for label, select, stack, reserve, margin in groups:
        roots = [address for address, node in app.items() if select(node['name'])]
        if not roots:
            errors.append('Missing task/callback roots: ' + label)
            continue
        candidates = [peak(functions, address) for address in roots]
        used, chain = max(candidates, key=lambda item: item[0])
        headroom = None if stack is None else stack - reserve - used
        passed = used <= 512 if stack is None else headroom >= margin
        if not passed:
            errors.append(f'{label}: application path {used} + reserve {reserve} leaves {headroom}, needs {margin}')
        report.append(dict(task=label, application_peak=used, chain=chain, stack_bytes=stack,
                           sdk_dispatch_reserve=reserve, minimum_headroom=margin,
                           remaining_headroom=headroom, passed=passed))
    startup = None
    main_roots = [address for address, node in app.items() if node['name'] == 'app_main']
    init_roots = [address for address, node in app.items() if node['name'] == '_ZN3oml7Session4initEv']
    if main_roots and init_roots:
        used, chain = peak(functions, init_roots[0])
        startup = dict(application_peak=app[main_roots[0]]['frame']+used, chain=['app_main']+chain)
    else:
        errors.append('Missing startup recovery path')
    return dict(passed=not errors, errors=errors, tasks=report, startup_recovery=startup,
                application_frames={node['name']: node['frame'] for node in app.values()},
                unresolved_indirect_calls={node['name']: node['indirect'] for node in app.values() if node['indirect']},
                limitation='Application-owned optimized frames only; SDK/ISR/callback reserves require physical high-water validation.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--elf', type=Path, required=True)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--objdump', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    config = {key: int(value) for key, value in re.findall(r'^(CONFIG_\w+STACK_SIZE)=(\d+)$', args.config.read_text(), re.M)}
    source = (ROOT / 'firmware/main/api/server.cpp').read_text()
    http = re.search(r'constexpr size_t http_stack_size=(\d+);', source)
    if not http or 'config.stack_size=http_stack_size;' not in source:
        raise ValueError('HTTP stack configuration changed; review the task budget')
    depth = (ROOT / 'firmware/main/storage/bounded_json.hpp').read_text()
    if not re.search(r'json_max_depth=8;', depth):
        raise ValueError('JSON recursion bound changed; review the parser reserve')
    result = subprocess.run([args.objdump, '-d', str(args.elf)], capture_output=True, text=True, check=True)
    report = evaluate(disassembly(result.stdout), config, int(http[1]))
    report['elf'] = str(args.elf)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    for task in report['tasks']:
        print(f"{task['task']}: application={task['application_peak']} reserve={task['sdk_dispatch_reserve']} "
              f"headroom={task['remaining_headroom']} pass={task['passed']}")
    if not report['passed']:
        raise SystemExit('Target stack budget FAILED: ' + '; '.join(report['errors']))


if __name__ == '__main__':
    main()
