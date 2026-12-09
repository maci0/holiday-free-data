"""Paint resort signs, games, sports and terrain selection sprites."""

import math
from PIL import Image

from terrain_art import SLOPE_CORNERS
from venue_animation import Sprite

WIREFRAMES = (range(76,95), range(380,399))
RESORT_SEQUENCES = (range(504,514), range(514,524), range(524,533),
                    *(range(start,start+10) for start in range(533,663,10)))
TENNIS_SEQUENCES = (range(663,673), range(673,683))
RESORT_SIZES = ((39,21),(16,13),(23,27),(49,25),(30,21),(23,15),(28,21),
                (20,17),(58,27),(29,13),(20,11),(23,24),(15,14),(33,16),(16,21),(13,14))
BLANK_FRAMES = (522, 523)
FRAME_SIZES = {
    frame: (size[0], 0) if frame in BLANK_FRAMES else size
    for group, size in zip(RESORT_SEQUENCES,RESORT_SIZES,strict=True) for frame in group
}
FRAME_SIZES.update({frame: (62, SLOPE_CORNERS[phase][2]) for group in WIREFRAMES
                    for phase, frame in enumerate(group)})
TENNIS_SIZES = {frame: (62,32) for group in TENNIS_SEQUENCES for frame in group}


def wireframe(group: int, phase: int) -> Sprite:
    left, right, height = SLOPE_CORNERS[phase]
    sprite = Sprite(62, height)
    highlight = "#b2f1cf" if group == 0 else "#ffd29c"
    shade = "#416f68" if group == 0 else "#92653c"
    outline = ((.8,left-.5),(31,.8),(61,right-.5),(31,height-1.1),(.8,left-.5))
    sprite.line(outline, shade, 2.1)
    sprite.line(outline, highlight, 1.05)
    center = (31,(left+right)/2)
    for x,y in (outline[1], outline[3]):
        sprite.line(((x,y), center), shade, .85)
    for x,y in outline[:-1]:
        sprite.oval((x-1.,y-1.,x+1.,y+1.), highlight)
    return sprite


def hotel_lights(sprite: Sprite, group: int, phase: int) -> None:
    width,height = RESORT_SIZES[group]
    light = ("#e6b6d9","#dfecbd","#ffd191","#9ecbe5")[group if group < 3 else 3]
    dark = "#415169"
    count = 8 if group==1 else len(RESORT_SEQUENCES[group])
    for lamp in range(count):
        x = 2 + lamp*(width-4)/(count-1)
        roof_y = 2 + x*(height-6)/width
        colors = light if lamp in (phase,(phase+1)%count) else dark
        sprite.line(((x,roof_y),(x,roof_y+3)), colors, 1.0)
        if height > 18:
            sprite.oval((x-.65,roof_y+6,x+.65,roof_y+7.5), colors)


def wake(sprite: Sprite, phase: int) -> None:
    offset=phase*4.4
    sprite.polygon(((1,13),(24,3),(48,12),(25,23)), "#457f89")
    sprite.polygon(((3,13),(24,4),(46,12),(25,22)), "#73babe")
    for row in range(3):
        points = []
        for x in range(5,43):
            y = 10 + row*2 + 1.6*math.sin((x-offset)/4.5+row*.8)
            if abs(x-24) / 22 + abs(y-13) / 8 < .93:
                points.append((x,y))
        if len(points)>1:
            sprite.line(tuple(points), "#d1e3d5" if row==1 else "#9cd4c6", .8)
    x=8+3.5*phase
    sprite.oval((x-1,14,x+1,15.7), "#e9ba93")


def player(sprite: Sprite, x: float, y: float, phase: int, shirt: str) -> None:
    foot = math.sin(phase * math.tau / 10) * 1.5
    sprite.oval((x-2.8,y+3.8,x+2.8,y+5), "#63766a")
    sprite.line(((x-1,y+1),(x-1-foot,y+4)), "#566271", 1.15)
    sprite.line(((x+1,y+1),(x+1+foot,y+4)), "#566271", 1.15)
    sprite.polygon(((x-1.8,y-1.5),(x+1.5,y-1.5),(x+2,y+2),(x-2,y+2)), shirt)
    sprite.oval((x-1.25,y-4.0,x+1.1,y-1.6), "#dfb28d")


def recreation(sprite: Sprite, group: int, phase: int) -> None:
    width,height=RESORT_SIZES[group]
    t=phase/9
    if group==5:
        spotlight=3+(width-6)*t
        sprite.polygon(((spotlight,1),(spotlight-4,height-2),(spotlight+4,height-2)), "#8c6384")
        sprite.polygon(((2,height-3),(width-2,height-3),(width-5,height-1),(5,height-1)), "#ba8f76")
        player(sprite,3+(width-6)*t,height-7,phase,"#c27d9e")
    else:
        field=( "#d0ad76","#658760")[group-6]
        sprite.polygon(((1,height/2),(width/2,3),(width-1,height/2),
                        (width/2,height-1)),field)
        if group==6:
            sprite.line(((7,7),(width-6,height-6)), "#f2e4cb")
        player(sprite,4+(width-8)*t,height/2+1,phase,"#d18b75")
        x=4+(width-8)*(1-t)
        y=height/2-math.sin(t*math.pi)*(3 if group==6 else 1)
        sprite.oval((x-.8,y-.8,x+.8,y+.8), "#f4eccc")


def casino(sprite: Sprite, group: int, phase: int) -> None:
    if group==8:
        sprite.oval((1,5,57,26), "#6b5139")
        sprite.oval((2,2,56,23), "#e0bd84")
        sprite.oval((5,4,53,21), "#758c7b")
        for i in range(12):
            angle=math.tau*i/12
            x=29+19*math.cos(angle)
            y=12+7*math.sin(angle)
            sprite.oval((x-1.5,y-.8,x+1.5,y+.8), "#b56a60" if i%2 else "#344d50")
        angle=math.tau*phase/10
        x,y=29+21*math.cos(angle),12+8*math.sin(angle)
        sprite.oval((x-1.2,y-1,x+1.2,y+1), "#fbecbe")
    else:
        sprite.polygon(((1,5),(15,1),(27,5),(15,11)), "#594e64")
        for lamp in range(10):
            x=3+2.45*lamp
            y=5+abs(4.5-lamp)*.59
            sprite.oval((x-.75,y-.75,x+.75,y+.75), "#ffd896" if lamp==phase else "#8c7491")


def golf(sprite: Sprite, group: int, phase: int) -> None:
    width,height=RESORT_SIZES[group]
    t=phase/9
    tee = (2,height-3)
    cup = (width-3,5)
    if group%2:
        tee,cup=(width-3,height-3),(3,5)
    fold = -1.8 if group%3 else 2.3
    points=(tee,((tee[0]+cup[0])/2,height*.65+fold),cup)
    sprite.line(points,"#829e79",3.)
    sprite.oval((cup[0]-1.5,cup[1]-.5,cup[0]+1.5,cup[1]+1.3),"#3b6857")
    sprite.line((cup,(cup[0],1.2)),"#cbd6ac",.7)
    sprite.polygon(((cup[0],.9),(cup[0]+2.2,1.8),(cup[0],2.7)),"#c77a61")
    x=tee[0]+(cup[0]-tee[0])*t
    y=tee[1]+(cup[1]-tee[1])*t+math.sin(math.pi*t)*fold
    sprite.oval((x-.9,y-.75,x+.9,y+.75),"#f6f0d5")


def tennis(group: int, phase: int) -> Sprite:
    sprite=Sprite(62,32)
    t=phase/9
    distance=t if group==0 else 1-t
    first=(8+20*distance,23-5*distance)
    second=(53-13*distance,9+7*distance)
    player(sprite,*first,phase,"#e7b78b")
    player(sprite,*second,(phase+5)%10,"#78b2b4")
    x=first[0]+(second[0]-first[0])*t
    y=first[1]+(second[1]-first[1])*t-4*math.sin(t*math.pi)
    sprite.line(((first[0],first[1]),(first[0]+5,first[1]-3)),"#c6ae7c",.95)
    sprite.oval((x-.85,y-.7,x+.85,y+.7),"#e6ebac")
    return sprite


def resort_frame(frame: int) -> Image.Image:
    for index,group in enumerate(WIREFRAMES):
        if frame in group:
            return wireframe(index,frame-group.start).image
    for index,group in enumerate(TENNIS_SEQUENCES):
        if frame in group:
            return tennis(index,frame-group.start).image
    group=next(group for group in RESORT_SEQUENCES if frame in group)
    index=RESORT_SEQUENCES.index(group)
    phase=frame-group.start
    sprite=Sprite(*FRAME_SIZES[frame])
    if frame in BLANK_FRAMES:
        return sprite.image
    if index in (0,1,2,4):
        hotel_lights(sprite,index,phase)
    elif index==3:
        wake(sprite,phase)
    elif index<=7:
        recreation(sprite,index,phase)
    elif index<=9:
        casino(sprite,index,phase)
    else:
        golf(sprite,index,phase)
    return sprite.image
