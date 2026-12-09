#!/usr/bin/env python3
"""Original Open Mind Lamp explanatory SVG artwork (not mechanical drawings)."""
import argparse
from pathlib import Path
import colorsys
import math
from html import escape


def svg(title,body,width=1000,height=300):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}"><title>{escape(title)}</title><defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8 Z" fill="#246d70"/></marker></defs><rect width="100%" height="100%" fill="#f2f7f8"/><g font-family="Manual,DejaVu Sans,sans-serif" fill="#173342">{body}</g></svg>'''


def box(x,y,title,detail,width=170,height=100):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="12" fill="white" stroke="#246d70" stroke-width="2"/><text x="{x+width/2}" y="{y+36}" text-anchor="middle" font-size="19" font-weight="bold">{escape(title)}</text><text x="{x+width/2}" y="{y+67}" text-anchor="middle" font-size="18">{escape(detail)}</text>'


def arrow(x1,y1,x2,y2):
    return f'<path d="M{x1} {y1} L{x2} {y2}" stroke="#246d70" stroke-width="3" marker-end="url(#arrow)"/>'


def make(output):
    output.mkdir(parents=True,exist_ok=True)
    hardware=box(35,80,'Solo lamp','64 LEDs + diffuser',240)+arrow(290,115,395,115)+arrow(395,145,290,145)+box(410,80,'Phone / browser','Local Wi-Fi controls',240)+box(775,80,'Duo display','Optional status board',200)
    hardware+='<path d="M155 185 V230 H875 V185" fill="none" stroke="#246d70" stroke-width="3" marker-end="url(#arrow)"/><text x="500" y="35" text-anchor="middle" font-size="22" font-weight="bold">Local operation: no cloud account</text><text x="500" y="260" text-anchor="middle" font-size="17">Optional ESP-NOW status travels directly between the two boards</text><text x="500" y="310" text-anchor="middle" font-size="17">USB supplies power • Only the measurement board acquires experimental samples</text>'
    (output/'system-overview.svg').write_text(svg('Solo, phone dashboard and direct optional Duo status link',hardware,1000,350))
    stages=''
    for i,color in enumerate(['#ffffff','#ffdada','#ffb4b4','#ff7777','#e33737']):
        x=25+i*198;stages+=f'<rect x="{x}" y="55" width="160" height="85" rx="12" fill="{color}" stroke="#49616d"/><text x="{x+80}" y="175" text-anchor="middle" font-size="18">'+('White' if i==0 else f'Stage {i}')+'</text>'
        stages+=f'<text x="{x+80}" y="203" text-anchor="middle" font-size="15">Saturation {i/4:g}</text>'
        if i<4:stages+=arrow(x+164,95,x+193,95)
    stages+='<text x="500" y="255" text-anchor="middle" font-size="17">Qualifying windows advance • Unsuccessful windows retreat one stage</text>'
    (output/'activation-stages.svg').write_text(svg('Four logical activation stages; red is illustrative, not a measured LED output',stages))
    ring=''
    names=['red','orange','yellow','green','cyan','blue','purple','magenta'];hues=[0,28,55,120,180,240,275,315]
    for i,(name,hue) in enumerate(zip(names,hues)):
        angle=math.radians(i*45-90);x=235+145*math.cos(angle);y=235+145*math.sin(angle)
        rgb=tuple(round(c*255) for c in colorsys.hsv_to_rgb(hue/360,.8,.9));color='#%02x%02x%02x'%rgb
        ring+=f'<circle cx="{x}" cy="{y}" r="24" fill="{color}" stroke="#183540"/><text x="{x}" y="{y+45}" text-anchor="middle" font-size="16">{i} {name}</text>'
    ring+='<text x="235" y="230" text-anchor="middle" font-size="22">Eight labels</text><text x="235" y="258" text-anchor="middle" font-size="15">not eight equal HSV arcs</text>'
    ring+='<text x="490" y="115" font-size="20" font-weight="bold">Rainbow decisions</text><text x="490" y="160" font-size="17">High net bits: counterclockwise</text><text x="490" y="195" font-size="17">Low net bits: clockwise</text><text x="490" y="230" font-size="17">Below threshold: hold color</text><text x="490" y="280" font-size="17">Larger deviation: white hold,</text><text x="490" y="308" font-size="17">then an independent destination</text><text x="490" y="365" font-size="15">A leap is not 45° of adjacent displacement.</text>'
    (output/'palette-wheel.svg').write_text(svg('Indexed palette and documented Rainbow transition directions',ring,900,470))
    pipeline=''
    for i,(title,detail) in enumerate([('SDK words','32 unmodified bits'),('Health + timing','keep faults explicit'),('Algorithm','sample-driven state'),('LED renderer','command, not optics'),('Host audit','hash, replay, analyze')]):
        x=20+i*198;pipeline+=box(x,90,title,detail,168)
        if i<4:pipeline+=arrow(x+172,140,x+193,140)
    pipeline+='<text x="500" y="40" text-anchor="middle" font-size="22" font-weight="bold">Raw acquisition and visible output are different layers</text><text x="500" y="245" text-anchor="middle" font-size="17">Never replace a missing word or treat a browser frame as an independent observation.</text>'
    (output/'data-pipeline.svg').write_text(svg('RNG-to-LED and independent data verification pipeline',pipeline))
    pairs=box(25,90,'Plan + apparatus','lock before outcomes',210)+arrow(245,140,285,140)+box(300,90,'Randomized pairs','control / intention',210)+arrow(520,140,560,140)+box(575,90,'Every attempt','complete, failed, absent',210)+arrow(795,140,830,140)+box(845,90,'Paired test','one primary endpoint',210)
    pairs+='<text x="540" y="40" text-anchor="middle" font-size="22" font-weight="bold">A fixed plan is more important than a striking color sequence</text><text x="540" y="245" text-anchor="middle" font-size="17">Keep raw exports, allocation, ledger, deviations and analysis versions together.</text>'
    (output/'paired-study.svg').write_text(svg('Plan, randomized pairs, complete attempt ledger and paired analysis',pairs,1080,300))
    blocks=''
    for i in range(8):
        x=40+i*110;color='#f5a3a3' if i==0 else '#d8e4e7'
        blocks+=f'<rect x="{x}" y="70" width="80" height="80" rx="8" fill="{color}" stroke="#49616d"/><text x="{x+40}" y="118" text-anchor="middle" font-size="18">{i+1}</text>'
    blocks+='<text x="80" y="190" text-anchor="middle" font-size="15">Scored</text><text x="500" y="190" text-anchor="middle" font-size="17">Remaining attempts: decorative, still recorded</text><text x="500" y="245" text-anchor="middle" font-size="17">Example block of eight attempts • A rejected first attempt is not replaced</text>'
    (output/'fixed-color-block.svg').write_text(svg('Fixed-N color uses the first attempt in each predeclared block',blocks))
    activities=box(35,80,'Individual','Observe a fixed interval',280)+box(360,80,'Two people','Choose neighboring targets',280)+box(685,80,'Group','One shared observation log',280)
    activities+='<text x="500" y="35" text-anchor="middle" font-size="22" font-weight="bold">Choose the procedure before watching the outcome</text><text x="500" y="245" text-anchor="middle" font-size="17">Agree on duration and counting • Keep misses • Separate reflection from inference</text>'
    (output/'activity-cards.svg').write_text(svg('Individual, paired and group activity planning cards',activities))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'docs/manuals/assets')
    make(parser.parse_args().output)
