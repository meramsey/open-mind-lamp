#!/usr/bin/env python3
"""Check PDF page bounds, text, metadata, bookmarks and links; render review images."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import fitz
from PIL import Image, ImageDraw


def validate(path,render_dir):
    document=fitz.open(path);assert len(document)>=8, 'Manual unexpectedly short'
    version=(Path(__file__).resolve().parents[1]/'VERSION').read_text().strip()
    assert 'v'+version in document.metadata['title']
    assert document.metadata['author']=='Open Mind Lamp contributors'
    assert len(document.get_toc())>=10, 'Missing clickable outline'
    pages=[];links=0;minimum=100;previews=[]
    for number,page in enumerate(document):
        text=page.get_text();assert len(text.strip())>60, f'Blank/missing content page {number+1}'
        for block in page.get_text('dict')['blocks']:
            for line in block.get('lines',[]):
                for span in line['spans']:
                    box=fitz.Rect(span['bbox']);assert box.x0>=-1 and box.y0>=-1 and box.x1<=page.rect.width+1 and box.y1<=page.rect.height+1, f'Text overflow page {number+1}: {span["text"][:40]}'
                    if span['text'].strip():minimum=min(minimum,span['size'])
        for link in page.get_links():
            links+=1
            if link['kind']==fitz.LINK_GOTO:assert 0<=link['page']<len(document)
            if 'uri' in link:assert not link['uri'].startswith('file:') and '/home/' not in link['uri']
        pix=page.get_pixmap(matrix=fitz.Matrix(.8,.8));preview=render_dir/f'{path.stem}-page-{number+1:02d}.png';pix.save(preview);previews.append(preview)
        pages.append({'page':number+1,'characters':len(text),'links':len(page.get_links())})
    assert minimum>=7, f'Unreadably small text {minimum}'
    assert links>=15, 'Missing links/TOC'
    sheet=Image.new('RGB',(1000,300*((len(previews)+4)//5)),'#dce5ea');draw=ImageDraw.Draw(sheet)
    for i,preview in enumerate(previews):
        image=Image.open(preview).convert('RGB');image.thumbnail((185,270));x=(i%5)*200+7;y=(i//5)*300+20;sheet.paste(image,(x,y));draw.text((x,y-16),str(i+1),fill='black')
    sheet.save(render_dir/(path.stem+'-contact-sheet.png'))
    return {'file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'pages':pages,
            'outline_entries':len(document.get_toc()),'links':links,'minimum_text_pt':minimum,'bounds_pass':True}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('directory',type=Path);parser.add_argument('--renders',type=Path,required=True)
    args=parser.parse_args();args.renders.mkdir(parents=True,exist_ok=True)
    version=(Path(__file__).resolve().parents[1]/'VERSION').read_text().strip()
    files=sorted(args.directory.glob('Open_Mind_Lamp_*_v'+version+'.pdf'));assert len(files)==2
    results=[validate(file,args.renders) for file in files]
    (args.directory/'pdf-validation.json').write_text(json.dumps(results,indent=2)+'\n')
    print([(r['file'],len(r['pages']),r['links'],r['minimum_text_pt']) for r in results])
