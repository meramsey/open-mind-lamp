#!/usr/bin/env python3
"""Original project home-screen artwork; deterministic PNGs, no network input."""
import argparse
import colorsys
import math
from pathlib import Path
from PIL import Image, ImageDraw


def icon(size):
    image=Image.new('RGB',(size,size),'#102332'); draw=ImageDraw.Draw(image)
    for i,hue in enumerate([0,28,55,120,180,240,275,315]):
        angle=math.radians(i*45-90); x=size*(.5+.23*math.cos(angle)); y=size*(.5+.23*math.sin(angle))
        radius=size*.055; color=tuple(round(c*255) for c in colorsys.hsv_to_rgb(hue/360,.72,.96))
        draw.ellipse((round(x-radius),round(y-radius),round(x+radius),round(y+radius)),fill=color)
    draw.ellipse((round(size*.405),round(size*.405),round(size*.595),round(size*.595)),fill='#eef6fa')
    return image


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'web')
    args=parser.parse_args(); args.output.mkdir(parents=True,exist_ok=True)
    for size in (192,512): icon(size).save(args.output/f'icon-{size}.png',compress_level=9)
