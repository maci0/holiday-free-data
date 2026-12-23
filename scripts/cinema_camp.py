"""A camper reads a comic in an open tent; the camera backs away until the whole island is one camp site.

setup("abcamper") returns pose(q), which depends on q alone. Metres, sea level at z = 0, the camper's tent opens to -Y.
"""

from collections.abc import Callable
from math import cos, hypot, pi, radians, sin, tau
from typing import Any, cast

import cinema_look as look
import cinema_people as people
import numpy as np
from cinema_buildings import bench, pier
from cinema_flora import Garden, aerial_palms, surface
from cinema_gear import (
    air_bed,
    camp_kitchen,
    comic_book,
    lantern,
    rope_line,
    rucksack,
    tent,
    towel,
)
from cinema_shapes import Matrix, Vector, bpy, place, prop
from cinema_shore import TROPICAL, Sand, Surf, grain, open_sea
from cinema_wardrobe import beard, dress, hair, hat, shoes
from film_timing import duration

Array = np.ndarray
Pose = Callable[[float], None]
CENTRE, HALF_SIZE = (1., 9.), (33., 28.)
PITCH = (.5, -7.)
# Camera distances in metres at the start and the end of the pull-back.
NEAR, FAR = 5.3, 112.


def ease(a: float, b: float, q: float) -> float:
    t = min(1., max(0., (q-a)/(b-a)))
    return t*t*(3-2*t)


def pulse(a: float, b: float, c: float, d: float, q: float) -> float:
    return ease(a, b, q)*(1-ease(c, d, q))


def inland(x: Array, y: Array) -> Array:
    """Metres inside the waterline, about right near the shore."""
    u, v = (x-CENTRE[0])/HALF_SIZE[0], (y-CENTRE[1])/HALF_SIZE[1]
    a = np.arctan2(v, u)
    edge = 1+.075*np.sin(3*a+.5)+.050*np.sin(5*a-.83)+.022*np.sin(9*a+2)
    return (edge-np.hypot(u, v))*30


def height(x: Array, y: Array) -> Array:
    d = inland(x, y)
    up = 1.55*np.tanh(.10*np.maximum(d, 0)/1.55)+.10*np.sin(.23*x+1)*np.sin(.19*y)*np.clip(d/8-.6, 0, 1)
    down = -4.5*(1-np.exp(-.055*np.maximum(-d, 0)/1.2))-.035*np.maximum(-d-25, 0)
    return np.where(d > 0, up, down)


def turf(x: Array, y: Array, width: float = 1.5) -> Array:
    """0 on the beach, 1 where grass covers the sand, over a seam `width` metres wide."""
    d = inland(x, y)+1.9*grain(x, y, 5., 3)+.7*grain(x, y, 1.3, 4)
    return np.clip((d-7.6)/width, 0, 1)


def _grass_cover(garden: Garden) -> None:
    """Meadow ground that thins out over the sand."""
    ground: Any = garden.ground((74, 66), lambda x, y: height(x, y)+.012, surface("meadow"), center=CENTRE, cells=260, focus=1.)
    points = np.empty(len(ground.data.vertices)*3)
    ground.data.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3)
    ground.data.attributes.new("turf", "FLOAT", "POINT").data.foreach_set("value", turf(points[:, 0], points[:, 1]).astype(np.float32))
    ground.data.attributes.new("soil", "FLOAT", "POINT").data.foreach_set("value", turf(points[:, 0], points[:, 1], 7.).astype(np.float32))
    mat = ground.data.materials[0].copy()
    ground.data.materials[0] = mat
    n = look.Nodes(mat.node_tree)
    out: Any = next(node for node in n.tree.nodes if node.type == "OUTPUT_MATERIAL")
    own = out.inputs["Surface"].links[0].from_socket
    mask: Any = n.tree.nodes.new("ShaderNodeAttribute")
    mask.attribute_name = "turf"
    place = n.new("ShaderNodeNewGeometry").outputs["Position"]
    # Soil turns to sand over the last 6 m, or the beach would end at it like the edge of old snow. Feet wear
    # sandy spots farther in.
    fade: Any = n.tree.nodes.new("ShaderNodeAttribute")
    fade.attribute_name = "soil"
    worn = n.math("MULTIPLY", n.math("SUBTRACT", n.noise(place, .55, 5, .6), .5), 1.5)
    soil = n.math("MULTIPLY", fade.outputs["Fac"], n.math("ADD", worn, 1.))
    shader: Any = next(node for node in n.tree.nodes if node.type == "BSDF_PRINCIPLED")
    brown = shader.inputs["Base Color"].links[0].from_socket
    grit = n.mix(n.step(n.noise(place, 5.5, 5, .6), .3, .7), (.45, .37, .265), (.66, .56, .42))
    earth = n.step(soil, .2, 1.)
    n.put(shader.inputs["Base Color"], n.mix(earth, grit, brown))
    lumps = shader.inputs["Normal"].links[0].from_socket
    n.put(shader.inputs["Normal"], n.mix(n.math("ADD", n.math("MULTIPLY", earth, .8), .2), n.new("ShaderNodeNewGeometry").outputs["Normal"], lumps))
    ragged = n.math("ADD", mask.outputs["Fac"], n.math("MULTIPLY", n.math("SUBTRACT", n.noise(place, 9., 5, .7), .5), 1.1))
    blend = n.tree.nodes.new("ShaderNodeMixShader")
    n.put(blend.inputs[0], n.step(ragged, .42, .58))
    n.put(blend.inputs[1], n.new("ShaderNodeBsdfTransparent").outputs[0])
    n.put(blend.inputs[2], own)
    n.put(out.inputs["Surface"], blend.outputs[0])


def _bare(center: tuple[float, float], size: tuple[float, float], grows: Callable[[Array, Array], Array], step: float = .75) -> list[tuple[float, float, float]]:
    """Circles over the parts of a box where grass does not grow, so a patch ends in a ragged edge."""
    x, y = np.meshgrid(*(np.arange(c-d/2-.3, c+d/2+.3, step) for c, d in zip(center, size, strict=True)))
    x, y = x.ravel(), y.ravel()
    off = ~grows(x, y)
    return [(float(a), float(b), step*.74) for a, b in zip(x[off], y[off], strict=True)]


CANVAS = {
    "ridge": ((.30, .33, .13), (.36, .10, .055), (.55, .46, .28), (.07, .13, .20)),
    "canvas": ((.10, .16, .24), (.50, .42, .26), (.33, .075, .04), (.17, .22, .10)),
    "bell": ((.60, .53, .39), (.52, .40, .22), (.62, .58, .48)),
    "dome": ((.42, .10, .012), (.04, .25, .26), (.62, .38, .04), (.20, .07, .20)),
}


def _spots(rng: np.random.Generator, keep_out: list[tuple[float, float, float]]) -> list[tuple[float, float]]:
    """Camp pitches at least 5 m apart on the grass."""
    found: list[tuple[float, float]] = []
    for _ in range(4000):
        x, y = rng.uniform(-32, 34), rng.uniform(-19, 37)
        if inland(np.array([x]), np.array([y]))[0] < 10.5:
            continue
        if any(hypot(x-a, y-b) < r for a, b, r in keep_out) or any(hypot(x-a, y-b) < 5.1 for a, b in found):
            continue
        found.append((x, y))
        if len(found) == 34:
            break
    return found


def _thin(figure: bpy.types.Object, share: float) -> None:
    """Keep only this share of the triangles of a figure that stays far from the camera."""
    fewer: Any = figure.modifiers.new("Far", "DECIMATE")
    fewer.ratio = share
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    dense, name = figure.data, figure.data.name
    light = bpy.data.meshes.new_from_object(figure.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
    if len(light.polygons) < .5*share*len(dense.polygons):
        raise RuntimeError(f"{figure.name} lost its mesh: {len(light.polygons)} faces of {len(dense.polygons)}")
    figure.data = light
    figure.modifiers.remove(fewer)
    bpy.data.meshes.remove(dense)
    figure.data.name = name


def _campers(spots: list[tuple[float, float, float, float]]) -> None:
    """Still figures about the camp, by turns standing and sitting on the grass. Spots are x, y, z and heading."""
    figures = []
    rows: tuple[tuple[str, str | list[str], dict[str, Any], str, str, str], ...] = (
        ("mara", "sundress", {"dress": "#b5482f"}, "long", "chestnut", "sunhat"), ("bruno", "holiday", {"camp": "#8fa7a0", "shorts": "#6d6a52"}, "crew", "brown", ""),
        ("yuki", ["tee", "shorts"], {"tee": "#d8b45a", "shorts": "#3c4a5c"}, "tied", "black", ""), ("olga", "blouse_skirt", {"blouse": "#dcd6c6", "skirt": "#7a5a48"}, "tied", "grey", "straw"))
    for name, outfit, colours, style, tone, cover in rows:
        who = people.person(name, far=True)
        dress(who, outfit, colours=colours, cheap=True)
        hair(who, style, tone, cheap=True, strands=2.5)
        if cover:
            hat(who, cover)
        shoes(who, "lace", "#5a4030")
        for seated in (False, True):
            who.reset()
            if seated:
                who.sit((0, 0, .115), 0., floor=0., reach=.58, width=.12 if outfit in ("blouse_skirt", "sundress") else .26, slump=.34)
                for side, sign in (("L", 1), ("R", -1)):
                    who.arm(side, (sign*.15, -.44, .47), palm=(0, 0, -1), fingers=(-sign*.5, -.8, -.2), elbow=(sign*.55, -.05, .45))
            else:
                who.stand((0, 0, 0), 0., width=.22, shift=.5)
                who.arm("L", (.20, .01, 1.0*who.stature/.95), palm=(-1, -.15, -.1), fingers=(-.35, -.75, -.55), elbow=(.60, .22, 1.10))
            who.look((.4, -3, 1.3), head=.7)
            who.update()
            figures.append(people.freeze(who, f"camper {name} {'sitting' if seated else 'standing'}"))
            _thin(figures[-1], .3)
        who.remove()
    # Steps of three visit every figure before one repeats.
    order = [figures[3*k % len(figures)] for k in range(len(figures))]
    for k, (x, y, z, heading) in enumerate(spots):
        figure = order[k] if k < len(order) else bpy.data.objects.new("camper", order[k % len(order)].data)
        if k >= len(order):
            bpy.context.scene.collection.objects.link(figure)
        figure.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(heading, 4, "Z")
    for figure in order[len(spots):]:
        bpy.data.objects.remove(figure)


def abcamper() -> Pose:
    seconds = duration("abcamper")
    sky = look.sky("trade", azimuth=radians(236))
    cam: Any = look.camera(40, 4.5)
    # The whole island and its people are always loaded. These two keep a frame under 4 GB and cost a few seconds each.
    scene: Any = bpy.context.scene
    scene.render.use_persistent_data = False
    scene.cycles.debug_use_compact_bvh = True
    surf = Surf(lambda x, y: -height(x, y), (-52, -42, 54, 60), height=.16, period=5.5, heading=.7, slope=.10, cells=380, seed=3)
    sea = open_sea(4.5, .9, swell=.16, swell_period=5.5, swell_heading=.7, seed=8, water=TROPICAL, sun=sky.sun,
                   depth=lambda x, y: -height(x, y), effects=[surf], rows=500, columns=480, reach=900)
    # Under the grass the sand lies lower, but only from the middle of the seam on, and its lumps flatten before
    # the seam, or the soil would end in a step.
    def lumpy(x: Array, y: Array) -> Array:
        return (.018*grain(x, y, 1.6, 5)+.010*grain(x, y, .45, 4))*np.clip((7.2-inland(x, y))/3.5, 0, 1)

    sand = Sand(lambda x, y: height(x, y)-.14*turf(x, y)**4, surf, detail=lumpy, columns=400, rows=370)

    garden = Garden(seed=21, wind=4., heading=radians(35))
    _grass_cover(garden)

    def at(x: float, y: float, lift: float = 0.) -> tuple[float, float, float]:
        return x, y, float(height(np.array([x]), np.array([y]))[0])+.012+lift

    px, py = PITCH
    base = Vector(at(px, py))
    rng = np.random.default_rng(17)
    place(tent("ridge"), tuple(base), 0)
    bed = Vector((px, py-.55, base.z))
    place(air_bed(pillow=False), tuple(bed))
    top = base.z+.150
    comic = Vector((px+.02, py-1.40, top+.012))
    place(comic_book(), tuple(comic), pi+.06, tilt=0)
    place(rucksack(), at(px-1.25, py-1.60), .25)
    place(lantern(), at(px+1.28, py-1.75), .5)

    walkway = [(px+4.2+.9*sin(.30*y), y) for y in np.arange(-15, 36, 1.)]
    keep_out = [(px, py, 4.6), (px, py-4, 5.5), (px, py-8, 6.), *((x, y, 2.6) for x, y in walkway)]
    # The pitches right behind the first tent are set by hand for the opening frame.
    fixed = [(px-4.0, py+4.6, "canvas", 1, .35), (px+7.6, py+3.8, "bell", 0, -.4), (px+1.3, py+7.6, "dome", 0, .2), (px-7.8, py+.5, "dome", 1, .9)]
    kinds = {(kind, i): tent(kind, color, seed=i+2, near=False, laid=False) for kind, colors in CANVAS.items() for i, color in enumerate(colors)}
    near_kinds: dict[tuple[str, int], Any] = {}
    clear = [(px, py-.1, 1.45), (px, py-1.4, .55)]
    for x, y, kind, i, turn in fixed:
        near_kinds[kind, i] = tent(kind, CANVAS[kind][i], seed=i+9, laid=False)
        place(near_kinds[kind, i], at(x, y), turn)
        clear.append((x, y, 1.5 if kind != "bell" else 2.1))
        keep_out.append((x, y, 5.))
    kitchen, fire = camp_kitchen(), prop("stone_fire_pit")
    names = list(kinds)
    doors: list[tuple[float, float, float]] = []
    for k, (x, y) in enumerate(_spots(rng, keep_out)):
        if k % 9 == 4:
            place(kitchen, at(x, y), rng.uniform(0, tau))
            clear.append((x, y, .9))
            continue
        if k % 11 == 7:
            place(fire, at(x, y), rng.uniform(0, tau))
            for a in (0., 2.1, 4.2):
                place(bench(1.5), at(x+1.7*cos(a), y+1.7*sin(a)), a+pi/2)
            continue
        kind, i = names[int(rng.integers(len(names)))]
        turn = rng.uniform(0, tau)
        place(kinds[kind, i], at(x, y), turn, scale=rng.uniform(.95, 1.1))
        clear.append((x, y, 1.5 if kind != "bell" else 2.1))
        doors.append((x+2.9*sin(turn), y-2.9*cos(turn), turn+rng.uniform(-.8, .8)))

    free = [(x, y, turn) for x, y, turn in doors if inland(np.array([x]), np.array([y]))[0] > 9 and min(hypot(x-a, y-b) for a, b in walkway) > 1.4
            and min(hypot(x-a, y-b)-r for a, b, r in clear) > .5]
    _campers([(*at(x, y), turn) for x, y, turn in free[:16]])

    # Washing between two poles, a landing stage and a board walk's worth of worn sand.
    poles = [Vector(at(px-6.2, py+5.2, 1.7)), Vector(at(px-9.6, py+7.4, 1.7))]
    place(rope_line(poles, .004))
    dock = at(CENTRE[0]+HALF_SIZE[0]*.86, CENTRE[1]-HALF_SIZE[1]*.36)
    landing = pier(13., 1.8, seed=9, below=2.6)
    for part in landing.objects:
        # Only seen from the air, where a third of its triangles looks the same.
        part.modifiers.new("Far", "DECIMATE").ratio = .33
    place(landing, (dock[0], dock[1], .85), radians(-62))
    linen = towel(((.55, .10, .06), (.72, .69, .60)), seed=4)
    for x, y, turn in ((24., -8., .4), (26.5, -5.5, .9), (-17., -13.6, -.3), (6., -20.2, .1)):
        place(linen, at(x, y, .02), turn)

    def nearby(x: Array, y: Array) -> Array:
        return np.hypot(x-px, y-py+1.2)+1.1*grain(x, y, 2.2, 6) < 4.6

    def grassy(x: Array, y: Array) -> Array:
        return turf(x, y)+.25*grain(x, y, 1.1, 7) > .55

    spot, size = (px, py-1.2), (12., 12.)
    garden.meadow(spot, size, style="meadow", height=.075, density=.9, flowers=.25,
                  clear=[*clear, *_bare(spot, size, lambda x, y: nearby(x, y) & grassy(x, y), .5)])
    size = (6.2, 6.2)
    for x in range(-34, 37, 6):
        for y in range(-21, 40, 6):
            bare = _bare((x, y), size, lambda x, y: grassy(x, y) & ~nearby(x, y))
            if len(bare) < 80:
                garden.meadow((x, y), size, style="meadow", height=.085, density=.75, coarse=True, clear=[*clear, *bare])
    for x, y, tall in ((-6.6, -9.4, 7.6), (7.9, -10.6, 8.4)):
        garden.palm(at(x, y), tall, detail="near", lean=1.1, turn=1.9 if x < 0 else 1.2)
    for x, y, kind, tall in ((-12.5, 2.5, "almond", 6.2), (12.8, 9.5, "olive", 5.6), (-8., 19.5, "almond", 7.), (16.5, 22., "almond", 6.4), (3.5, 27., "olive", 6.)):
        garden.tree(at(x, y), kind, tall, detail="far")
    groves = aerial_palms(4, seed=5)
    ring = []
    for k in range(64):
        a = k*tau/64+rng.uniform(-.05, .05)
        r = rng.uniform(.68, .86)
        x, y = CENTRE[0]+HALF_SIZE[0]*r*cos(a), CENTRE[1]+HALF_SIZE[1]*r*sin(a)
        # The camera backs out over the southern shore.
        if not (abs(x-px) < 9 and y < -4) and rng.random() < .82:
            ring.append(at(x, y, -.05))
    garden.scatter(groves, np.array(ring), size=(.62, 1.), follow=0, lean=.05, flutter=.02)
    for x, y in ((-6.9, -8.4), (8.6, -9.8), (-13.2, 3.6), (13.6, 8.2), (-8.8, 18.4), (10.5, 1.5), (-19.5, 8.), (21., 12.)):
        garden.bush(at(x, y), rng.uniform(.6, .95), blooms=34)
    for k in range(13):
        a = 1.05+k*.115
        x, y = CENTRE[0]+HALF_SIZE[0]*.95*cos(a), CENTRE[1]+HALF_SIZE[1]*.97*sin(a)
        garden.rock(("boulder", "slab", "crag")[k % 3], at(x, y, -.2), rng.uniform(2.2, 5.4), sink=.22)
    garden.litter((px, py-3.4), (7, 5), leaves=.5, shells=0., stones=.3)

    # A man of about fifty: the camera comes close to his face.
    camper = people.person("pilot", detail=1, eyes="blue", brow="bushy", hair=(.10, .045, .02), pupil=.0015)
    dress(camper, "swim", colours={"swimshorts": {"main": "#c2a02f", "second": "#e8dfc4"}})
    hair(camper, "swept", "chestnut", cheap=True, strands=2.4)
    beard(camper, "beard", "chestnut", length=.012)
    passers = []
    walkers: tuple[tuple[str, list[str], dict[str, Any], str, str, float, float, int], ...] = (
        ("kenji", ["tee", "shorts"], {"tee": "#a8402f", "shorts": "#c3b48e"}, "crew", "black", 3.0, .95, 1),
        ("carmen", ["blouse", "slacks"], {"blouse": "#d9c79a", "slacks": "#5d6f58"}, "tied", "chestnut", 19., .85, -1),
        ("felix", ["camp", "shorts"], {"camp": "#6b91a8", "shorts": "#a5916a"}, "crew", "grey", 12.5, .70, 1))
    for name, outfit, colours, style, tone, start, speed, along in walkers:
        # Only the first walker passes close to the camera.
        who = people.person(name, detail=1, far=name != "kenji")
        for piece in dress(who, outfit, colours=colours, cheap=name != "kenji").values():
            for refine in (m for m in piece.obj.modifiers if m.type == "SUBSURF"):
                cast(bpy.types.SubsurfModifier, refine).render_levels = 0
        hair(who, style, tone, cheap=True, strands=2. if name == "kenji" else .9)
        shoes(who, "lace", "#6b4a2c")
        if name == "felix":
            hat(who, "straw")
        passers.append((who, start, speed, along))

    line = np.array(walkway)
    length = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))))

    def lane(side: float, direction: int) -> Callable[[float], tuple[float, float, float, float]]:
        def path(distance: float) -> tuple[float, float, float, float]:
            x, y = (float(np.interp(distance, length, line[:, k])) for k in (0, 1))
            dx, dy = (float(np.interp(distance+.2, length, line[:, k])-np.interp(distance-.2, length, line[:, k])) for k in (0, 1))
            x += side
            return *at(x, y), people.facing(dx*direction, dy*direction)
        return path

    face = Vector((px, py-1.22, base.z+.56))
    laid = Vector((px, py-.36, top-.012))

    def act(q: float) -> None:
        now = q*seconds
        greet = pulse(.070, .118, .235, .295, q)
        rest = pulse(.078, .105, .245, .300, q)
        drift = people.sway(now, 6)
        camper.reset()
        camper.lie(tuple(laid), heading=.03*drift[0], up=False, prop=True)
        beat = 4.1*now
        for side, phase in (("L", 0.), ("R", pi*.9)):
            swing = sin(beat*.55+phase)
            camper.leg(side, flex=-.10, out=.07, knee=1.62+.42*swing, ankle=-.75+.12*sin(beat*.55+phase+.8))
        for side, sign in (("L", -1), ("R", 1)):
            # Facing -Y, the camper's left is +X.
            across = -sign
            elbow = Vector((px+across*.235, py-1.02, top+.035))
            hold = comic+Vector((across*.165, .105, .030))
            lifted, bent = hold, elbow
            if side == "L":
                wave = sin(tau*2.15*(now-1.55))*pulse(.105, .125, .225, .25, q)
                lifted = hold.lerp(Vector((px+.37+.095*wave, py-1.36, top+.62-.02*abs(wave))), greet)
                bent = elbow.lerp(Vector((px+.42, py-1.06, top+.24)), greet)
                palm = Vector((-.35, .2, -.9)).lerp(Vector((-.05+.2*wave, -1, .05)), greet)
                fingers = Vector((-.25, -.9, -.1)).lerp(Vector((.10+.45*wave, -.10, 1)), greet)
                camper.hand("L", "open", .75*greet, .5)
            else:
                palm, fingers = Vector((.35, .2, -.9)), Vector((.25, -.9, -.1))
            camper.arm(side, lifted, palm=palm, fingers=fingers, elbow=bent)
        camper.spine(side=.10*greet, twist=.06*greet)
        page = comic+Vector((.06*sin(now*.9), .02+.05*sin(now*.37), 0))
        gaze = page.lerp(Vector(cam.location), rest)
        camper.look(gaze, head=.80)
        camper.neck(side=.12*greet*sin(tau*.8*now))
        chuckle = pulse(.34, .38, .42, .47, q)
        camper.face(smile=.30+.25*chuckle+.35*greet, grin=.75*greet, brow_up=.45*pulse(.08, .11, .15, .22, q), squint=.12+.2*greet,
                  blink=people.blinks(now, 3))
        camper.breathe(now, .27)
        camper.update()
        for who, start, speed, along in passers:
            who.reset()
            if along > 0:
                who.walk(start+speed*now, lane(.35, 1))
            else:
                # Walks the lane from its far end toward the camera.
                far = float(length[-1])
                who.walk(speed*now, lambda d, far=far, start=start: lane(-.45, -1)(far-start-d))
            who.look(Vector((px, py-14, 1.4)) if along < 0 else Vector((6, 40, 1.6)), head=.4)
            who.face(smile=.3, blink=people.blinks(now, start))
            who.update()

    def pose(q: float) -> None:
        travel = ease(.27, .97, q)
        distance = NEAR*(FAR/NEAR)**travel*(1-.05*ease(0, .27, q)*(1-travel))
        elevation, azimuth = .165+.50*ease(.27, .90, q), -.17+.12*travel
        # The aim moves up the island in step with the distance, so the tent slides out of centre gently.
        share = max(0., (distance-NEAR)/(FAR-NEAR))
        target = Vector((px-.12, py-1.0, base.z+.66)).lerp(Vector((CENTRE[0], CENTRE[1]-1.5, 0)), share)
        away = Vector((sin(azimuth)*cos(elevation), -cos(azimuth)*cos(elevation), sin(elevation)))
        drift = look.shake(q, seconds, .5+2*travel)
        look.aim(cam, target+away*distance+drift, target, focus=face if travel < .3 else None, focal=40-6*travel)
        cam.data.dof.aperture_fstop = 4.5+6*travel
        # The camera starts in the shade of trees and ends over bright sand.
        look.grade(.81-.96*travel)
        act(q)
        garden.sway(q*seconds)
        sea.pose(q*seconds)
        sand.pose(q*seconds)

    # The people behind the frozen campers and the parts of joined meshes hold 150 MB.
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    return pose


def setup(name: str) -> Pose:
    look.lens()
    return {"abcamper": abcamper}[name]()
