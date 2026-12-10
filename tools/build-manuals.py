#!/usr/bin/env python3
"""Render the Markdown manuals with fixed metadata, local assets and pinned fonts.
No external resources, device access or private data are used.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlparse, unquote
import markdown
from markdown.extensions.toc import slugify
from weasyprint import HTML, CSS, default_url_fetcher

ROOT=Path(__file__).resolve().parents[1]
MANUALS=ROOT/'docs/manuals'
BOOKS={'owners-manual.md':'Open_Mind_Lamp_Owners_Manual',
       'experiment-validation-handbook.md':'Open_Mind_Lamp_Experiment_Validation_Handbook'}


def local_fetch(url):
    parsed=urlparse(url)
    if parsed.scheme=='data':return default_url_fetcher(url)
    if parsed.scheme!='file':raise ValueError('External rendering resource forbidden: '+url)
    path=Path(unquote(parsed.path)).resolve()
    if not path.is_relative_to(ROOT):raise ValueError('Rendering resource outside repository')
    return default_url_fetcher(url)


def render(source,output,version,epoch):
    text=source.read_text();title=text.splitlines()[0].removeprefix('# ').strip()
    if 'v'+version not in title:raise ValueError('Manual version/title does not match VERSION')
    toc=re.search(r'<!-- TOC -->(.*?)<!-- /TOC -->',text,re.S)
    if not toc:raise ValueError('Missing maintainable Markdown contents block')
    rendered_text=text[:toc.start()]+'[TOC]'+text[toc.end():]
    expected={slugify(heading,'-') for heading in re.findall(r'^## (.+)$',rendered_text,re.M)}
    actual=set(re.findall(r'\]\(#([^)]*)\)',toc[1]))
    if actual!=expected:raise ValueError('Markdown contents differ from manual chapters: '+str(actual^expected))
    body=markdown.markdown(rendered_text,extensions=['toc','tables','fenced_code','attr_list','md_in_html'],
                           extension_configs={'toc':{'title':'Contents','toc_depth':'2'}})
    source_ref=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip() if '-' in version else 'v'+version
    def link(match):
        href=match[1]
        if href.startswith(('#','https://','http://','mailto:')):return match[0]
        relative,_,fragment=href.partition('#');path=(source.parent/unquote(relative)).resolve()
        if not path.is_relative_to(ROOT) or not path.exists():raise ValueError('Broken local manual link: '+href)
        return 'href="https://github.com/meramsey/open-mind-lamp/blob/'+source_ref+'/'+path.relative_to(ROOT).as_posix()+('#'+fragment if fragment else '')+'"'
    body=re.sub(r'href="([^"]+)"',link,body)
    html='<!doctype html><html lang="en"><head><meta charset="utf-8"><title>'+title+'</title><meta name="author" content="Open Mind Lamp contributors"><meta name="description" content="Official v'+version+' manual; Markdown source and reproducible build tooling included."></head><body>'+body+'</body></html>'
    html=html.replace('Official v','Development v' if '-' in version else 'Official v')
    css=(MANUALS/'manual.css').read_text().replace('v0.3.0','v'+version)
    document=HTML(string=html,base_url=str(source.parent)+'/',url_fetcher=local_fetch).render(stylesheets=[CSS(string=css,base_url=str(MANUALS)+'/',url_fetcher=local_fetch)])
    timestamp=datetime.fromtimestamp(epoch,timezone.utc).isoformat()
    document.metadata.created=timestamp;document.metadata.modified=timestamp
    inputs=[source,MANUALS/'manual.css',ROOT/'VERSION',ROOT/'hardware/enclosures/previews/hero.png']
    inputs += sorted(path for path in (MANUALS/'assets').rglob('*') if path.is_file())
    input_hashes={path.relative_to(ROOT).as_posix():hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs}
    identifier=hashlib.sha256((json.dumps(input_hashes,sort_keys=True)+version+str(epoch)+source_ref).encode()).digest()
    document.write_pdf(output,pdf_identifier=identifier,pdf_tags=True)
    return {'source':source.relative_to(ROOT).as_posix(),'file':output.name,'pages':len(document.pages),
            'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
            'input_sha256':input_hashes,'source_ref':source_ref}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    version=(ROOT/'VERSION').read_text().strip()
    epoch=int(os.environ.get('SOURCE_DATE_EPOCH') or subprocess.check_output(['git','-C',str(ROOT),'show','-s','--format=%ct','HEAD'],text=True))
    errors=[]
    class Capture(logging.Handler):
        def emit(self,record):
            if record.levelno>=logging.ERROR:errors.append(record.getMessage())
    handler=Capture();logging.getLogger('weasyprint').addHandler(handler)
    results=[]
    for source,name in BOOKS.items():results.append(render(MANUALS/source,args.output/(name+'_v'+version+'.pdf'),version,epoch))
    if errors:raise RuntimeError('PDF resource/render errors: '+'; '.join(errors))
    (args.output/'manuals-manifest.json').write_text(json.dumps({'version':version,'source_date_epoch':epoch,'manuals':results},indent=2)+'\n')
    print(json.dumps(results,indent=2))


if __name__=='__main__':main()
