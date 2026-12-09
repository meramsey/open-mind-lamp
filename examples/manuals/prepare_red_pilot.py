#!/usr/bin/env python3
"""Create the manual's six-pair red-target pilot plan from an operator's apparatus file.
No network/device access. Does not claim that placeholders or planning assumptions
are observations. --software-example is solely for a labeled offline rehearsal.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'analysis/src'))
import study


def prepare(apparatus_path,software_example=False):
    raw=apparatus_path.read_bytes();apparatus=json.loads(raw)
    if not software_example and ('REPLACE:' in raw.decode() or apparatus.get('record_type')=='TEMPLATE_NOT_A_PHYSICAL_OBSERVATION'):
        raise ValueError('Replace template fields and record_type with actual observations before preparing a real pilot')
    if apparatus['settings']['mode']!=9:raise ValueError('Fixed-color pilot requires mode 9 in the actual apparatus settings')
    if not software_example and apparatus['settings'].get('channel_order_confirmed') is not True:
        raise ValueError('Confirm physical RGB/GRB calibration before a real target-color pilot')
    plan=json.loads((ROOT/'examples/study/study-plan.synthetic.json').read_text())
    plan.update(study_id='red-target-pilot-example' if software_example else 'red-target-pilot',
        protocol_id='red-target-paired-pilot-v1',
        hypothesis='Predeclared pilot: red hit fraction is higher in intention than matched control sessions.',
        primary_outcome='fixed_eight_way_color_hit_fraction',words_per_session=256,blocks=6,
        minimum_effect=.05,target_power=.8,status='pilot',external_registration=None,
        analysis_environment='Python 3.12 standard library; archived project analysis sources')
    plan['apparatus']={key:apparatus[key] for key in plan['apparatus'] if key not in ['manifest_path','manifest_sha256']}
    plan['apparatus'].update(manifest_path='apparatus_manifest.json',manifest_sha256=hashlib.sha256(raw).hexdigest())
    plan['allocation'].update(blocking_factors=['color_protocol'],direction_levels=['high'])
    plan['analysis']['statistic']='paired_color_session_hit_fraction_difference'
    plan['color_outcome']={'schema':'fixed-eight-way-color-v1','blocks':32,'words_per_block':8,
        'target_index':0,'palette_version':'open-mind-lamp-palette-v1','mapping':'word-low-3-bits-v1',
        'sidedness':'greater','choice_attempt_position':'first_attempt_per_block'}
    plan['policies']['exclusion']='Only prospectively defined integrity failure; retain every attempt and deviation.'
    plan['power_calculation'].update(replicates=100,missing_rate=.02,fault_rate=.02,exclusion_rate=0.0)
    study.validate_plan(plan)
    return plan


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apparatus',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--software-example',action='store_true')
    args=parser.parse_args()
    try:
        plan=prepare(args.apparatus,args.software_example)
        with args.output.open('x') as output:json.dump(plan,output,indent=2);output.write('\n')
    except (ValueError,FileExistsError) as error:parser.error(str(error))
    print('Plan created; planning assumptions and pilot status are not observed evidence.')
