"""Two men out of money: one dreams of coins on a beach, one keeps a hotel key where no boat comes.

setup(name) builds abpleite or pleite and returns pose(q), which depends on q alone. Metres, sea level at z = 0.
"""

from collections.abc import Callable, Sequence
from itertools import pairwise
from math import cos, exp, pi, radians, sin, tau
from typing import Any

import cinema_look as look
import cinema_people as people
import numpy as np
from cinema_buildings import pier
from cinema_flora import Garden
from cinema_gear import coin, room_key, suitcase
from cinema_shapes import HALF, Matrix, Vector, bpy, frame, place
from cinema_shore import (
    TROPICAL,
    Sand,
    Surf,
    footprints,
    grain,
    grid_mesh,
    open_sea,
    set_points,
    water_color,
)
from cinema_wardrobe import beard, dress, hair, shoes
from film_timing import duration

Array = np.ndarray
Pose = Callable[[float], None]
G = 9.81


def ease(a: float, b: float, q: float) -> float:
    t = min(1., max(0., (q-a)/(b-a)))
    return t*t*(3-2*t)


def pulse(a: float, b: float, c: float, d: float, q: float) -> float:
    return ease(a, b, q)*(1-ease(c, d, q))


class Shoreline:
    """A beach that falls to the sea along +Y, with its surf, its sand and a line of old footprints."""

    def __init__(self, sun: Vector, waterline: float, *, wind: float, seed: int, swell: float = .22,
                 track: Sequence[tuple[float, float]] = (), foot: float = .26, fine: float = 1.) -> None:
        """`fine` scales the rows and columns of sea and sand, which hold most of a beach's memory."""
        self.waterline = waterline
        prints = footprints(track, foot=foot, seed=seed) if track else None

        def detail(x: Array, y: Array) -> Array:
            lumps = .012*grain(x, y, 1.1, 5)+.007*grain(x, y, .30, 4)
            return lumps+prints(x, y) if prints else lumps

        self.surf = Surf(lambda x, y: -self.height(x, y), (-24, -6, 26, 34), height=swell, period=6.4, heading=-HALF-.12,
                         slope=.10, seed=seed)
        self.sea = open_sea(wind, -HALF+.35, swell=swell, swell_period=6.4, swell_heading=-HALF-.12, seed=seed, sun=sun,
                            depth=lambda x, y: -self.height(x, y), effects=[self.surf], rows=round(620*fine), columns=round(600*fine),
                            reach=2200)
        # The water around the picture lights hulls, wings and faces. Out there it is 20 m deep and dark blue, not lagoon.
        around: Any = self.sea.skirt.data
        shader = next(n for n in around.materials[0].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Base Color"].default_value = (*(float(c) for c in water_color(TROPICAL, np.array([20.]), 1)[0]), 1)
        self.sand = Sand(self.height, self.surf, detail=detail, columns=round(700*fine), rows=round(640*fine))
        # The visible sand ends at the picture's edge. The beach goes on behind the camera, or coins, eyes and bubbles
        # would mirror open sea there and faces would take its colour.
        x, y = np.meshgrid(np.linspace(-90, 90, 121), np.linspace(-110, waterline-1.5, 81))
        shown: Any = self.sand.object.data
        land = grid_mesh("Beach behind the camera", *x.shape, shown.materials[0])
        set_points(land, np.stack((x.ravel(), y.ravel(), self.height(x.ravel(), y.ravel())-.10), -1))
        land.visible_camera = False

    def height(self, x: Array, y: Array) -> Array:
        inland = self.waterline+.4*np.sin(.31*x+.8)+.012*x*x-y
        up = 1.9*np.tanh(.105*inland/1.9)
        down = -5.*(1-np.exp(-.16*np.maximum(-inland, 0)/5))
        return np.where(inland > 0, up, down)

    def at(self, x: float, y: float) -> Vector:
        return Vector((x, y, float(self.height(np.array([x]), np.array([y]))[0])))

    def pose(self, seconds: float) -> None:
        self.sand.pose(seconds)
        self.sea.pose(seconds)


def air(sky: look.Sky, haze: tuple[float, float, float], top: float, amount: float, *,
        lit: tuple[float, float, float] = (1., 1., 1.), turn: float = 0.) -> None:
    """Repaint the low sky of a panorama. `haze` is the radiance of sea air at the horizon, against 1 for a white card in
    the sun; it fades out at `top` radians and hides `amount` of the picture. `lit` multiplies cloud, which is whiter than
    blue sky, only where the camera sees it. `turn` moves the clouds round, counter-clockwise, and leaves the sun."""
    world: Any = bpy.context.scene.world
    n = look.Nodes(world.node_tree)
    picture: Any = next(node for node in n.tree.nodes if node.type == "MAPPING")
    picture.inputs["Rotation"].default_value[2] -= turn
    painted: Any = sky.background.inputs[0].links
    colour = painted[0].from_socket
    red, _, blue = n.new("ShaderNodeSeparateColor", Color=colour).outputs
    path = n.new("ShaderNodeLightPath").outputs
    seen = n.math("MAXIMUM", path["Is Camera Ray"], path["Is Transmission Ray"])
    cloud = n.math("MULTIPLY", seen, n.step(n.math("DIVIDE", red, n.math("MAXIMUM", blue, 1e-4)), .66, .86))
    height = n.split(n.new("ShaderNodeTexCoord").outputs["Generated"])[2]
    above = n.step(height, -.03, .002)
    colour = n.mix(n.math("MULTIPLY", cloud, above), colour, n.mix(1, colour, lit, "MULTIPLY"))
    fade = n.math("MULTIPLY", n.math("MULTIPLY", n.step(height, sin(top), 0), above), amount)
    n.put(sky.background.inputs[0], n.mix(fade, colour, haze))


def view(q: float, seconds: float, cam: Any, eye: Vector, target: Vector, focus: Vector, focal: float, unrest: float = .5) -> None:
    drift = look.shake(q, seconds, unrest)
    look.aim(cam, eye+drift*.5, target-drift*.5, focus=focus, focal=focal)


def pinch(who: people.Person, side: str) -> Vector:
    """Middle of the gap between thumb and forefinger. Valid after update()."""
    tips = [who.point(bone, who.tail[bone]-who.head[bone]) for bone in (f"finger1-3.{side}", f"finger2-3.{side}")]
    return (tips[0]+tips[1])/2


# The empty purse -----------------------------------------------------------------------------------

class Bubble:
    """A soap film that wobbles, drains and tears open from the top, and the drops it leaves."""

    def __init__(self, name: str, radius: float, seed: int, rings: int = 48) -> None:
        self.radius, self.seed = radius, seed
        polar = np.linspace(0, pi, rings+1)
        around = np.arange(rings*2)*pi/rings
        p, a = np.meshgrid(polar, around, indexing="ij")
        self.unit = np.stack((np.sin(p)*np.cos(a), np.sin(p)*np.sin(a), np.cos(p)), -1).reshape(-1, 3)
        n = rings*2
        faces = [(i*n+j, (i+1)*n+j, (i+1)*n+(j+1) % n, i*n+(j+1) % n) for i in range(rings) for j in range(n)]
        mesh: Any = bpy.data.meshes.new(name)
        mesh.from_pydata(self.unit.tolist(), [], faces)
        mesh.shade_smooth()
        mesh.attributes.new("torn", "FLOAT", "POINT")
        self.material, self.clock = _film(f"{name} film")
        mesh.materials.append(self.material)
        self.obj: Any = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(self.obj)

    def pose(self, seconds: float, centre: Vector, size: float, wobble: float, torn: float) -> None:
        """torn 0..1 is how far the hole has run from the crown to the foot."""
        x, y, z = self.unit.T
        w = tau*1.15*seconds+self.seed
        shape = 1+wobble*(.050*(1.5*z*z-.5)*sin(w)+.030*(x*x-y*y)*sin(1.37*w+1)+.022*x*z*sin(1.9*w+2)+.016*y*z*(5*z*z-3)*sin(2.6*w))
        points = self.unit*(self.radius*(max(size, 1e-4) if torn < 1 else 1e-4)*shape)[:, None]
        self.obj.data.vertices.foreach_set("co", points.astype(np.float32).ravel())
        edge = 1.1-2.4*torn+.10*np.sin(7*np.arctan2(y, x)+self.seed)*min(1., 9*torn)
        self.obj.data.attributes["torn"].data.foreach_set("value", np.clip((z-edge)*14+.5, 0, 1).astype(np.float32) if torn > 0 else np.zeros(len(z), np.float32))
        self.obj.data.update()
        self.obj.location = centre
        self.obj.rotation_euler = .12*sin(.9*seconds), .10*sin(.7*seconds+1), .35*seconds
        self.clock.default_value = seconds*.16+self.seed


def _shader(name: str) -> tuple[Any, look.Nodes, Any]:
    mat: Any = bpy.data.materials.new(name)
    mat.use_nodes = True
    n = look.Nodes(mat.node_tree)
    return mat, n, next(node for node in n.tree.nodes if node.type == "BSDF_PRINCIPLED")


def _film(name: str) -> tuple[Any, Any]:
    """Reflection of a water film whose thickness drains downward and swirls. Returns the noise time socket too."""
    mat, n, shader = _shader(name)
    n.tree.nodes.remove(shader)
    spot = n.new("ShaderNodeTexCoord").outputs["Object"]
    swirl: Any = n.tree.nodes.new("ShaderNodeTexNoise")
    swirl.noise_dimensions = "4D"
    n.put(swirl.inputs["Vector"], n.vector("MULTIPLY", spot, (2.2, 2.2, 5.5)))
    for key, value in (("Scale", 1.6), ("Detail", 5.), ("Roughness", .48), ("Distortion", 1.4)):
        swirl.inputs[key].default_value = value
    height = n.split(n.vector("NORMALIZE", spot))[2]
    thick = n.math("SUBTRACT", 390, n.math("MULTIPLY", height, 230))
    thick = n.math("ADD", thick, n.math("MULTIPLY", n.math("SUBTRACT", swirl.outputs[0], .5), 760))
    geometry = n.new("ShaderNodeNewGeometry")
    facing = n.math("ABSOLUTE", n.vector("DOT_PRODUCT", geometry.outputs["Incoming"], geometry.outputs["Normal"]))
    inner = n.math("SQRT", n.math("SUBTRACT", 1, n.math("DIVIDE", n.math("SUBTRACT", 1, n.math("MULTIPLY", facing, facing)), 1.33**2)))
    graze = n.math("POWER", n.math("SUBTRACT", 1, facing), 4)
    # Two faces of the film interfere: 4 R sin^2, with R from Schlick. The gain makes the bubble read in a small picture.
    base = n.math("ADD", .062, n.math("MULTIPLY", graze, .50))
    bands = []
    for wave in (630, 532, 455):
        phase = n.math("MULTIPLY", n.math("MULTIPLY", thick, inner), tau*1.33/wave)
        wave_ = n.math("SINE", phase)
        bands.append(n.math("MULTIPLY", n.math("MULTIPLY", base, 4), n.math("ADD", .10, n.math("MULTIPLY", n.math("MULTIPLY", wave_, wave_), .9))))
    shine = n.join(*(n.math("MINIMUM", band, .92) for band in bands))
    glossy = n.new("ShaderNodeBsdfGlossy", Color=shine, Roughness=.012).outputs[0]
    through = n.new("ShaderNodeBsdfTransparent", Color=n.vector("SUBTRACT", (1, 1, 1), n.scaled(shine, .75))).outputs[0]
    both = n.new("ShaderNodeAddShader")
    n.put(both.inputs[0], glossy)
    n.put(both.inputs[1], through)
    torn: Any = n.tree.nodes.new("ShaderNodeAttribute")
    torn.attribute_name = "torn"
    gone = n.tree.nodes.new("ShaderNodeMixShader")
    light = n.new("ShaderNodeLightPath").outputs["Is Shadow Ray"]
    n.put(gone.inputs[0], n.math("MAXIMUM", torn.outputs["Fac"], n.math("MULTIPLY", light, .82)))
    n.put(gone.inputs[1], both.outputs[0])
    n.put(gone.inputs[2], n.new("ShaderNodeBsdfTransparent").outputs[0])
    out = next(node for node in n.tree.nodes if node.type == "OUTPUT_MATERIAL")
    n.put(out.inputs["Surface"], gone.outputs[0])
    return mat, swirl.inputs["W"]


class Drops:
    """Beads flung from a bursting ball, on exact paths with air drag."""

    BEAD = np.array(((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)), float)
    FACES = ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5))

    def __init__(self, name: str, count: int, size: tuple[float, float], mat: Any, seed: int) -> None:
        rng = np.random.default_rng(seed)
        z = rng.uniform(-1, 1, count)
        a = rng.uniform(0, tau, count)
        r = np.sqrt(1-z*z)
        self.unit = np.stack((r*np.cos(a), r*np.sin(a), z), -1)
        self.size = size[0]+(size[1]-size[0])*rng.random(count)**3
        self.speed = rng.uniform(.25, 1., count)
        self.stray = rng.normal(0, .35, (count, 3))
        self.life = rng.uniform(.35, 1., count)
        mesh: Any = bpy.data.meshes.new(name)
        faces = (np.arange(count)[:, None, None]*6+np.array(self.FACES)[None]).reshape(-1, 3)
        mesh.from_pydata(np.zeros((count*6, 3)).tolist(), [], faces.tolist())
        mesh.shade_smooth()
        mesh.materials.append(mat)
        self.obj: Any = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(self.obj)

    def pose(self, age: float, centre: Vector, radius: float, *, push: float, delay: float = 0., life: float = 1.1) -> None:
        """The film lets go from the crown down, so lower drops start later by up to `delay`."""
        born = age-delay*(1-self.unit[:, 2])/2
        t = np.maximum(born, 0)
        drag = np.clip(.010/self.size, 1.5, 9.)[:, None]
        fall = np.array((.25, 0, -G))/drag
        speed = (self.unit+self.stray)*(push*self.speed)[:, None]
        path = np.array(centre)+self.unit*radius+(speed-fall)*(1-np.exp(-drag*t[:, None]))/drag+fall*t[:, None]
        alive = (born > 0)*np.clip(3*(1-t/(life*self.life)), 0, 1)
        points = path[:, None]+self.BEAD[None]*(self.size*alive)[:, None, None]
        self.obj.data.vertices.foreach_set("co", points.astype(np.float32).ravel())
        self.obj.data.update()


def _linings(who: people.Person, shorts: Any, white: Any) -> None:
    """Both trouser pockets pulled inside out: limp cotton bags that ride on the thighs."""
    points = np.array([v.co for v in shorts.data.vertices])
    # The openings are slanted front pockets, this far round from the middle of the belly.
    level, deep, turn = who.hip.z-.015, .20, radians(31)
    ring = points[np.abs(points[:, 2]-level) < .02]
    for side, sign in (("L", 1), ("R", -1)):
        way = np.array((sign*sin(turn), -cos(turn)))
        best = ring[np.argmax(ring[:, :2] @ way)]
        across, down = 11, 23
        # The legs of the shorts flare below the hip, and the bag lies on the cloth all the way down.
        near = points[np.abs(points[:, :2] @ np.array((way[1], -way[0]))-best[:2] @ np.array((way[1], -way[0]))) < .05]
        reach = [max((near[np.abs(near[:, 2]-level+deep*j/(down-1)) < .015][:, :2] @ way).max(initial=0.)-best[:2] @ way, 0.) for j in range(down)]
        reach = np.maximum.accumulate(reach)
        rows = []
        for face in (1, -1):
            for j in range(down):
                v = j/(down-1)
                for i in range(across):
                    u = i/(across-1)*2-1
                    wide = .034+.020*sin(pi*min(1., v*.85+.12))
                    puff = .012*face*(1-u*u)**.5*sin(pi*min(1., v*.92+.06))
                    fold = .004*sin(9*u+5*v+sign)+.003*sin(17*u-9*v)
                    corner = .010*abs(u)**3*v
                    rows.append((u*wide, -.006-.014*sin(pi*v*.55)-reach[j]+puff+fold*v, -deep*v+corner))
        local = Matrix.Translation(Vector((*best[:2], level))+Vector((way[0], way[1], 0))*.002) @ Matrix.Rotation(sign*turn, 4, "Z") @ Matrix.Rotation(sign*.12, 4, "Y")
        verts = [local @ Vector(p) for p in rows]
        half = across*down
        faces = []
        for j in range(down-1):
            for i in range(across-1):
                k = j*across+i
                faces += [(k, k+across, k+across+1, k+1), (half+k, half+k+1, half+k+across+1, half+k+across)]
        rim = [j*across for j in range(down)]+[(down-1)*across+i for i in range(1, across)]+[j*across+across-1 for j in range(down-2, -1, -1)]
        faces += [(a, b, half+b, half+a) for a, b in pairwise(rim)]
        mesh: Any = bpy.data.meshes.new(f"Pocket lining {side}")
        mesh.from_pydata([v[:] for v in verts], [], faces)
        mesh.shade_smooth()
        mesh.materials.append(white)
        obj: Any = bpy.data.objects.new(mesh.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        smooth = obj.modifiers.new("Smooth", "SUBSURF")
        smooth.render_levels, smooth.use_limit_surface = 1, False
        bone = f"upperleg01.{side}"

        def follow(obj: Any = obj, bone: str = bone) -> None:
            obj.matrix_world = who.matrix(bone)

        who.hooks.append(follow)


def abpleite() -> Pose:
    """A penniless holidaymaker pats two empty pockets, dreams of gold, and the dream bursts."""
    seconds = duration("abpleite")
    sky = look.sky("trade", azimuth=radians(228))
    # This side of the panorama has white clouds on blue. Its lowest degrees are a grey bank all the way round.
    air(sky, (.50, .64, .86), radians(9), .8, lit=(1.4, 1.4, 1.33), turn=radians(142))
    cam: Any = look.camera(40, 4.)
    shore = Shoreline(sky.sun, 5.2, wind=5., seed=4, track=[(4.6, -.9), (2.6, -.55), (1.2, -.2), (.35, 0)], foot=.27)
    spot = shore.at(0, 0)-Vector((0, 0, .008))
    garden = Garden(seed=9, wind=4.5, heading=radians(200))
    garden.ground_at = shore.height
    garden.palm(shore.at(2.35, 2.1), 8.2, lean=1.3, turn=radians(35))
    garden.palm(shore.at(3.75, 3.0), 9.6, lean=1.1, turn=radians(20))
    # Behind the camera: its fronds throw their shade across the sand in front of him.
    garden.palm(shore.at(-7.5, -9.9), 8.4, lean=.4, turn=radians(60))
    for x, y, size, turn in ((-3.15, 5.9, 1.35, .4), (-2.35, 6.5, .75, 2.1), (-3.9, 7.2, 1.7, 3.3)):
        garden.rock("crag", shore.at(x, y), size, turn=turn, sink=.30, value=.42)
    garden.scatter("tuft", garden.spread((3.3, 2.2), (3.2, 2.6), 46, patchy=.6), size=(.5, 1.1))
    garden.island((330, 1150, 0), radius=190, peak=52, seed=2, veil=8000)
    garden.island((-560, 2100, 0), radius=290, peak=78, seed=5, veil=8000)
    garden.litter((.6, .4), (9, 6), leaves=.5, shells=.7, stones=.8, clear=[(0, 0, .5)])

    man = people.person("dario", eyes="brown", brow="bushy", pupil=.0014)
    clothes = dress(man, ["camp", "shorts"], colours={"camp": "#785441", "shorts": "#262f40"}, patterns={"camp": "check"}, tuck=True)
    hair(man, "messy", "salt", strands=.75)
    beard(man, "stubble", "salt")
    _linings(man, clothes["shorts"].obj, look.surface("linen", tint=(.70, .67, .60), keep=.1, mapping="object", sheer=.25))

    # The dream: three coins in a film, and the beads that lead to it.
    big = Bubble("Dream", .41, 3)
    trail = [Bubble(f"Bead {k}", r, 11+k, 20) for k, r in enumerate((.026, .040, .062))]
    purse = [place(coin(d), (0, 0, 0)) for d in (.34, .21, .19)]
    water, _, wet = _shader("Bubble drops")
    for key, value in (("Base Color", (.86, .92, .95, 1)), ("Roughness", .04), ("Transmission Weight", .6), ("IOR", 1.333)):
        wet.inputs[key].default_value = value
    drops = Drops("Bubble drops", 1500, (.0010, .0055), water, 6)
    dust = Drops("Gold drops", 700, (.0010, .0048), purse[0].instance_collection.objects[0].data.materials[0], 7)

    neck = spot+Vector((0, 0, man.head["head"].z))
    crown = spot+Vector((0, -.02, man.height))
    pop = .9235

    def bubble_at(now: float) -> Vector:
        return spot+Vector((-.86+.030*sin(1.1*now), .06+.02*sin(.8*now+1), 2.42+.028*sin(1.45*now+.6)))

    def act(q: float) -> None:
        now = q*seconds
        scratch = pulse(.035, .13, .235, .33, q)
        pat = pulse(.255, .33, .40, .50, q)
        down = pulse(.16, .27, .43, .53, q)
        dream = pulse(.50, .64, .925, .955, q)
        want = pulse(.70, .82, .925, .955, q)
        lost = ease(.924, .955, q)
        jolt = pulse(.922, .930, .935, .965, q)
        drift = people.sway(now, 5)
        facing, lean = .10+.05*drift[0]-.10*dream, .35*drift[1]+.25*scratch
        man.reset()
        man.stand(spot, heading=facing, width=.21, shift=lean, soft=.010+.012*lost)
        man.spine(bend=.07+.10*down-.09*dream+.12*lost+.01*drift[2], twist=.05*drift[0]-.05*dream, side=.03*scratch)
        rub = sin(tau*2.7*now)*pulse(.11, .14, .215, .25, q)
        # The hand comes and goes past the front of the shoulder. Straight from hanging to the crown it could turn over either way.
        man.arm("R", spot+Vector((-.34, -.40, 1.42)), palm=(.8, .3, -.5), fingers=(.5, -.8, .3), elbow=spot+Vector((-.52, -.05, 1.05)),
                blend=pulse(.035, .10, .265, .33, q))
        # Fingertips on the crown, elbow high and out.
        man.arm("R", crown+Vector((-.105-.012*rub, .035+.030*rub, .055)), palm=(.35, -.15, -.9), fingers=(.92, .22, -.35),
                elbow=spot+Vector((-.75, .05, 1.62)), blend=pulse(.06, .13, .235, .30, q))
        man.hand("R", "claw", .55*scratch)
        # The palms rest on the limp linings, .21 m of stance and the body's turn carried along, and tap off and on.
        # They come and go in an arc clear of the linings' edges.
        tap = .012*(1-cos(tau*1.9*now))*pulse(.30, .33, .40, .43, q)
        turn = Matrix.Rotation(facing, 3, "Z")
        for side, sign in (("L", 1), ("R", -1)):
            out = Vector((sign*.60, -.78, .20))
            hip = spot+turn @ (Vector((sign*.155+lean*.21*.33, -.180, .925))+out*(.038+tap+.28*(1-pat)))
            man.arm(side, hip, palm=turn @ -out, fingers=turn @ Vector((sign*.10, -.18, -1)), elbow=spot+Vector((sign*.62, .30, 1.10)), blend=pat)
            man.hand(side, "flat", .5*pat)
            lift = Vector((sign*(.34+.02*drift[2]), -.36, 1.12+.03*sin(tau*.42*now+sign)))
            man.arm(side, spot+lift+Vector((0, 0, .10*ease(.8, .9, q))), palm=(-sign*.15, -.25, 1), fingers=(sign*.45, -.85, .28),
                    elbow=spot+Vector((sign*.55, .10, .85)), blend=want)
            man.hand(side, "open", .55*want)
        man.shrug(.35*want+.12*scratch-.30*lost)

        view_at = Vector(cam.location)
        shirt = spot+Vector((.05, -.55, .75))
        bubble = bubble_at(now)
        gaze = view_at.lerp(spot+Vector((-1.6, 4, 1.45)), .5*(1-ease(.02, .06, q))+.5*pulse(.06, .1, .15, .2, q))
        gaze = gaze.lerp(shirt, down).lerp(bubble, dream)
        man.look(gaze, head=.72)
        man.neck(side=.10*scratch-.06*dream, bend=.16*lost)
        sigh = pulse(.23, .29, .32, .38, q)
        man.face(worry=.65*scratch+.55*down+.75*lost, frown=.35*(1-dream)+.45*down*(1-dream)+.35*lost, brow_up=.35*dream+.55*jolt,
                 wide=.35*dream+.8*jolt, smile=.62*pulse(.55, .70, .922, .935, q), jaw=.12*dream+.30*jolt+.08*sigh,
                 puff=.25*sigh, press=.25*pulse(.40, .44, .48, .52, q)+.35*ease(.955, .98, q),
                 blink=max(people.blinks(now, 8)*(1-dream*.6), pulse(.922, .927, .930, .942, q), .45*down*.4), squint=.18)
        man.breathe(now, .27, 1.+1.4*sigh+.8*lost)
        man.update()

    def conjure(q: float) -> None:
        now = q*seconds
        bubble = bubble_at(now)
        swell = ease(.628, .752, q)
        ring = exp(-9*max(0., q-.752)*seconds/6)
        size = swell*(1+.06*sin(tau*1.6*(now-.70*seconds))*pulse(.68, .74, .76, .86, q))
        big.pose(now, bubble, size, .55+1.1*ring*swell+.35*pulse(.895, .92, .93, .94, q), (q-pop)/.0046)
        source = neck+Vector((-.17, -.03, .19))
        for k, bead in enumerate(trail):
            born = ease(.555+.022*k, .600+.022*k, q)
            way = (.10, .36, .64)[k]
            spot_ = source.lerp(bubble+Vector((.30, 0, -.30)), way)+Vector((.012*sin(1.7*now+k), 0, .014*sin(2.1*now+2*k)+.02*k))
            bead.pose(now, spot_, born*.98, .8, (q-pop-.004-.004*(2-k))/.0030)
        shown = ease(.655, .770, q)*(q < pop+.0012)
        turn = .85*(now-9.2)
        for k, (obj, offset) in enumerate(zip(purse, ((.03, .0, -.02), (-.205, -.05, -.105), (.185, .10, .165)), strict=True)):
            wave = Vector((.010*sin(1.3*now+k), .010*sin(.9*now+2*k), .014*sin(1.6*now+1.7*k)))
            # Each coin swings about its upright axis and shows the value for most of its turn. It leans towards the camera
            # to mirror the sunlit beach there: upright it would mirror blue sky, which turns gold olive.
            swing = .62*sin(turn+1.9*k)+(.25, -.35, .3)[k]
            obj.matrix_world = (Matrix.Translation(bubble+Vector(offset)*(.55+.45*shown)+wave) @ Matrix.Rotation(swing, 4, "Z")
                                @ Matrix.Rotation(HALF+.27+.07*sin(1.1*now+k), 4, "X") @ Matrix.Rotation(.12*sin(.8*now+2*k), 4, "Z")
                                @ Matrix.Diagonal((max(shown, 1e-3),)*3).to_4x4())
        age = (q-pop)*seconds
        drops.pose(age, bubble, .41, push=2.3, delay=.055, life=.95)
        dust.pose(age-.018, bubble, .13, push=1.9, delay=.03, life=1.05)

    def pose(q: float) -> None:
        near, away = ease(.25, .47, q), ease(.515, .715, q)
        push = near*(1-away)
        # Pale sand fills the opening; sky fills the rest.
        look.grade(-.74+.42*near)
        full = Vector((.45, -7.05, 1.62))
        face = Vector((.22, -2.35, 1.60))
        wide = Vector((.30, -4.35, 1.28))
        eye = spot+full.lerp(face, push) if q < .5 else spot+wide.lerp(face, push)
        target = spot+(Vector((.10, 0, .98)).lerp(Vector((.015, 0, 1.585)), push) if q < .5 else Vector((-.36, 0, 1.93)).lerp(Vector((.015, 0, 1.585)), push))
        eye += Vector((.10*sin(tau*.05*q*seconds), 0, 0))
        view(q, seconds, cam, eye, target, neck, 40+14*push)
        cam.data.dof.aperture_fstop = 4.+4.*away
        act(q)
        conjure(q)
        garden.sway(q*seconds)
        shore.pose(q*seconds)

    return pose


# The hotel key -------------------------------------------------------------------------------------

def pleite() -> Pose:
    """The hotel is gone and so is the boat: a man in a suit looks at a key that opens nothing."""
    seconds = duration("pleite")
    # The sun stands behind the camera's left, or his face is lost against the sky.
    sky = look.sky("evening", azimuth=radians(212))
    air(sky, (.95, .62, .36), radians(12), .7, lit=(2., 1.45, 1.), turn=radians(12))
    look.grade(-.55)
    cam: Any = look.camera(48, 3.2)
    # The low sun leaves half of his face and all of it under the raised arm dark, so a warm reflector stands to the right.
    card: Any = bpy.data.lights.new("Face fill", "AREA")
    card.shape, card.size, card.energy, card.color = "DISK", 1.5, 28., (1., .84, .66)
    fill = bpy.data.objects.new("Face fill", card)
    fill.visible_camera = False
    bpy.context.scene.collection.objects.link(fill)
    shore = Shoreline(sky.sun, 3.4, wind=3.6, seed=6, swell=.14, track=[(3.4, -2.2), (2.0, -1.2), (.8, -.35), (.2, 0)], foot=.30)
    spot = shore.at(0, 0)-Vector((0, 0, .010))
    garden = Garden(seed=4, wind=3., heading=radians(160))
    garden.ground_at = shore.height
    garden.palm(shore.at(1.85, 1.9), 8.2, lean=1.3, turn=radians(20))
    garden.island((-210, 900, 0), radius=190, peak=46, seed=3, haze=(.62, .44, .36), veil=1700)
    garden.island((420, 1500, 0), radius=260, peak=70, seed=8, haze=(.62, .44, .36), veil=1700)
    garden.litter((.6, .4), (9, 6), leaves=.4, shells=.7, stones=.8, clear=[(0, 0, .5), (.62, .12, .5)])
    dock = shore.at(-2.15, 2.15)
    place(pier(11., 1.5, seed=5, below=2.6), (dock.x, dock.y, dock.z+.30), radians(38))

    man = people.person("hugo", eyes="brown", hair=(.10, .09, .08), pupil=.0018)
    dress(man, "suit", colours={"jacket": {"main": "#252e47", "second": "#252e47", "button": "#b08a45"},
                                "trousers": "#b9ab8d", "shirtfront_tie": {"main": "#e2e0d8", "second": "#8c1f1c"}})
    shoes(man, "lace", "#2a1710")
    hair(man, "side_part", "salt", strands=.75)
    case = suitcase()
    bag = shore.at(.68, .16)
    place(case, (bag.x, bag.y, bag.z-.004), -.42)
    key = place(room_key("12"), (0, 0, 0))
    chest = spot+Vector((0, 0, 1.16))
    face = spot+Vector((0, 0, man.head["head"].z+.06))
    fill.location = face+Vector((1.15, -1.9, .25))
    fill.rotation_euler = (fill.location-face).to_track_quat("Z", "Y").to_euler()

    def act(q: float) -> None:
        now = q*seconds
        lift = pulse(.105, .30, .485, .67, q)
        palm = pulse(.45, .645, .79, .95, q)
        slump = pulse(.65, .765, .90, 1.05, q)
        sigh = pulse(.835, .905, .915, .99, q)
        drift = people.sway(now, 2)
        man.reset()
        man.stand(spot, heading=.12-.10*palm+.04*drift[0], width=.20, shift=.30*drift[1]-.25*palm, soft=.006+.014*slump)
        man.spine(bend=.05+.05*lift+.13*slump+.04*sigh+.008*drift[2], twist=-.08*palm+.04*lift)
        # A shake at .275 makes the key ring against its fob.
        shake = .010*sin(tau*4.6*(now-.275*seconds))*pulse(.265, .285, .36, .42, q)
        # The fingers point down with the thumb toward the camera, so the key hangs free in front of the dark jacket.
        held = spot+Vector((-.175+shake, -.43, 1.475+.4*shake))
        man.arm("R", held, palm=(.98, .18, .05), fingers=(.16, -.34, -.92), elbow=spot+Vector((-.62, -.10, 1.16)), blend=lift)
        man.hand("R", "pinch", 1.)
        offer = spot+Vector((.47+.02*drift[2], -.27, 1.10+.06*sin(pi*palm)))
        man.arm("L", offer, palm=(-.10, -.30, 1), fingers=(.72, -.66, .16), elbow=spot+Vector((.52, .12, .80)), blend=palm)
        man.hand("L", "open", .65*palm)
        man.shrug(.55*pulse(.50, .66, .72, .80, q)-.35*slump)
        eye = Vector(cam.location)
        gone = spot+Vector((-6, 9, .4))
        ring = held+Vector((.03, -.06, -.24))
        gaze = gone.lerp(ring, ease(.10, .20, q)).lerp(eye, ease(.47, .56, q)).lerp(spot+Vector((.25, -1.6, .15)), ease(.76, .85, q))
        man.look(gaze, head=.68)
        man.neck(side=.09*palm, bend=.12*slump)
        man.face(worry=.45*lift+.70*palm+.4*slump, frown=.25+.45*palm+.2*slump, brow_up=.40*palm, press=.5*pulse(.55, .63, .72, .8, q),
                 squint=.30*lift+.08, jaw=.10*sigh, puff=.40*sigh, blink=max(people.blinks(now, 4), .9*pulse(.80, .83, .85, .88, q)))
        man.breathe(now, .27, 1+1.8*sigh)
        man.update()
        # The key hangs from the pinch and swings a little late behind the hand.
        after = (now-.300*seconds)
        lag = .30*exp(-1.6*max(0., after))*sin(11.4*after) if after > 0 else -.30*pulse(.12, .2, .24, .30, q)
        rattle = .24*sin(tau*4.6*(now-.275*seconds)+.9)*pulse(.27, .29, .36, .45, q)
        idle = .05*sin(11.4*now+1)+.16*pulse(.52, .6, .68, .74, q)*sin(11.4*now)
        key.matrix_world = Matrix.Translation(pinch(man, "R")) @ Matrix.Rotation(.08+.30*sin(2.3*now), 4, "Z") @ frame(tilt=lag+rattle, roll=idle, scale=1.25)

    def pose(q: float) -> None:
        near = ease(.035, .37, q)*(1-ease(.66, .985, q))
        eye = spot+Vector((.62, -6.1, 1.10)).lerp(Vector((.42, -3.05, 1.34)), near)
        target = spot+Vector((-.10, 0, 1.02)).lerp(Vector((.03, 0, 1.36)), near)
        view(q, seconds, cam, eye, target, face.lerp(chest, .3)+Vector((0, -.08, 0)), 48)
        act(q)
        garden.sway(q*seconds)
        shore.pose(q*seconds)

    return pose


def setup(name: str) -> Pose:
    look.lens()
    return {"abpleite": abpleite, "pleite": pleite}[name]()
