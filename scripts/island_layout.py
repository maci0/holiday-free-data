"""Create original island layouts for eventual MAP/HIS serialization."""
import json
import math
from pathlib import Path
import random

from PIL import Image


def design(path: Path, seed: int, preview: Path) -> None:
    rng = random.Random(seed)
    centers = [(rng.uniform(-.47,.47),rng.uniform(-.4,.4),
                rng.uniform(.22,.48),rng.uniform(.22,.46),rng.uniform(.9,1.28))
               for _ in range(3+seed%3)]
    size = 126
    grid = []
    for y in range(size):
        row = []
        for x in range(size):
            u,v = 2*x/(size-1)-1,2*y/(size-1)-1
            peak = sum(a*math.exp(-((u-cx)/sx)**2-((v-cy)/sy)**2) for cx,cy,sx,sy,a in centers)
            edge = .045*math.sin(20*u+8*v)+.028*math.cos(17*v-12*u)
            row.append(max(0,min(35,int(17*(peak+edge-.32)))))
        grid.append(row)
    points = [(x,y) for y,row in enumerate(grid) for x,z in enumerate(row) if z==1]
    landing = min(points,key=lambda p: (p[0]-38)**2+(p[1]-79)**2)
    path.write_text(json.dumps({
        "size": size, "landing": landing, "height": grid,
        "note": "Height zero is water. This design is a source file for eventual native serialization."
    },separators=(",",":"))+"\n")
    im = Image.new("RGB",(size,size))
    im.putdata([(43,112,128) if z==0 else (238,198,138) if z<3 else
                (51+z*3,105+z*3,79+z*2) for row in grid for z in row])
    im.resize((378,378),Image.Resampling.NEAREST).save(preview)
