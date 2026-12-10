"""Validate bounded visual-override descriptors independently of RNG statistics."""
import math
import re

AUDIT_KEYS={'layer','pattern','request_id','start_us','end_us','transition_us','hue','saturation','brightness','start_brightness','enabled','start_hue','start_saturation','follow_ambient'}


def validate_audit(a):
    if not isinstance(a,dict) or set(a)!=AUDIT_KEYS:raise ValueError('Invalid output-layer descriptor fields')
    if a['layer'] not in ('ambient','quiet','manual','alert','urgent','calibration','protection','duo'):raise ValueError('Unknown output layer')
    if a['pattern'] not in ('solid','pulse','flash') or type(a['enabled']) is not bool:raise ValueError('Invalid output pattern/enabled')
    if type(a['follow_ambient']) is not bool:raise ValueError('Invalid ambient-follow flag')
    for key,limit in [('hue',360),('start_hue',360),('saturation',1),('start_saturation',1),('brightness',.125),('start_brightness',.125)]:
        value=a[key]
        if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=limit:raise ValueError('Invalid output range')
    for key in ['start_us','end_us','transition_us']:
        if type(a[key]) is not int or a[key]<0:raise ValueError('Invalid output timing')
    if a['transition_us']>30000000:raise ValueError('Output transition exceeds bound')
    if a['layer'] in ('manual','alert','urgent'):
        if not isinstance(a['request_id'],str) or not re.fullmatch('[0-9a-f]{32}',a['request_id']):raise ValueError('Invalid output request identity')
        duration=a['end_us']-a['start_us']
        if not 100000<=duration<=86400000000 or a['transition_us']>duration:raise ValueError('Invalid output duration')
    elif a['request_id']!='':raise ValueError('Unexpected output request identity')
    return a


def output_brightness(a,now,underlying_brightness=0):
    validate_audit(a)
    if a['layer'] in ('manual','alert','urgent') and not a['start_us']<=now<a['end_us']:raise ValueError('Expired output override displayed')
    elapsed=max(0,now-a['start_us'])
    progress=min(1,elapsed/a['transition_us']) if a['transition_us'] else 1
    target=underlying_brightness if a['follow_ambient'] else a['brightness'] if a['enabled'] else 0
    value=a['start_brightness']+(target-a['start_brightness'])*progress
    if a['pattern']=='pulse':value*=.5-.5*math.cos(elapsed/1e6*math.pi)
    if a['pattern']=='flash':value*=1 if elapsed%2000000<1000000 else 0
    on=a['layer'] not in ('quiet','protection') and (a['enabled'] or progress<1)
    return max(0,min(.125,value)),on
