#!/usr/bin/env python3
"""Collect the lamp's bounded read-only RNG-to-frame trace without adding samples.

Gaps are written explicitly. The saved trace is replayable only when the sequence
is complete for its reset/boot segment; this collector never fills or fabricates
missing device events.
"""
import argparse
from datetime import datetime, timezone
import getpass
import json
import os
from pathlib import Path
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def write_record(handle, record):
    handle.write(json.dumps(record, separators=(',', ':'), allow_nan=False)+'\n')
    handle.flush()
    os.fsync(handle.fileno())


def capture(base_url, token, output, seconds, interval, retries):
    if output.exists():
        raise FileExistsError(f'refusing to overwrite trace: {output}')
    output.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    cursor=2**64-1; identity=None; gaps=0; disconnects=0; checkpointed=False; started=time.monotonic()
    with os.fdopen(fd,'w',encoding='utf-8') as handle:
        write_record(handle,{'type':'collector_header','schema':1,'experimental_record':False,
            'started_utc':datetime.now(timezone.utc).isoformat(),
            'transport':'read-only local HTTP polling; authorization token not archived',
            'poll_interval_seconds':interval,'bounded_ram_events':64})
        while time.monotonic()-started<seconds:
            request=Request(base_url.rstrip('/')+f'/api/rng/trace?after={cursor}',
                headers={'Authorization':f'Bearer {token}','Cache-Control':'no-store'})
            response=None; last_error=None; transient_failures=0; last_failure_reason=''
            for attempt in range(retries+1):
                try:
                    with urlopen(request,timeout=3) as http:
                        response=http.read(256*1024+1)
                    if len(response)>256*1024: raise ValueError('trace response exceeded 256 KiB')
                    last_error=None; break
                except HTTPError as error:
                    if error.code in (401,403): raise PermissionError(f'trace endpoint rejected credentials (HTTP {error.code})') from None
                    last_error=f'http_{error.code}'
                except (URLError,TimeoutError,OSError) as error:
                    last_error=type(error).__name__
                transient_failures+=1; last_failure_reason=last_error
                if attempt<retries:
                    time.sleep(min(.1*(2**attempt),.8))
            if last_error:
                disconnects+=1
                write_record(handle,{'type':'collector_disconnect','at_utc':datetime.now(timezone.utc).isoformat(),
                    'after_seq':cursor,'reason':last_error,'retry_count':retries})
                time.sleep(interval)
                continue
            if transient_failures:
                disconnects+=1
                write_record(handle,{'type':'collector_reconnect','at_utc':datetime.now(timezone.utc).isoformat(),
                    'after_seq':cursor,'reason':last_failure_reason,'retry_count':transient_failures})
            snapshot=json.loads(response)
            if snapshot.get('type')!='rng_pipeline_trace' or snapshot.get('schema')!=2 or snapshot.get('experimental_record') is not False:
                raise ValueError('unsupported device trace schema/contract')
            device=(snapshot.get('device_id'),snapshot.get('boot_id'))
            starting_checkpoint=identity is None
            if identity is None:
                identity=device
            elif device!=identity:
                write_record(handle,{'type':'collector_boot_boundary','previous_device_boot':identity,
                    'new_device_boot':device,'after_seq':cursor,'at_utc':datetime.now(timezone.utc).isoformat()})
                identity=device; cursor=0; starting_checkpoint=True
            metadata={key:value for key,value in snapshot.items() if key!='events'}
            events=snapshot.get('events')
            if not isinstance(events,list): raise ValueError('trace events must be a JSON array')
            oldest=snapshot.get('oldest_seq'); latest=snapshot.get('latest_seq')
            if type(oldest) is not int or type(latest) is not int or oldest<1 or latest<0:
                raise ValueError('invalid trace sequence metadata')
            if starting_checkpoint:
                checkpoint=metadata.get('replay_checkpoint')
                if not isinstance(checkpoint,dict) or checkpoint.get('event_seq')!=latest:
                    raise ValueError('device did not provide a consistent replay checkpoint')
                write_record(handle,{'type':'collector_checkpoint','metadata':metadata})
                cursor=latest; checkpointed=True
                time.sleep(min(interval,max(0,seconds-(time.monotonic()-started))))
                continue
            write_record(handle,{'type':'snapshot','metadata':metadata})
            expected=cursor+1
            if latest>=expected and oldest>expected:
                gaps+=1
                write_record(handle,{'type':'collector_gap','first_missing_seq':expected,
                    'last_missing_seq':oldest-1,'reported_oldest_seq':oldest,
                    'after_seq':cursor,'at_utc':datetime.now(timezone.utc).isoformat()})
                cursor=oldest-1
            for event in events:
                if not isinstance(event,dict) or type(event.get('seq')) is not int:
                    raise ValueError('malformed trace event sequence')
                sequence=event['seq']
                if sequence<=cursor:
                    write_record(handle,{'type':'collector_duplicate_ignored','seq':sequence,
                        'after_seq':cursor,'at_utc':datetime.now(timezone.utc).isoformat()})
                    continue
                if sequence!=cursor+1:
                    gaps+=1
                    write_record(handle,{'type':'collector_gap','first_missing_seq':cursor+1,
                        'last_missing_seq':sequence-1,'reported_oldest_seq':oldest,
                        'after_seq':cursor,'at_utc':datetime.now(timezone.utc).isoformat()})
                write_record(handle,{'type':'event','event':event})
                cursor=sequence
            if cursor<latest:
                gaps+=1
                write_record(handle,{'type':'collector_gap','first_missing_seq':cursor+1,
                    'last_missing_seq':latest,'reported_oldest_seq':oldest,
                    'after_seq':cursor,'at_utc':datetime.now(timezone.utc).isoformat()})
                cursor=latest
            time.sleep(min(interval,max(0,seconds-(time.monotonic()-started))))
        summary={'type':'collector_end','after_seq':cursor,'gaps':gaps,'disconnects':disconnects,
            'checkpointed':checkpointed,'complete_sequence':checkpointed and gaps==0,
            'at_utc':datetime.now(timezone.utc).isoformat()}
        write_record(handle,summary)
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default='http://192.168.4.1')
    parser.add_argument('--seconds',type=float,default=15)
    parser.add_argument('--interval',type=float,default=.2)
    parser.add_argument('--retries',type=int,default=3)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--token-env',default='OML_TOKEN')
    args=parser.parse_args()
    if not 1<=args.seconds<=3600 or not .05<=args.interval<=.5 or not 0<=args.retries<=8:
        parser.error('bounded trace capture requires 1..3600 seconds, 0.05..0.5 second polling, and 0..8 retries')
    token=os.environ.get(args.token_env) or getpass.getpass('Lamp admin token: ')
    if not token or len(token)!=64: parser.error('expected a 64-character admin token')
    try:
        result=capture(args.url,token,args.output,args.seconds,args.interval,args.retries)
        print(json.dumps({'output':str(args.output),'complete_sequence':result['complete_sequence'],
                          'gaps':result['gaps'],'disconnects':result['disconnects']},indent=2))
        return 0 if result['complete_sequence'] else 2
    except (OSError,ValueError,PermissionError) as error:
        print(f'Trace collection failed: {error}',file=sys.stderr); return 1


if __name__=='__main__': sys.exit(main())
