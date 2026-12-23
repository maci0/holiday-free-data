"""Direct the island arrival film and the evening departure.

The seven arrival shots share one sky, one sun and one exposure, and the aircraft cruises at one speed,
so cuts between them match. The aircraft flies along +X with the island to its left, in metres.
"""

from __future__ import annotations

from collections.abc import Callable
from math import atan2, cos, exp, pi, radians, sin, tau
from typing import Any

import bpy
import cinema_buildings as buildings
import cinema_craft as craft
import cinema_flora as flora
import cinema_people as people
import cinema_shore as shore
import cinema_wardrobe as wardrobe
import numpy as np
from cinema_clouds import Dust, again, cloud
from cinema_island import Island, distant_textures
from cinema_look import Sky, aim, camera, grade, lens, shake, sky
from cinema_orbit import lettering
from cinema_shapes import place
from cinema_shots import TAKES, count
from mathutils import Matrix, Quaternion, Vector
from wardrobe_props import hide

Pose = Callable[[float], None]
Tone = tuple[float, float, float]
SUN = radians(-38)      # azimuth of the arrival film's sun, behind the camera's right shoulder looking north
CRUISE = 55.            # m/s
LEVEL = 430.            # cruise height above the sea
HAZE = 48_000.          # visibility in metres


def ease(value: float, low: float = 0., high: float = 1.) -> float:
    t = min(1., max(0., (value - low) / (high - low)))
    return t * t * (3 - 2 * t)


def wander(t: float, seed: float, rate: float = 1.) -> float:
    """Smooth unrest between about -1 and 1 for turbulence and hands."""
    t = t * rate
    return .5 * sin(1.7 * t + seed) + .3 * sin(3.1 * t + 2.3 * seed) + .2 * sin(5.3 * t + 3.9 * seed)


def mixed(a: Matrix, b: Matrix, k: float) -> Matrix:
    turn = a.to_quaternion().slerp(b.to_quaternion(), k).to_matrix().to_4x4()
    return Matrix.Translation(a.translation.lerp(b.translation, k)) @ turn


def put(plane: craft.Monoplane, at: Vector, heading: float = 0., climb: float = 0., bank: float = 0.) -> Matrix:
    """Place the aircraft. climb raises the nose and bank lowers the right wing, in radians."""
    turn = Matrix.Rotation(heading, 4, "Z") @ Matrix.Rotation(-climb, 4, "Y") @ Matrix.Rotation(bank, 4, "X")
    where = Matrix.Translation(at) @ turn
    plane.root.matrix_basis = where
    return where


def spin(plane: craft.Monoplane, t: float, rpm: float, **controls: float) -> None:
    plane.sample(turns=rpm / 60 * t, rpm=rpm, **controls)


def hazy_horizon(day: Sky, top: float = .10, lift: Tone = (1.32, 1.42, 1.40)) -> None:
    """Fade the sky into one soft tone toward the horizon. Call it before any water or hazed material is made.

    From the air the sea ends below the level of the eye, by .6 degrees at cruise height. The panorama shows a pale stripe
    there that belongs to its own ground. The tone is the panorama's average over the lowest degrees, for each direction.
    The haze over the water copies the sky and so ends in the same tone. top is the sine of the elevation where it starts.
    lift brightens it: the average holds the shaded undersides of far clouds, and lit haze is brighter and less mauve.
    """
    tree = day.background.id_data
    picture = next(node for node in tree.nodes if node.type == "TEX_ENVIRONMENT")
    wide, high = picture.image.size
    pixels = np.empty(wide * high * 4, np.float32)
    picture.image.pixels.foreach_get(pixels)
    rows = slice(int(high * (.5 + 1.2 / 180)), int(high * (.5 + 6 / 180)))
    band = pixels.reshape(high, wide, 4)[rows, :, :3].mean(0)
    # Smooth over some 12 degrees, or clouds would leave upright streaks in the haze.
    wave = np.fft.rfftfreq(wide, 1 / wide)[:, None]
    band = np.fft.irfft(np.fft.rfft(band, axis=0) * np.exp(-.5 * (wave * radians(12))**2), wide, axis=0)
    band = band[wide // 256::wide // 128][:128] * lift
    haze = bpy.data.images.new("Horizon haze", 128, 4, float_buffer=True, is_data=True)
    haze.pixels.foreach_set(np.tile(np.concatenate((band, np.ones((128, 1))), 1), (4, 1)).astype(np.float32).ravel())
    haze.pack()
    tone = tree.nodes.new("ShaderNodeTexEnvironment")
    tone.image, tone.interpolation = haze, "Cubic"
    tree.links.new(picture.inputs["Vector"].links[0].from_socket, tone.inputs["Vector"])
    place = tree.nodes.new("ShaderNodeTexCoord")
    split = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(place.outputs["Generated"], split.inputs[0])
    share: list[Any] = []
    for low, end, first, last in ((.013, top, 1., 0.), (-.05, -.025, 0., 1.)):     # the ground still lights from below
        ramp = tree.nodes.new("ShaderNodeMapRange")
        ramp.interpolation_type = "SMOOTHERSTEP"
        for index, value in enumerate((low, end, first, last), 1):
            ramp.inputs[index].default_value = value
        tree.links.new(split.outputs["Z"], ramp.inputs[0])
        share.append(ramp.outputs[0])
    both = tree.nodes.new("ShaderNodeMath")
    both.operation = "MULTIPLY"
    for socket, value in zip(both.inputs, share):
        tree.links.new(value, socket)
    blend = tree.nodes.new("ShaderNodeMix")
    blend.data_type = "RGBA"
    before = day.background.inputs["Color"].links[0].from_socket
    for name, value in (("Factor_Float", both.outputs[0]), ("A_Color", before), ("B_Color", tone.outputs["Color"])):
        tree.links.new(value, next(socket for socket in blend.inputs if socket.identifier == name))
    tree.links.new(next(socket for socket in blend.outputs if socket.identifier == "Result_Color"), day.background.inputs["Color"])


def daylight(exposure: float = .75) -> Sky:
    """The arrival film's light, the same in all seven shots. Only the iris may differ, in stops."""
    day = sky("trade", azimuth=SUN)
    hazy_horizon(day)
    grade(exposure=exposure)
    lens()
    # Light from the haze overhead. It opens the shadows in the jungle and the cockpit and shows in no reflection.
    haze = bpy.data.lights.new("Haze", "SUN")
    haze.energy, haze.color, haze.angle = .2 * pi, (.80, .90, 1.), radians(170)
    haze.specular_factor = haze.volume_factor = 0
    lamp = bpy.data.objects.new("Haze", haze)
    bpy.context.scene.collection.objects.link(lamp)
    return day


def polarise(share: float) -> None:
    """Keep only a share of the light that every surface mirrors, as a filter on the lens does. Call it last in setup.

    Seen 20 to 35 degrees below the horizon, water and leaves mirror mostly polarised light, so .3 is a filter well turned.
    """
    for mat in bpy.data.materials:
        for node in mat.node_tree.nodes if mat.node_tree else ():
            if node.type == "BSDF_PRINCIPLED":
                for name in ("Specular IOR Level", "Coat Weight"):
                    if not node.inputs[name].is_linked:
                        node.inputs[name].default_value *= share


def cruise_sea(day: Sky) -> shore.Sea:
    """Trade-wind sea from cruise height."""
    return shore.open_sea(wind=7.5, heading=radians(152), swell=.9, sun=day.sun, visibility=HAZE, reach=1800)


# Pilot -------------------------------------------------------------------------------------------


class Aviator:
    """The pilot at the controls. ``near`` keeps the cloth detail that close shots need."""

    def __init__(self, plane: craft.Monoplane, *, near: bool = True, glasses: bool = False) -> None:
        self.plane = plane
        self.body = people.person("pilot", eyes="hazel", detail=1)
        clothes = wardrobe.dress(self.body, "aviator", cheap=not near)
        self._trim(clothes["shirtfront"].obj)
        self._sleeves(clothes["flying"])
        wardrobe.beard(self.body, "moustache", "grey")
        wardrobe.headgear(self.body, "helmet_goggles")
        wardrobe.shoes(self.body, "boots", "#3a2114")
        wardrobe.gloves(self.body)
        self.silk = wardrobe.scarf(self.body, "#1d6f70", tail=.75)
        self._collar(clothes["flying"])
        self._lighten(clothes)
        self.glasses = craft.field_glasses() if glasses else None

    def _lighten(self, clothes: dict[str, wardrobe.Garment]) -> None:
        """Drop the smoothing and thickness that the cockpit hides, to save memory on the render machines."""
        for name in ("shirtfront", "chinos"):       # only a collar and a lap show
            for modifier in [m for m in clothes[name].obj.modifiers if m.type in {"SUBSURF", "SOLIDIFY"}]:
                clothes[name].obj.modifiers.remove(modifier)
        for obj in self.body.rig.children_recursive:
            for modifier in obj.modifiers:
                if modifier.type == "SUBSURF":
                    modifier.render_levels = min(1, modifier.render_levels)

    @staticmethod
    def _trim(shirt: Any) -> None:
        """Keep the collar and the front opening. Shirt sleeves would push through the closed jacket."""
        points = np.empty(len(shirt.data.vertices) * 3, np.float32)
        shirt.data.vertices.foreach_get("co", points)
        points = points.reshape(-1, 3)
        top = points[:, 2].max()
        seen = (np.abs(points[:, 0]) < .095) & (points[:, 2] > top - .24)
        group = shirt.vertex_groups.new(name="seen")
        group.add(np.flatnonzero(seen).tolist(), 1, "REPLACE")
        mask = shirt.modifiers.new("Seen", "MASK")
        mask.vertex_group = group.name
        shirt.modifiers.move(len(shirt.modifiers) - 1, 0)

    def _sleeves(self, jacket: wardrobe.Garment) -> None:
        """Soften the baked folds on the arms. At full depth they crease to a spike at a bent elbow and bare the skin."""
        bones = self.body.rig.data.bones
        skin = np.asarray(self.body.base, float)[:13380]
        for side in "LR":
            shoulder, elbow, wrist = (np.array(bones[f"{name}.{side}"].head_local) for name in ("upperarm01", "lowerarm01", "wrist"))
            out = np.sign(wrist[0])
            depth = 1 - .6 * np.clip((jacket.rest[:, 0] * out - abs(shoulder[0])) / .06, 0, 1)
            for label, key in jacket.keys.items():
                if label.endswith(f".{side}"):
                    points = np.empty(jacket.rest.size, np.float32)
                    key.data.foreach_get("co", points)
                    fold = points.reshape(-1, 3) - jacket.rest
                    key.data.foreach_set("co", (jacket.rest + fold * depth[:, None]).astype(np.float32).ravel())
            # The kit leaves forearm skin for sleeves that slide up. These stay at the gloves.
            fore = wrist - elbow
            arm = (skin[:, 0] * out > abs(shoulder[0]) + .06) & ((skin - elbow) @ fore / float(fore @ fore) < .84)
            hide(self.body, np.flatnonzero(arm))

    def _collar(self, jacket: wardrobe.Garment) -> None:
        """Part the fleece collar from the scarf, so that the pleats of the silk do not break through it in slivers."""
        wrap = self.silk.wrap.data
        rings = np.empty(len(wrap.vertices) * 3, np.float32)
        wrap.vertices.foreach_get("co", rings)
        rings = rings.reshape(23, 90, 3)        # rows from the lower to the upper edge
        axis = rings.mean((0, 1))[:2]
        rest = jacket.rest
        spoke = np.linalg.norm(rings[..., :2] - axis, axis=2)
        smooth = np.stack([np.convolve(np.pad(spoke[:, k], 4, "edge"), np.ones(9) / 9, "valid") for k in range(90)], 1)
        offset = rest[:, :2] - axis
        away = np.linalg.norm(offset, axis=1)
        column = np.round(np.arctan2(offset[:, 0], -offset[:, 1]) / tau * 90).astype(int) % 90
        close = np.flatnonzero((away < .16) & (rest[:, 2] > rings[..., 2].min() - .03) & (rest[:, 2] < rings[..., 2].max() + .03))
        gap = np.array([away[i] - np.interp(rest[i, 2], rings[:, column[i], 2], smooth[:, column[i]]) for i in close])
        # Fleece outside the silk or just under it moves 10 mm out, the rest 10 mm in. The pleats are 6 mm deep.
        push = .010 * np.tanh((gap + .009) / .003) * np.clip((.03 - np.abs(gap)) / .015, 0, 1)
        move = np.zeros_like(rest)
        move[close, :2] = offset[close] / away[close, None] * push[:, None]
        for key in jacket.obj.data.shape_keys.key_blocks:
            points = np.empty(rest.size, np.float32)
            key.data.foreach_get("co", points)
            key.data.foreach_set("co", (points.reshape(-1, 3) + move).astype(np.float32).ravel())

    def sit(self, t: float, *, look: tuple[float, float] = (0., 0.), raised: float = 0., wave: float = 0., hello: float = 0.,
            at: Vector | None = None, bow: float = 0., **face: float) -> None:
        """Fly the aircraft where it is now.

        look is where he turns, as bearing to the left of the nose and height, in radians. at overrides it with
        a point that ``hello`` 0..1 brings his eyes to. raised lifts the field glasses and wave the right hand.
        """
        who = self.body
        seat = shore.placed(self.plane.seat)
        # The rig faces -Y at rest, and place() takes the Euler angles of the same product.
        turn = (seat.to_3x3() @ Matrix.Rotation(pi / 2, 3, "Z") @ Matrix.Rotation(-.10, 3, "X")).to_euler("XYZ")
        ahead, left, up = (seat.to_3x3().col[k] for k in range(3))
        who.reset()
        who.place(seat.translation, heading=turn.z, lean=turn.x, roll=turn.y)
        who.spine(bend=.14 + .03 * wander(t, 1.) + bow, twist=.16 * look[0] * (1 - hello), side=.03 * wander(t, 5., .8))
        for side, sign in (("L", 1), ("R", -1)):
            who.leg(side, flex=1.62, out=.10, twist=0., knee=.62, ankle=.12)
            hold = shore.placed(self.plane.throttle if sign > 0 else self.plane.stick)
            # Before the right hand leaves the stick its elbow is drawn in and back, or it would cut the cockpit wall.
            free = ease(wave, 0, .3) if sign < 0 else 0.
            elbow = seat.translation + left * sign * (.42 - .24 * free) + up * (.16 + .26 * free) - ahead * (.10 + .22 * free)
            who.grip(side, hold.translation, hold.to_3x3().col[1], .014 if sign > 0 else .017, palm=hold.to_3x3().col[2], elbow=elbow)
        eye = seat.translation + up * .70 + ahead * .10
        away = ahead * cos(look[0]) * cos(look[1]) + left * sin(look[0]) * cos(look[1]) + up * sin(look[1])
        target = eye + away * 60
        if at is not None and hello:
            target = eye + away.lerp((at - eye).normalized(), hello).normalized() * ((at - eye).length * hello + 60 * (1 - hello))
        who.look(target, head=.72)
        blink = people.blinks(t, seed=5)
        who.face(**{"blink": blink, "squint": .30, "press": .10, **face})
        who.breathe(t)
        if wave:
            shoulder = seat.translation + up * .50 - left * .21 + ahead * .02
            swing = sin(tau * 1.55 * t) * .5
            # The hand rises behind the face, as the camera stands ahead of him, and swings along the aircraft.
            # On its way up it stays above the padded rim.
            rise = sin(pi * wave)
            wrist = shoulder - left * (.10 + .15 * wave) + ahead * (.09 * swing - .05 - .10 * rise) + up * (.44 - .14 * rise)
            facing = ((at if at is not None else target) - wrist).normalized()
            fingers = (up + ahead * .55 * swing).normalized()
            who.arm("R", wrist=wrist, palm=facing, fingers=fingers, elbow=shoulder - left * .4 - ahead * .1 + up * (.65 * rise - .3), blend=wave)
            who.hand("R", "open", wave)
        who.update()
        if self.glasses is not None:
            self._look_through(t, raised, elbow=seat.translation + left * .40 + up * .30 + ahead * .20)
        self._stream(t, ahead, left, up)

    def _stream(self, t: float, ahead: Vector, left: Vector, up: Vector) -> None:
        """Let the slipstream carry the scarf's tail over the headrest behind his neck."""
        self.silk.blow(t, wind=.92, direction=tuple(-ahead + up * .22 + left * .05))
        mesh, craft_frame = self.silk.sheet.data, shore.placed(self.plane.root)
        points = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", points)
        turn, origin = np.array(craft_frame.to_3x3()), np.array(craft_frame.translation)
        rows = ((points.reshape(-1, 3) - origin) @ turn).reshape(self.silk.along, self.silk.across, 3)
        x = rows[..., 0].mean(1)
        # The headrest starts 1.0 m behind the origin, .69 m high, and slopes down to the tail. 4 cm keep the silk's waves clear.
        need = np.where(x < -.97, np.maximum(0, .73 + .19 * (x + 1.05) - rows[..., 2].min(1)), 0)
        s = np.linspace(0, 1, self.silk.along)
        near = np.clip(1 - np.abs(s[:, None] - s) / .30, 0, 1)
        lift = (need * near * near * (3 - 2 * near)).max(1)     # rows before and after rise too, so the silk bends softly
        points = points.reshape(-1, 3) + np.repeat(lift, self.silk.across)[:, None] * np.array(up)
        mesh.vertices.foreach_set("co", points.astype(np.float32).ravel())
        mesh.update()

    def _look_through(self, t: float, raised: float, elbow: Vector) -> None:
        """Carry the field glasses from the chest to the eyes in the left hand, then solve the arm again."""
        who, glasses = self.body, self.glasses
        assert glasses is not None
        head = who.matrix("head").to_3x3()
        front, left, up = head @ Vector((0, -1, 0)), head @ Vector((1, 0, 0)), head @ Vector((0, 0, 1))
        eyes = (who.point("eye.L") + who.point("eye.R")) / 2
        seen = craft.frame(front, left, eyes + front * .038 - up * .002)
        chest = who.matrix("spine01").to_3x3()
        breast = who.point("spine01") + chest @ Vector((0, -.215, -.02))
        rest = craft.frame(chest @ Vector((0, -.35, -1)), chest @ Vector((1, 0, 0)), breast)
        lift = ease(raised)
        where = mixed(rest, seen, lift)
        where.translation += front * .09 * sin(pi * lift)
        glasses.root.matrix_basis = where
        if raised > 0:
            hold = where @ glasses.grip_l.matrix_basis
            who.grip("L", hold.translation, hold.to_3x3().col[1], glasses.radius, palm=hold.to_3x3().col[2], elbow=elbow,
                     blend=ease(raised, 0, .35))
            who.update()


# Open sea ------------------------------------------------------------------------------------------


def horizon(seconds: float) -> Pose:
    """The aircraft grows from a speck to a close pass."""
    day = daylight(exposure=.45)  # half the picture is sea that mirrors the bright sky
    sea = cruise_sea(day)
    plane = craft.monoplane()
    crew = Aviator(plane, near=False)
    cam = camera(42, 11)

    def pose(q: float) -> None:
        t = q * seconds
        eye = Vector((-50 * t, 0, LEVEL)) + shake(q, seconds, 4.)
        # They close at 105 m/s and would meet a seventh of a second after the cut.
        ahead = 15 + 105 * (seconds - t)
        side = -3.4 - .012 * ahead
        at = eye + Vector((-ahead, side, 2.6 + .018 * ahead + .5 * wander(t, 1.)))
        put(plane, at, .012 * wander(t, 4., .6), .035 + .008 * wander(t, 2.), .03 + .05 * wander(t, 3., .7))
        spin(plane, t, 1950, roll=-.08 * wander(t + .3, 3., .7), pitch=.05 * wander(t, 2.), throttle=.8)
        crew.sit(t, look=(.1 * wander(t, 6., .7), 0))
        follow = ease(ahead, 160, 20)
        look = Vector((-600, -4 - 2 * follow, -26)).lerp(at - eye + Vector((0, .6, -.5)), .30 + .58 * follow)
        aim(cam, eye, eye + look, focus=max(12., ahead), roll=.012 * wander(t, 7., .5))
        sea.pose(t)

    return pose


def approach(seconds: float) -> Pose:
    """The aircraft breaks out of a cloud with the camera flying ahead of it."""
    day = daylight(exposure=.4)  # sunlit cloud fills the picture
    sea = cruise_sea(day)
    plane = craft.monoplane()
    crew = Aviator(plane, near=False)
    wall = cloud(day.sun, (280, 250, 170), seed=5, voxel=1.2, view=(-.8, .55, -.1), thickness=.10, relief=3.6, ragged=.5, body=1.45,
                 lean=(0, -.45), patchy=.8, shaft=((4, 0, 54), 42), beam=(.70, .675, .61), sky=(.07, .115, .20), below=(.040, .074, .135))
    # Its front lies near x = -22: the camera comes out of it after .3 s and the aircraft after .6 s.
    wall.location = (-80, 14, LEVEL - 52)
    side = cloud(day.sun, (240, 200, 150), seed=11, voxel=1.7, view=(-.8, .55, 0), thickness=.09, relief=1.6, ragged=.9, lean=(-.3, .3),
                 patchy=.9, beam=(.46, .44, .39), sky=(.11, .15, .21), below=(.09, .12, .16), solid=False)
    side.location = (-260, 340, LEVEL - 90)
    again(side, (120, 520, LEVEL - 120), 1.2, veil=.05)
    again(side, (-1500, 900, LEVEL - 60), 1.8, veil=.14)
    again(wall, (-1100, -260, LEVEL - 160), 1.5, veil=.10)
    again(wall, (-2600, 300, LEVEL - 110), 2.1, veil=.22)
    cam = camera(35, 8)

    def pose(q: float) -> None:
        t = q * seconds
        drop = 7 * ease(q, .30, 1.15)
        at = Vector((-52 + CRUISE * t, 3 * sin(.6 * t), LEVEL - drop + .25 * wander(t, 5.)))
        bank = .10 * ease(q, .22, .5) - .16 * ease(q, .55, 1.) + .035 * wander(t, 6.)
        put(plane, at, .02 * sin(.6 * t), .03 - .05 * ease(q, .3, .7) + .008 * wander(t, 2.), bank)
        spin(plane, t, 2000, roll=.25 * (bank - .05), pitch=.06 * wander(t, 2.), throttle=.8)
        crew.sit(t, look=(-.35 + .5 * ease(q, .5, .8), -.05))
        eye = at + Vector((19 - 5.5 * ease(q), -13 + 5 * ease(q), 2.6 - 1.6 * ease(q))) + shake(q, seconds, 6., 2)
        aim(cam, eye, at + Vector((-.9 + .6 * q, 0, .25)), focus=at + Vector((.6, -.4, .2)), roll=-.03 + .02 * wander(t, 8., .5))
        sea.pose(t)

    return pose


def cockpit(plane: craft.Monoplane, cam: Any, t: float, base: Vector, offset: Vector, target: Vector, focal: float) -> Matrix:
    """Hold the aircraft in calm air and look at the pilot from a camera fixed to the airframe."""
    at = base + Vector((CRUISE * t, 0, .22 * wander(t, 1., .8)))
    where = put(plane, at, .010 * wander(t, 4., .5), .030 + .007 * wander(t, 2.), .045 * wander(t, 3., .6))
    spin(plane, t, 1950, roll=-.10 * wander(t + .25, 3., .6), pitch=.06 * wander(t, 2.), throttle=.78)
    # The mount shakes with the engine by a fraction of a millimetre and drifts with the air.
    hum = Vector((0, .0004 * sin(tau * 31.7 * t), .0006 * sin(tau * 27.1 * t + 1))) + shake(t, 1., .55, 3)
    eye = plane.seat.matrix_basis.translation + Vector((.10, 0, .70))
    aim(cam, where @ (eye + offset + hum), where @ (eye + target), focus=where @ (eye + Vector((.05, -.05, 0))),
        roll=.6 * where.to_euler().x, focal=focal)
    return where


def pilot(seconds: float) -> Pose:
    """Close on the pilot from ahead of his right shoulder, with the port wing and the sea behind him."""
    day = daylight()
    sea = cruise_sea(day)
    plane = craft.monoplane()
    crew = Aviator(plane)
    cam = camera(50, 2.8)

    def pose(q: float) -> None:
        t = q * seconds
        offset = Vector((1.55 - .30 * ease(q), -1.36 - .14 * ease(q), .10 + .06 * sin(pi * q)))
        cockpit(plane, cam, t, Vector((0, 0, LEVEL)), offset, Vector((-.05, .06, -.16)), 45 + 5 * ease(q))
        # A glance at the panel, a look round to starboard past the camera, then ahead with the start of a smile.
        side = .10 - .85 * (ease(q, .30, .42) - ease(q, .60, .72)) + .12 * ease(q, .74, .9)
        down = -.42 * (ease(q, .06, .13) - ease(q, .24, .31)) - .10 * (ease(q, .34, .46) - ease(q, .6, .7))
        crew.sit(t, look=(side + .03 * wander(t, 8.), down), smile=.15 + .4 * ease(q, .70, .88), brow_up=.25 * ease(q, .3, .4) * (1 - ease(q, .5, .6)))
        sea.pose(t)

    return pose


# Over the island -----------------------------------------------------------------------------------


def eyepieces(cam: Any) -> Any:
    """Dark barrels round two overlapping fields, held just in front of the lens."""
    s = craft.Shader("Eyepiece barrels")
    x, y, _ = s.xyz(s.coord())
    edge = ((abs(x) - .335) * (abs(x) - .335) + y * y).sqrt()
    dark = edge.step(.480, .575)
    clear, black = s.node("ShaderNodeBsdfTransparent"), s.node("ShaderNodeEmission")
    black.inputs["Color"].default_value = (.0035, .0030, .0028, 1)
    join = s.node("ShaderNodeMixShader")
    for value, socket in zip((dark, clear.outputs[0], black.outputs[0]), join.inputs, strict=True):
        s.plug(value, socket)
    part = craft.Part("Eyepiece barrels", cam)
    part.add(s.finish(join.outputs[0]), [(-3, -3, 0), (3, -3, 0), (3, 3, 0), (-3, 3, 0)], [[0, 1, 2, 3]])
    obj = part.finish()
    obj.visible_shadow = obj.visible_diffuse = obj.visible_glossy = False
    return obj


def lookout(seconds: float) -> Pose:
    """He lifts the field glasses, then we look through them at the island."""
    day = daylight()
    isle = Island(day, visibility=HAZE, trees=.75, grid=(520, 560))
    ashore = set(bpy.data.objects)
    plane = craft.monoplane()
    crew = Aviator(plane, glasses=True)
    distant_textures(obj for obj in bpy.data.objects if obj not in ashore)
    cam = camera(50, 2.8)
    barrels = eyepieces(cam)
    # Half way between two frames, so that no open shutter sees both sides of the cut.
    steps = count("lookout") - 1
    cut = (int(.44 * steps) + .5) / steps

    def pose(q: float) -> None:
        t = q * seconds
        if q < cut:
            barrels.hide_render = True
            barrels.location, barrels.scale = (0, 0, -.19), (1, 1, 1)
            cam.data.dof.use_dof = True
            offset = Vector((.72 - .22 * ease(q, 0, cut), -1.80 + .06 * q, .12))
            cockpit(plane, cam, t, Vector((150, -3050, LEVEL)), offset, Vector((.06, .02, -.13)), 47 + 6 * q)
            raised = ease(q, .10, .30)
            crew.sit(t, look=(.42 * ease(q, .03, .12) - .16 * ease(q, .16, .3) + .02 * wander(t, 8.), -.05), raised=raised,
                     brow_up=.4 * (ease(q, .02, .1) - ease(q, .2, .3)), smile=.25 * ease(q, .3, .44))
        else:
            p = (q - cut) / (1 - cut)
            put(plane, Vector((0, -3600, -900)))
            crew.body.reset()
            crew.body.place((0, -3600, -900))
            crew.body.update()
            crew.silk.blow(0., 0.)
            assert crew.glasses is not None
            crew.glasses.root.matrix_basis = Matrix.Translation((0, -3600, -900))
            barrels.hide_render = False
            cam.data.dof.use_dof = False
            focal = 47 + 27 * ease(p, .08, 1.)
            # Hands never hold 7 x glasses still.
            tremble = Vector((9 * wander(t, 2., 1.5) + 2.2 * wander(t, 5., 6.), 0, 6 * wander(t, 9., 1.4) + 1.8 * wander(t, 3., 6.5)))
            target = Vector((-190, 0, 110)).lerp(Vector((90, -480, 45)), ease(p, .1, .95)) + tremble
            aim(cam, (150 + CRUISE * t, -3050, LEVEL), target, focal=focal, roll=.016 * wander(t, 4., .8))
            scale = .19 * cam.data.sensor_width / focal / 2
            barrels.location, barrels.scale = (0, 0, -.19), (scale, scale, scale)
        isle.pose(t)

    return pose


def bank(seconds: float) -> Pose:
    """Low over the hotels, then a steep turn to the right across the lagoon and out to sea."""
    day = daylight()
    isle = Island(day, visibility=3 * HAZE, grid=(660, 660))  # the filter takes out most of the haze as well
    plane = craft.monoplane()
    crew = Aviator(plane, near=False)
    distant_textures()
    cam = camera(30, 11)
    polarise(.3)  # the camera looks within 30 degrees of the sun, where leaves and lagoon mirror the bright sky
    # Heading follows from the bank angle: a level turn at speed v turns at g tan(bank) / v.
    steps = 400
    time = np.linspace(-1.2, seconds + .1, steps)
    roll = np.array([.06 + .96 * ease(u, .55, 1.9) - .22 * ease(u, 3.2, 4.6) for u in time])
    speed = 52.
    heading = np.concatenate(([0], np.cumsum(-9.81 * np.tan((roll[1:] + roll[:-1]) / 2) / speed * np.diff(time))))
    heading += .20 - np.interp(0, time, heading)
    track = np.stack((np.cos(heading), np.sin(heading)), 1) * speed
    where = np.concatenate((np.zeros((1, 2)), np.cumsum((track[1:] + track[:-1]) / 2 * np.diff(time)[:, None], 0)))
    where += np.array((-215., -560.)) - np.array([np.interp(0, time, where[:, k]) for k in (0, 1)])

    def path(t: float) -> tuple[Vector, float, float]:
        x, y, h, r = (float(np.interp(t, time, v)) for v in (where[:, 0], where[:, 1], heading, roll))
        return Vector((x, y, 128 + 5 * ease(t, 1.5, seconds) + .3 * wander(t, 3.))), h, r

    def pose(q: float) -> None:
        t = q * seconds
        grade(exposure=.5 - .95 * ease(q, .25, .9))     # from dark forest to white sand and shallow water
        at, h, r = path(t)
        put(plane, at, h, .03 + .10 * ease(r, .1, 1.) + .008 * wander(t, 2.), r + .03 * wander(t, 5.))
        change = (path(t + .05)[2] - path(t - .05)[2]) / .1
        spin(plane, t, 2100, roll=min(1, .85 * change), pitch=.35 * ease(r, .1, 1.), yaw=.25 * change, throttle=.9)
        crew.sit(t, look=(-.55 * ease(q, .15, .45), -.12))
        # The camera ship flies the same turn a little late, higher and on the outside.
        behind, late, _ = path(t - .42)
        out = Vector((-sin(late), cos(late), 0))
        eye = behind - Vector((cos(late), sin(late), 0)) * 3.5 + out * (2.5 + 4.5 * q) + Vector((0, 0, 8.5 + 2. * q)) + shake(q, seconds, 8., 5)
        ahead = Vector((cos(h), sin(h), 0))
        aim(cam, eye, at + ahead * 7 + Vector((0, 0, -3.2)), focus=at, roll=-.28 * ease(r, .1, 1.), focal=30 - 2 * q)
        isle.pose(t)

    return pose


# Beach -------------------------------------------------------------------------------------------


class Strand:
    """The landing beach. The sea lies toward -Y, firm sand runs along X at y = 0 and palms start near y = 12."""

    LINE = -16.     # mean waterline

    def __init__(self, day: Sky, *, water: bool = True, surf: float = .5, reach: tuple[float, float] = (-210., 230.), seed: int = 7,
                 seen: tuple[float, float] = (-210., 230.), dry: Tone = (.38, .315, .23), wet: Tone = (.23, .185, .13)) -> None:
        """reach is the length of the wooded beach along X and seen the part where the large palms can be in the picture.

        dry and wet are the colours of the sand. By default it is darker than coral sand is, so that ripples and tracks
        still show in full sun.
        """
        self.wheels: list[tuple[float, float, float, float]] = []      # y, half width, from x, to x
        self.trail: Callable[[Any, Any], Any] | None = None
        self.reach, self.seen = reach, seen
        bpy.context.scene.cycles.debug_use_compact_bvh = True       # sea, sand and palms hold four million triangles
        bounds = (reach[0], -110., reach[1], 12.)
        self.surf = shore.Surf(self.depth, bounds, height=surf, period=6.5, heading=radians(83), cells=min(760, int(reach[1] - reach[0])), slope=.095)
        self.sea = shore.open_sea(wind=5., heading=radians(70), swell=.35, depth=self.depth, water=shore.TROPICAL, sun=day.sun,
                                  effects=[self.surf], visibility=HAZE, columns=680, rows=680) if water else None
        grain = shore.sand_material("Landing beach", dry=dry, wet=wet, visibility=HAZE)
        self.sand = shore.Sand(self.height, self.surf, sea=self.sea, detail=self.marks, columns=860, rows=300, far=460., material=grain)
        self.plants = self._plant(seed)
        self.hut = place(buildings.bungalow(seed=4, roof="thatch"), (9.5, 18.5, float(self.height(9.5, 18.5)) + .02), radians(-7))

    def height(self, x: Any, y: Any) -> Any:
        """Sand level in metres above the mean sea."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        d = y - self.LINE - 1.3 * np.sin(x * .043 + .6) - .5 * np.sin(x * .121 + 2)
        face = np.where(d < 0, .095 * d, .095 * np.minimum(d, 30))
        deep = -1.9 - 2.2 * (1 - np.exp((d + 20) * .021))
        berm = 1.48 - .30 * np.log1p(np.exp((1.48 - face) / .30))     # rounds the top of the beach face
        z = np.where(d < -20, deep, np.where(d < 0, face, berm - (1.48 - .30 * np.log1p(np.exp(1.48 / .30)))))
        dune = np.clip((y - 9) / 9, 0, 1)
        dune = dune * dune * (3 - 2 * dune)
        z = z + dune * (.75 + .35 * flora.fractal(x / 9, y / 9, 3, 4))
        dry = np.clip((d - 9) / 6, 0, 1)
        return z + dry * (.020 * flora.fractal(x / 2.4, y / 1.6, 3, 5) + .035 * np.sin(x * .19 + .4 * y))

    def depth(self, x: Any, y: Any) -> Any:
        return -self.height(x, y)

    def marks(self, x: Any, y: Any) -> Any:
        """Depth of the wheel ruts and footprints pressed into the sand."""
        z = np.zeros_like(x)
        for line, half, start, end in self.wheels:
            across = (y - line - .03 * np.sin(x * .8 + line)) / half
            along = np.clip((x - start) / .5, 0, 1) * np.clip((end - x) / .12, 0, 1)
            z = z + along * (-.030 * np.exp(-across**4) + .013 * np.exp(-((np.abs(across) - 1.45) / .40)**2))
        return z if self.trail is None else z + self.trail(x, y)

    def _plant(self, seed: int) -> flora.Garden:
        garden = flora.Garden(seed=seed, wind=4.5, heading=radians(62))
        garden.ground_at = self.height
        rng = np.random.default_rng(seed)

        def at(x: float, y: float, sink: float = .06) -> tuple[float, float, float]:
            return x, y, float(self.height(x, y)) - sink

        for x, y, tall, lean, turn in ((-13, 13.5, 8.6, 1.9, -1.9), (-9.2, 17, 10.4, 1.2, -.8), (-19.5, 14.5, 9.6, 2.4, -1.3),
                                       (17.5, 14.5, 9.2, 1.8, -1.2), (2.2, 21, 11.2, 1.1, -2.2), (-3.6, 14.2, 7.4, 1.6, -1.0),
                                       (24, 17, 10.6, 2.1, -1.9), (-27, 17.5, 10.2, 1.5, -.9), (32.5, 14.8, 8.8, 2.2, -1.5)):
            if self.seen[0] < x < self.seen[1]:
                garden.palm(at(x, y), height=tall, lean=lean, turn=turn)
        low, high = self.reach
        count = int((high - low) * .36)
        spots = np.stack((rng.uniform(low + 15, high - 15, count), 14 + 34 * rng.random(count)**1.4), 1)
        room = 36 if self.seen[0] < self.seen[1] else 0     # for the large palms, where there are any
        keep = ((np.abs(spots[:, 0] - 3) > room) | (spots[:, 1] > 27)) & ((np.abs(spots[:, 0] - 9.5) > 7) | (spots[:, 1] > 30))
        garden.palms(spots[keep], (7.5, 12.5), detail="far", variants=6)
        for x in np.arange(-62, 74, 3.1):
            x = float(x + rng.uniform(-1.2, 1.2))
            y = float(15.5 + rng.uniform(-1.2, 3.4) + 1.5 * sin(x * .13))
            if abs(x - 9.5) < 5.6 and y < 26:
                continue
            leaf = "seagrape" if rng.random() < .68 else "hibiscus"
            garden.bush(at(x, y, .1), float(rng.uniform(.8, 1.5)), leaf=leaf, flower="hibiscus" if leaf == "hibiscus" else None)
        for x in (4.4, 14.9):
            garden.bush(at(x, 15.2), .75, flower="bougainvillea" if x > 9 else "hibiscus")
        edge = np.stack((rng.uniform(-70, 80, 900), 10.5 + 6 * rng.random(900)**.8), 1)
        edge = edge[(np.abs(edge[:, 0] - 9.5) > 1.6) & (flora.fractal(edge[:, 0] * .3, edge[:, 1] * .3, 3, 2) > -.1)]
        garden.scatter("dune", edge, size=(.5, 1.1))
        garden.litter((0, 9), (60, 12), leaves=.5, shells=.4, stones=.8)
        garden.driftwood(at(-10.5, 8.9, .05), 2.6, turn=.35)
        garden.driftwood(at(21., 9.6, .03), 1.7, turn=2.5, kind="branch2")
        # Forested slopes close the view inland.
        garden.jungle((low - 130, 34), (high + 120, 34), depth=210, height=82, beach=9, palms=60, seed=3, density=.8)
        return garden

    def pose(self, t: float) -> None:
        self.plants.sway(t)
        if self.sea is not None:
            self.sea.pose(t)
        self.sand.pose(t)


def treads(path: Callable[[float], tuple[float, float, float, float]], step: float, last: float) -> Callable[[Any, Any, float], Any]:
    """Boot prints of Person.walk along a path, up to the distance walked, in metres of sand height."""
    prints = []
    for offset, sign in ((0., 1), (.5, -1)):
        for n in range(1, int(last / (2 * step)) + 2):
            planted = (n - offset) * 2 * step + .62 * step
            x, y, _, turn = path(planted)
            way = turn - pi / 2 + sign * .10      # facing() counts from -Y, where the figures look at rest
            ahead = np.array((cos(way), sin(way)))
            foot = np.array((x, y)) + np.array((-sin(way), cos(way))) * sign * .05 + ahead * .06
            prints.append(((n - offset) * 2 * step, foot, ahead))

    def height(x: Any, y: Any, walked: float) -> Any:
        z = np.zeros_like(x)
        for since, foot, ahead in prints:
            if since > walked:
                continue
            near = np.nonzero((np.abs(x - foot[0]) < .3) & (np.abs(y - foot[1]) < .3))[0]
            dx, dy = x[near] - foot[0], y[near] - foot[1]
            u, v = dx * ahead[0] + dy * ahead[1], -dx * ahead[1] + dy * ahead[0]
            # Sole and heel are separate pads, and the sand they push out stands round them as a low rim.
            sole = np.hypot((u - .045) / .105, v / .050)
            heel = np.hypot((u + .105) / .038, v / .036)
            pad = np.minimum(sole, heel)
            z[near] += -.020 * np.clip((1.12 - pad) * 5, 0, 1) + .008 * np.exp(-((pad - 1.35) / .25)**2)
        return z

    return height


def ground(plane: craft.Monoplane, strand: Strand, x: float, y: float, pitch: float, heading: float = 0., lift: float = 0.) -> Matrix:
    """Set the aircraft on its main wheels, or ``lift`` metres above them. A negative pitch raises the nose."""
    ahead = Matrix.Rotation(heading, 3, "Z") @ Vector((1, 0, 0))
    left = Matrix.Rotation(heading, 3, "Z") @ Vector((0, 1, 0))
    contact = Vector((x, y, 0)) + ahead * .74
    port, starboard = (float(strand.height(*(contact + left * side).xy)) for side in (1.3, -1.3))
    z = (port + starboard) / 2 - .022 + plane.height(pitch) + lift
    return put(plane, Vector((x, y, z)), heading, -pitch, -atan2(starboard - port, 2.6) if lift <= 0 else 0.)


def beach(seconds: float) -> Pose:
    """A landing on the sand, filmed from a boat's height at the water's edge."""
    day = daylight()
    strand = Strand(day, seen=(0., 0.))     # from the boat the shared palms look the same as the large ones
    plane = craft.monoplane()
    crew = Aviator(plane, near=False)
    cam = camera(34, 8)
    rest = plane.stance[1]
    touch = .48 * seconds

    def way(t: float) -> float:
        """Distance along the beach: 25.5 m/s in the air, braking at 3 m/s2 on the sand."""
        air, roll = min(t, touch), max(0., t - touch)
        return -57 + 25.5 * air - .5 * .5 * air * air + (25.5 - .5 * touch) * roll - .5 * 3.0 * roll * roll

    def kicked(born: Any, dice: Any) -> tuple[Any, Any]:
        """Dry sand thrown by the main tyres: a burst at the touch, another after the skip, then a thin trail."""
        x = np.array([way(float(b)) for b in born])
        side = np.where(dice[:, 0] < .5, 1.3, -1.3)
        since = born - touch
        again = np.where(since < .40, 0, .75 * np.exp(-np.clip(since - .40, 0, None) / .22))
        chance = np.where(since < 0, 0, .10 + .90 * np.exp(-since / .12) + again)
        pace = 25 - 3 * np.clip(since, 0, None)
        start = np.stack((x + .70 - .1 * dice[:, 1], side + .16 * (dice[:, 2] - .5), strand.height(x + .7, side) + .01), 1)
        start[dice[:, 3] > chance, 2] = -9
        way_out = dice[:, 4] * tau
        speed = np.stack((pace * (.10 + .34 * dice[:, 1] ** 2), .9 * np.cos(way_out) * dice[:, 5] + (dice[:, 2] - .5) * 2.4,
                          .5 + 2.9 * dice[:, 5] ** 1.5), 1)
        return start, speed

    # Clumps, because single grains would be far below a pixel from the boat. Dug-up sand is damp and darker.
    grit = shore.Spray(kicked, rate=26_000, life=.62, size=(.003, .015), wind=(.4, 1.2, 0), floor=.2, name="Thrown sand")
    dust = craft.Shader("Thrown sand grains")
    grit.object.data.materials[0] = dust.finish(dust.principled(base_color=(.36, .28, .19), roughness=.95))
    # Seconds after the touch at which a wheel leaves a puff of fine sand, a metre or two apart on the ground.
    births = [*np.arange(0, .32, .035), *np.arange(.38, .72, .04), *np.arange(.76, 1.7, .085)]
    plume = Dust(len(births))

    def smoke(t: float) -> None:
        for k, since in enumerate(births):
            age = t - touch - since
            side = -1.3 if k % 3 else 1.3       # two of three from the near wheel
            fierce = exp(-since / .13) + (.8 * exp(-(since - .38) / .16) if since >= .38 else 0) + .10
            size = .22 + (.35 + 1.05 * fierce**.5) * (1 - exp(-2.2 * max(0., age)))
            start = way(touch + since) + .55
            at = Vector((start + 2.6 * fierce * (1 - exp(-2.4 * max(0., age))), side + .5 * max(0., age), 0))
            at.z = float(strand.height(at.x, side)) + .62 * size + .45 * max(0., age)
            plume.pose(k, at, size, 11. * fierce**.5 * exp(-max(0., age) / .9) * (.22 / size)**1.3 if age > 0 else 0)

    def pose(q: float) -> None:
        t = q * seconds
        x = way(t)
        left = max(0., 1 - t / touch)
        # The flare eats the sink, then one short skip as the tyres catch.
        lift = 5.4 * left**1.7 + .07 * max(0., sin(pi * (t - touch) / .42)) * (touch < t < touch + .42)
        tail = ease(t, touch + .55, touch + 1.95)
        pitch = -.035 - .030 * ease(q, .30, .47) + .045 * ease(t, touch, touch + .3) * (1 - tail)
        pitch += (rest - pitch) * tail
        wobble = .018 * wander(t, 4., 1.6) * (1 - ease(t, touch - .2, touch + .3))
        where = ground(plane, strand, x, 0, pitch, .010 * wander(t, 1., .7), lift)
        plane.root.matrix_basis = where @ Matrix.Rotation(wobble, 4, "X")
        turns = 13.5 * t - .9 * t * t
        rpm = 60 * (13.5 - 1.8 * t)
        rolled = max(0., x - way(touch))
        plane.sample(turns=turns, rpm=rpm, roll=.5 * wander(t + .2, 4., 1.6), pitch=.25 + .55 * ease(q, .3, .7), yaw=.2 * wander(t, 7., 1.4),
                     throttle=.25 - .2 * ease(q, .3, .6), rolled=rolled)
        crew.sit(t, look=(-.12 * ease(q, .5, .8), -.10), bow=.03 * sin(9 * t) * exp(-3 * max(0., t - touch)) * (t > touch))
        first = way(touch) + .74
        strand.wheels = [(side * 1.3, .085, first, x + .74) for side in (-1, 1)] if t > touch else []
        if tail > .97:
            strand.wheels.append((0., .035, way(touch + 1.92) - 4., x - 4.))
        # The boat keeps pace for a while, then falls behind.
        path = -36 + 15.5 * t - 1.05 * t * t
        grade(exposure=.6 - .45 * ease(q, .62, .95))    # sand and surf fill the picture, the more so toward the end
        eye = Vector((path, -19.5, 2.25 + .10 * sin(1.3 * t))) + shake(q, seconds, 5., 8)
        aim(cam, eye, Vector((x + .2 - 1.2 * ease(q, .5, 1), 0, 2.4 + .62 * lift)), focus=Vector((x, -1, 2)), roll=.010 * sin(1.1 * t + 1),
            focal=33 + 5 * ease(q, .1, .7))
        strand.pose(t)
        grit.pose(t)
        smoke(t)

    return pose


def arrival_title(seconds: float) -> Pose:
    """The pilot leaves the parked aircraft and walks up the beach under the resort's sign."""
    day = daylight()
    # The sea is behind the camera, and so is the sand it wets.
    strand = Strand(day, water=False, surf=.18, seen=(-23., 21.))
    plane = craft.monoplane()
    crew = Aviator(plane)
    rest = plane.stance[1]
    spot, turn = (3.4, .4), radians(-9)
    ground(plane, strand, *spot, rest, turn)
    strand.wheels = [(side * 1.3 + .4, .085, -80., spot[0] + .74) for side in (-1, 1)] + [(.4, .035, -80., spot[0] - 4.)]
    width = 4.8
    sign = lettering(width, "shore", mount=True, clearance=.50)
    foot = Vector((-.35, -4.6, float(strand.height(-.35, -4.6))))
    sign.root.location, sign.root.rotation_euler = foot, (0, 0, radians(-4))
    cam = camera(35, 5.6)
    # From the wing root, round the wing tip side, to the camera.
    line = craft.smooth_path([(1.3, -2.1), (.35, -3.5), (-.25, -5.0), (-.6, -7.0), (-1.2, -9.4), (-1.9, -11.6)], 24)
    run = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))))

    def path(d: float) -> tuple[float, float, float, float]:
        x, y = (float(np.interp(d, run, line[:, k])) for k in (0, 1))
        dx, dy = (float(np.interp(d + .25, run, line[:, k]) - np.interp(d - .25, run, line[:, k])) for k in (0, 1))
        return x, y, float(strand.height(x, y)), people.facing(dx, dy)

    who = crew.body
    step = .70
    own = treads(path, step, float(run[-1]))
    # Two earlier walkers, one along the tide line and one up to the hut.
    old = [shore.footprints([(-16, -11.4), (-6, -10.2), (2, -10.9), (16, -9.8)], seed=3),
           shore.footprints([(-5.5, -13), (-4.2, -8), (1.6, -3.2), (7.5, 4), (9.2, 11)], seed=8)]

    def pose(q: float) -> None:
        t = q * seconds
        # The engine has been cut: the propeller runs down and rocks back off the last compression.
        gone = min(t, 2.6)
        turns = 3.1 * gone - .596 * gone * gone + .035 * sin(5 * max(0., t - 2.6)) * exp(-2.2 * max(0., t - 2.6))
        plane.sample(turns=turns, rpm=60 * max(0., 3.1 - 1.192 * t), throttle=0., pitch=-.35)
        far = .35 + 1.12 * t - .30 * max(0., t - 5.6)**2 * .5
        who.reset()
        who.walk(far, path, step=step)
        strand.trail = lambda x, y: own(x, y, far) + sum(track(x, y) for track in old)
        up = ease(q, .60, .72)
        eye = Vector((-3.1 - .55 * ease(q), -15.6 + .5 * ease(q), 0))
        eye.z = float(strand.height(eye.x, eye.y)) + 1.62 + .12 * ease(q)
        # Something 18 degrees up and always as far ahead. A fixed point would end above him and hide his face.
        here = Vector(path(far)[:3])
        spotted = here + (Vector((eye.x, eye.y, here.z)) - here).normalized() * 6 + Vector((0, 0, 3.6))
        ahead = Vector(path(far + 6)[:3]) + Vector((0, 0, 1.5))
        who.look(ahead.lerp(spotted, up), head=.75)
        who.face(blink=people.blinks(t, seed=9), squint=.35, smile=.1 + .5 * ease(q, .62, .78), brow_up=.3 * up)
        who.breathe(t)
        who.update()
        crew.silk.blow(t, wind=.28 + .08 * sin(1.1 * t), direction=(.45, .85, .05))
        # The crane settles in two seconds, so the words stand complete by then.
        settle = 1 - ease(t, 0, 2.0)
        aim(cam, eye + Vector((.5 * settle, 1.3 * settle, -.25 * settle)) + shake(q, seconds, .8, 4),
            Vector((-.35, -4.6, foot.z + 2.72 - 1.5 * settle)), focus=Vector((-.4, -5.2, 2)), focal=35)
        strand.pose(t)

    return pose


# Departure ---------------------------------------------------------------------------------------


def abende(seconds: float) -> Pose:
    """Take-off along the beach at sunset, a wave from the cockpit, and away over the sea toward the sun."""
    glow = radians(-66)
    day = sky("evening", azimuth=glow)
    hazy_horizon(day, top=.06, lift=(1., .92, .82))
    lens()
    # The palms only streak past behind the cockpit. A sun this low brings an eighth of its light to the ground, so the sand
    # has the colour of dry coral sand here, or it would look like mud.
    strand = Strand(day, reach=(-420., 250.), seed=12, seen=(0., 0.), dry=(.76, .62, .44), wet=(.40, .31, .21))
    # The sun stands over the sea, and the palms of the beach throw their shadows inland. These stand seaward, beside and
    # behind the camera, where no picture shows them, and send theirs across the sand of the first seconds.
    screen = strand.plants.palms(np.array([(-214., -15), (-222, -19), (-230, -17), (-239, -22), (-249, -27), (-205, -52), (-197, -60),
                                           (-212, -66), (-187, -57), (-226, -71)]), (7.5, 12.5), detail="far", variants=6)
    screen.visible_camera = screen.visible_glossy = screen.visible_transmission = False
    plane = craft.monoplane()
    crew = Aviator(plane)
    cam = camera(37, 5.6)
    rest = plane.stance[1]
    # Speed over the ground, then heading, climb and height as functions of time, summed once.
    time = np.linspace(0, seconds + .1, 900)
    step = time[1] - time[0]
    lift_off = 6.0

    def curve(value: Any, low: float, high: float) -> Any:
        k = np.clip((value - low) / (high - low), 0, 1)
        return k * k * (3 - 2 * k)

    speed = 34 * (1 - np.exp(-((time + 1.2) / 6.4)**1.55)) + .6
    bank = .10 * curve(time, 7.2, 8.6) * (1 - curve(time, 9, 10.4)) + .80 * curve(time, 12.0, 13.4) * (1 - curve(time, 16.4, 18.4))
    heading = np.cumsum(-9.81 * np.tan(bank) / np.maximum(speed, 20)) * step
    climb = .085 * curve(time, lift_off, lift_off + 1.6) * (1 - .55 * curve(time, 12.5, 15.5))
    up = np.cumsum(speed * np.sin(climb)) * step
    x = -250 + np.cumsum(speed * np.cos(heading) * np.cos(climb)) * step
    y = np.cumsum(speed * np.sin(heading) * np.cos(climb)) * step

    def read(row: Any, t: float) -> float:
        return float(np.interp(t, time, row))

    def pose(q: float) -> None:
        t = q * seconds
        px, py, h, tilt, rise = (read(row, t) for row in (x, y, heading, bank, up))
        nose, run = read(climb, t), read(speed, t)
        # The tail comes up with speed, and the nose is raised again to leave the sand.
        level = ease(t, 1.9, 3.6)
        pitch = rest * (1 - level) + (-.012 - .085 * ease(t, lift_off - .7, lift_off + .35)) * level
        bump = .012 * wander(t, 3., 3.2) * min(1., run / 15)
        air = ease(rise, .02, 3.)
        pitch += .3 * bump * (1 - air) + (-(nose + .055) - pitch) * air
        where = ground(plane, strand, px, py, pitch, h)
        at = where.translation
        if rise >= .02:
            # It climbs from where it stood, then follows the beach down to the sea and not to its bed.
            sand = at.z - plane.height(pitch)
            at = Vector((px, py, .3 * float(np.logaddexp(0, sand / .3)) + plane.height(pitch) + rise - .02 + .10 * wander(t, 6., .8) * air))
            put(plane, at, h, -pitch, where.to_euler().x * (1 - air) + tilt + .035 * wander(t, 2., .8) * air)
        rpm = 700 + 1450 * ease(t, .15, 1.5)
        spun = 700 * t + 1450 * (0 if t < .15 else (min(t, 1.5) - .15) * ease(t, .15, 1.5) * .5 + max(0., t - 1.5))
        change = (read(bank, t + .1) - read(bank, t - .1)) / .2
        plane.sample(turns=spun / 60, rpm=rpm, roll=min(1., max(-1., .9 * change)) + .12 * wander(t, 3., .9), yaw=.18 * wander(t, 6., 1.2),
                     pitch=-.35 * (1 - level) + .45 * ease(t, lift_off - .8, lift_off) * (1 - ease(t, lift_off + .4, lift_off + 1.6)),
                     throttle=.25 + .75 * ease(t, .1, 1.3), rolled=px + 250)
        strand.wheels = [(side * 1.3, .085, -250 + .74, min(px, 60.) + .74) for side in (-1, 1)] if rise < .02 else [
            (side * 1.3, .085, -250 + .74, read(x, lift_off) + .74) for side in (-1, 1)]

        # The camera starts ahead, lets the aircraft draw level, holds beside the cockpit, then drops behind.
        level_up, near, leave = ease(q, .02, .37), ease(q, .30, .52), ease(q, .770, 1.)
        # The iris opens for the shaded side of the cockpit and closes as the lens turns into the sun.
        grade(exposure=-.20 + .35 * near - 2.9 * ease(q, .80, 1.), kelvin=6100)
        angle = -.13 - .62 * level_up - .42 * near - 1.72 * leave
        away = 40 - 31 * level_up - 5.3 * near + 44 * leave
        lean = Matrix.Rotation(h, 3, "Z")
        target = at + lean @ Vector((-.62 * near * (1 - leave), 0, .10 + .52 * near * (1 - leave)))
        eye = target + lean @ Vector((away * cos(angle), away * sin(angle), .25 + .95 * level_up - .75 * near + 2.2 * leave))
        floor = max(.4, float(strand.height(eye.x, eye.y)) + .75)
        eye.z = max(eye.z, floor)
        eye += shake(q, seconds, 2.5 - 1.2 * near, 6)
        # Lead the aircraft toward the sun by a few degrees, never so far that it leaves the picture.
        sight = target - eye
        sunward = Vector((cos(glow), sin(glow), 0))
        turned = min(radians(5), sight.angle(sunward)) * leave
        sight.rotate(Quaternion(sight.cross(sunward), turned))
        aim(cam, eye, eye + sight, focus=target if near < .5 else at + Vector((0, 0, .6)),
            focal=37 + 9 * near - 4 * leave, roll=-.35 * tilt * (1 - leave))
        hello = ease(q, .53, .60) * (1 - ease(q, .765, .82))
        crew.sit(t, look=(.10 * ease(q, .42, .5), -.02), hello=hello, at=eye, wave=ease(q, .585, .635) * (1 - ease(q, .755, .80)),
                 smile=.2 + .7 * hello, grin=.35 * hello, bow=-.04 * ease(q, .0, .1))
        strand.pose(t)

    return pose


SCENES: dict[str, Callable[[float], Pose]] = {
    "horizon": horizon, "pilot": pilot, "approach": approach, "lookout": lookout, "bank": bank,
    "beach": beach, "arrival_title": arrival_title, "abende": abende,
}


def setup(name: str) -> Pose:
    seconds = TAKES[name][1]
    pose = SCENES[name](seconds)
    pose(0)
    return pose
