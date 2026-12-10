#!/usr/bin/env python3
"""Package public integration sources from an exact Git commit; never read device data."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[1]
PREFIX='integrations/homeassistant/'


def package(ref,output):
    git=lambda *args:subprocess.check_output(['git','-C',str(ROOT),*args])
    commit=git('rev-parse',ref+'^{commit}').decode().strip()
    epoch=int(git('show','-s','--format=%ct',commit))
    names=git('ls-tree','-r','--name-only',commit,'--',PREFIX+'custom_components/open_mind_lamp').decode().splitlines()
    assert names and all(Path(name).suffix in ('.py','.json','.yaml') for name in names)
    payloads={name.removeprefix(PREFIX):git('show',commit+':'+name) for name in names}
    payloads['custom_components/open_mind_lamp/LICENSE']=git('show',commit+':LICENSE')
    version=json.loads(payloads['custom_components/open_mind_lamp/manifest.json'])['version']
    output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists():raise FileExistsError('Refusing to replace an existing package')
    date=datetime.datetime.fromtimestamp(epoch,datetime.timezone.utc).timetuple()[:6]
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,data in sorted(payloads.items()):
            entry=zipfile.ZipInfo(name,date);entry.compress_type=zipfile.ZIP_DEFLATED;entry.external_attr=0o100644<<16
            archive.writestr(entry,data)
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None and set(archive.namelist())==set(payloads)
        assert all(archive.read(name)==data for name,data in payloads.items())
    manifest={'file':output.name,'source_commit':commit,'integration_version':version,'tested_home_assistant':'2026.12.1',
              'bytes':output.stat().st_size,'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),
              'files':{name:hashlib.sha256(data).hexdigest() for name,data in sorted(payloads.items())}}
    output.with_suffix('.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({key:value for key,value in manifest.items() if key!='files'},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--ref',required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();package(args.ref,args.output)
