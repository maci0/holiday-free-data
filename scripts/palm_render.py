"""Render ten coconut palm silhouettes with the resort camera and sunlight."""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import IDENTITY, ROOT, MATERIALS, Model, socket, material, render_frame, save_webp, setup, sphere

UP = Vector((0, 0, 1))
RIGHT = Vector((-1, 1, 0)).normalized()
CELL = 26


def stem(model, mat, a, b, r, s):
    axis = b - a
    placement = Matrix.Translation(a) @ axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
    model.frustum(mat, (0, 0), 0, axis.length, r, s, 16 if mat == "rib" else 28, placement)


def frond(model, rng, origin, angle, length, lift, fall, tone, detailed):
    forward = Vector((cos(angle), sin(angle), 0))
    cross = UP.cross(forward)
    sweep = rng.uniform(-.19, .19)

    def rib(t):
        return origin + length * (forward*t + UP*(lift*t - fall*t*t) + cross*sweep*t*t)

    if detailed:
        # Sweep a continuous rib along the spine, with no seams between sections.
        rings = []
        for i in range(33):
            t = i/32
            normal = (rib(t+.01) - rib(t-.01)).cross(cross).normalized()
            r = length*(.021-.019*t)
            rings.append([rib(t) + r*(cross*cos(a*pi/12) + normal*sin(a*pi/12)) for a in range(24)])
        model.loft("rib", rings)
    else:
        for i in range(18):
            stem(model, "rib", rib(i/18), rib((i+1)/18), length*(.021-.019*i/18), length*(.021-.019*(i+1)/18))
    steps = 14 if detailed else 8
    for side in (-1, 1):
        for i in range(20):
            t = .08 + i * .045 + rng.uniform(-.009, .009)
            width = length * .043 * rng.uniform(.72, 1.24)
            span = (.115 + .16*sin(pi*t)) * (1-t**3) * rng.uniform(.9, 1.08)
            offset = length * span * (side*cross + (.45+t)*forward - UP*(.33+t*.52))
            base = rib(t)
            # The outer edges curl down from the raised vein as each leaf twists.
            points = []
            faces = []
            previous = (base, base)
            for j in range(steps+1):
                u = j/steps
                mid = base + offset*u + UP*(span*length*.17*sin(pi*u))
                w = width*(.02 + .98*sin(pi*u))
                edge = (forward + UP*(u-.45)*side)*w
                points.extend((mid-edge, mid+UP*w*.58, mid+edge))
                if j and detailed:
                    # A pale midrib tapers to a fine line before the leaf tip.
                    axis = points[-2]
                    stripe = edge*.042
                    if j > 1:
                        model.solid("vein", [*previous, axis+stripe, axis-stripe], [(0,1,2,3)])
                    previous = (axis-stripe,axis+stripe)
                if j:
                    for k in (3*j-3, 3*j-2):
                        faces.append((k, k+1, k+4, k+3))
            model.solid(f"blade{min(4, tone+rng.choice((0,0,0,1)))}", points, faces, smooth=True)


def ring(model, trunk, t, r):
    # Old leaf attachments wrap the bent trunk in uneven ridges.
    def loop(offset, radius):
        row = []
        for j in range(64):
            a = tau*j/64
            u = t + offset + .003*sin(3*a+16*t) + .002*cos(7*a-54*t)
            b = r*radius*(1+.017*sin(13*a + t*8) + .011*cos(21*a+t*12))
            row.append(trunk(u) + Vector((b*cos(a),b*sin(a),0)))
        return row
    model.loft("bark", [loop(h,w) for h,w in ((0,1),(.018,.92),(.032,.91),(.044,.96))])
    model.loft("scar", [loop(h,w) for h,w in ((-.004,.94),(0,1.04),(.004,1.04),(.009,.96))])


def palm(model, rng, foot, height, lean, radius, golden, *, detailed=False):
    def trunk(t):
        return foot + height * (UP*t + RIGHT*lean*(2*t-t*t))

    for i in range(24):
        t = i/24
        r = height*(.066-.024*t+.04*(1-t)**14)
        if detailed:
            ring(model, trunk, t, r)
            continue
        stem(model, "bark", trunk(t), trunk(t+.043), r, r*.88)
        stem(model, "scar", trunk(t), trunk(t+.009), r*1.07, r)
    crown = trunk(1)
    for n in range(8):
        a = n*tau/8
        nut = crown + Vector((cos(a), sin(a), -.97-rng.random()*.7))*height*.089
        sphere(model, "coconut" if n%3 else "husk", nut, (.73,.73,.85), IDENTITY)
    for tier, (count, reach, lift, fall) in enumerate(((7,1.,.78,1.16), (7,.91,1.36,1.16), (5,.58,1.96,1.05))):
        phase = rng.random()*tau
        for i in range(count):
            frond(model, rng, crown, phase+tau*i/count, radius*reach*rng.uniform(.85,1.1),
                  lift, fall+rng.uniform(-.2,.2), tier + int(golden), detailed)
    sphere(model, "husk", foot, (2, 1.85, .52), IDENTITY)
    for i in range(23):
        a = i*tau/23
        radial = Vector((cos(a), sin(a), 0))
        half = foot + radial*1.84 + UP*rng.uniform(.62,1.28)
        spread = UP.cross(radial)*.39
        tip = foot + radial*rng.uniform(2.1,3.3) + UP*rng.uniform(.33,2.1)
        model.solid("blade"+str(1+i%3), [foot, half-spread, half+UP*.18, half+spread, tip],
                    [(0,1,2), (0,2,3), (1,4,2), (2,4,3)])
        if golden and i%3 == 0:
            if detailed:
                core = half + UP*.34
                for j in range(5):
                    turn = Matrix.Rotation(a+j*tau/5, 4, "Z")
                    sphere(model, "flower", (0,.19,.05), (.15,.24,.13), Matrix.Translation(core) @ turn)
                sphere(model, "pollen", core+UP*.15, (.105,.105,.12), IDENTITY)
            else:
                sphere(model, "flower", half+UP*.28, (.35,.35,.42), IDENTITY)


def main():
    setup()
    scene = bpy.context.scene
    assert scene and scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    cycles = getattr(scene, "cycles")
    scene.camera.data.ortho_scale = CELL * 5
    scene.camera.data.shift_y = 0
    scene.render.resolution_x, scene.render.resolution_y = 8190, 3276
    cycles.samples = 16
    cycles.max_bounces = 3
    material("bark", "#925631", grain=9, vary=.69)
    material("scar", "#cc9658", grain=7, vary=.41)
    material("rib", "#dabf45", grain=2)
    material("coconut", "#fa8722", rough=.38)
    material("flower", "#ff4528", glow=.21)
    material("pollen", "#ffce2c", glow=.34)
    material("vein", "#bada55", rough=.41)
    material("husk", "#932a14")
    for i, color in enumerate(("#094e40", "#137744", "#43a130", "#88c82e", "#cadd42")):
        material(f"blade{i}", color, grain=2, vary=.28, rough=.47, glow=.065)
        tree = MATERIALS[f"blade{i}"].node_tree
        assert tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        socket(shader.inputs, "Coat Weight").default_value = .16
        socket(shader.inputs, "Coat Roughness").default_value = .3
    rng = Random(1996)
    grove = Model()
    rotation = scene.camera.rotation_euler.to_matrix()
    for i, (height, lean, radius) in enumerate((
        (18,-.16,7.3), (15,.35,8.6), (16,-.32,6.8), (15,-.13,9.4), (13,.4,9.),
        (14,-.46,8.2), (17,.06,7.2), (10,-.16,7.), (16,.23,7.5), (14,-.25,9.2),
    )):
        foot = rotation @ Vector(((i%5-2)*CELL, (.5-i//5)*CELL-10, 0))
        if i in (2,6,8):
            side = 1 if i == 2 else -1
            palm(grove, rng, foot-RIGHT*side*.6, height, lean, radius, i==8, detailed=True)
            palm(grove, rng, foot+RIGHT*side*2.3, height*.61, side*.39, radius*.76, i==6, detailed=True)
        else:
            palm(grove, rng, foot-RIGHT*lean*height, height, lean, radius, i in (1,5), detailed=True)
    grove.finish({})
    with TemporaryDirectory() as tmp:
        render_frame(f"{tmp}/palms.png")
        save_webp(ROOT / "art/palm-renders.webp", scene.render.filepath)


if __name__ == "__main__":
    main()
