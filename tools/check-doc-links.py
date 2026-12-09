#!/usr/bin/env python3
"""Validate project Markdown files, local assets and heading links without network access."""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import unquote, urlparse
import markdown

ROOT=Path(__file__).resolve().parents[1]


class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[];self.ids=set()
    def handle_starttag(self,tag,attrs):
        values=dict(attrs)
        if 'id' in values:self.ids.add(values['id'])
        for key in ('href','src'):
            if key in values:self.links.append(values[key])


def parse(path):
    result=Links();result.feed(markdown.markdown(path.read_text(),extensions=['toc','tables','fenced_code','attr_list','md_in_html']))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    paths=sorted(set(ROOT.glob('*.md')) | {p for folder in ['docs','hardware','examples'] for p in (ROOT/folder).rglob('*.md')})
    cache={p.resolve():parse(p) for p in paths};errors=[];local=0;external=set()
    for path,document in cache.copy().items():
        for href in document.links:
            url=urlparse(href)
            if url.scheme or href.startswith('//'):external.add(href);continue
            target=(path.parent/unquote(url.path)).resolve() if url.path else path
            if not target.is_relative_to(ROOT) or not target.exists():errors.append(f'{path.relative_to(ROOT)}: missing {href}');continue
            local+=1
            if url.fragment and target.suffix.lower()=='.md':
                if target not in cache:cache[target]=parse(target)
                if unquote(url.fragment) not in cache[target].ids:errors.append(f'{path.relative_to(ROOT)}: missing anchor {href}')
    report={'markdown_files':len(paths),'local_links_checked':local,'external_links_inventoried_not_requested':sorted(external),'errors':errors}
    if args.output:args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(f'{len(paths)} Markdown files; {local} local links; {len(errors)} errors')
    if errors:raise SystemExit('\n'.join(errors))
