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


def map_leaf(model, mat, base, offset, across, width, lift, twist):
    mesh = model.mesh(mat)
    uv = mesh.loops.layers.uv.verify()
    previous = []
    rib = []
    steps = 12
    tracks = (-1, -.48, 0, .48, 1)
    for i in range(steps+1):
        u = i/steps
        bow = sin(pi*u)
        middle = base + offset*u + UP*lift*bow
        breadth = width*(.014+.986*bow)*(1+.07*sin(twist+tau*u))
        row = []
        for v in tracks:
            curl = .48*(1-abs(v)**1.5) + v*(.38*sin(twist+3*u) + .23*u) - .10*v**4
            vertex = middle + breadth*(v*across + curl*UP)
            row.append(mesh.verts.new(vertex))
        crest = row[2].co + UP*.007
        stripe = across*(breadth*.029)
        rib.extend((crest-stripe, crest+stripe))
        if previous:
            for j in range(len(tracks)-1):
                face = mesh.faces.new((previous[j], previous[j+1], row[j+1], row[j]))
                face.smooth = True
                for loop, (s, v) in zip(face.loops, (
                    (u-1/steps, tracks[j]), (u-1/steps, tracks[j+1]), (u, tracks[j+1]), (u, tracks[j]),
                )):
                    loop[uv].uv = (s - .045*abs(v), (v+1)/2)
        previous = row
    model.solid("vein", rib, [(i, i+1, i+3, i+2) for i in range(0, steps*2, 2)], smooth=True)


def frond(model, rng, origin, angle, length, lift, fall, tone, detailed, map_detail=False):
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
            if map_detail:
                shade = min(4, tone+rng.choice((0,0,0,1)))
                map_leaf(model, f"blade{shade}", base, offset, forward, width, span*length*.17,
                         angle + side*i*.57)
                continue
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


def map_trunk(model, trunk, height):
    def loop(t, offset, swell):
        row = []
        for j in range(64):
            a = tau*j/64
            u = t + offset + .003*sin(3*a+16*t) + .002*cos(7*a-54*t)
            r = height*(.065-.024*t+.039*(1-t)**14)
            r *= swell*(1+.011*sin(13*a + t*8) + .008*cos(21*a+t*12))
            row.append(trunk(u) + Vector((r*cos(a), r*sin(a), 0)))
        return row

    bark = []
    for i in range(24):
        t = i/24
        bark.extend(loop(t, h, w) for h,w in ((0,.972),(.011,.961),(.026,.933),(.036,.945)))
        model.loft("scar", [loop(t, h, w) for h,w in ((-.004,.95),(0,1.023),(.003,1.016),(.008,.967))])
    bark.append(loop(1, 0, .94))
    model.loft("bark", bark)


def shoot(model, mat, points, radius):
    rings = []
    for i, point in enumerate(points):
        axis = points[min(i+1, len(points)-1)] - points[max(0, i-1)]
        frame = axis.to_track_quat("Z", "Y")
        width = radius*(1-.91*i/(len(points)-1))
        rings.append([point + frame @ Vector((width*cos(a*tau/8), width*sin(a*tau/8), 0)) for a in range(8)])
    model.loft(mat, rings)


def map_fruit(model, centre, radial, mat):
    orientation = (-UP + radial*.31).to_track_quat("Z", "Y").to_matrix()
    rings = []
    for i in range(1, 16):
        t = pi*i/16
        row = []
        for j in range(32):
            a = tau*j/32
            r = .73*sin(t)*(1+.061*cos(3*a))*(.94-.09*cos(t))
            row.append(centre + orientation @ Vector((r*cos(a), r*sin(a), -.85*cos(t))))
        rings.append(row)
    model.loft(mat, rings)


def map_crown(model, crown, height):
    for i in range(5):
        a = i*tau/5+.16
        radial = Vector((cos(a), sin(a), 0))
        cross = UP.cross(radial)
        base = crown - UP*height*.036 + radial*height*.025
        tip = base + (radial*.111-UP*.093)*height
        middle = base.lerp(tip, .5)+UP*height*.013
        shoot(model, "rib", [base, middle, tip], height*.009)
        for j in range(4):
            origin = middle.lerp(tip, j*.21)
            for side in (-1, 1):
                branch = side*cross*(.026-j*.004)
                assert isinstance(branch, Vector)
                end = origin+height*((radial-UP*.73)*.016+branch)
                shoot(model, "spadix", [origin, origin.lerp(end, .56)+UP*height*.008, end], height*.004)
                for k in range(3):
                    bud = origin.lerp(end, .46+k*.23)
                    shoot(model, "spadix", [bud-UP*height*.002, bud+UP*height*.008], height*.0038)


def palm(model, rng, foot, height, lean, radius, golden, *, detailed=False, map_detail=False):
    detailed = detailed or map_detail

    def trunk(t):
        return foot + height * (UP*t + RIGHT*lean*(2*t-t*t))

    if map_detail:
        map_trunk(model, trunk, height)
    else:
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
        direction = Vector((cos(a), sin(a), -.97-rng.random()*.7))
        nut = crown + direction*height*.089
        mat = "coconut" if n%3 else "husk"
        if map_detail:
            radial = Vector((direction.x, direction.y, 0))
            map_fruit(model, nut, radial, mat if n%4 else "unripe")
            stem(model, "rib", crown+radial*.2, nut+.5*UP, .13, .055)
        else:
            sphere(model, mat, nut, (.73,.73,.85), IDENTITY)
    if map_detail:
        map_crown(model, crown, height)
    for tier, (count, reach, lift, fall) in enumerate(((7,1.,.78,1.16), (7,.91,1.36,1.16), (5,.58,1.96,1.05))):
        phase = rng.random()*tau
        for i in range(count):
            frond(model, rng, crown, phase+tau*i/count, radius*reach*rng.uniform(.85,1.1),
                  lift, fall+rng.uniform(-.2,.2), tier + int(golden), detailed, map_detail)
    sphere(model, "husk", foot, (2, 1.85, .52), IDENTITY)
    for i in range(23):
        a = i*tau/23
        radial = Vector((cos(a), sin(a), 0))
        half = foot + radial*1.84 + UP*rng.uniform(.62,1.28)
        spread = UP.cross(radial)*.39
        tip = foot + radial*rng.uniform(2.1,3.3) + UP*rng.uniform(.33,2.1)
        mat = f"blade{1+i%3}"
        if map_detail:
            assert isinstance(spread, Vector)
            map_leaf(model, mat, foot, tip-foot, spread.normalized(), .39, half.z-(foot.z+tip.z)/2, a)
            if i%2 == 0:
                root = foot + radial*min(1.11, .064*height) + UP*.8
                end = foot + radial*(2.12+.17*cos(5*a)) + UP*.12
                shoot(model, "root", [root, root.lerp(end, .34)+UP*.15, root.lerp(end, .7), end],
                      .14+.04*sin(7*a))
        else:
            model.solid(mat, [foot, half-spread, half+UP*.18, half+spread, tip],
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


def leaf_finish(name):
    tree = MATERIALS[name].node_tree
    assert tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    coords = next(n for n in tree.nodes if n.type == "TEX_COORD")
    grain = next(n for n in tree.nodes if n.type == "BUMP")
    noise = next(n for n in tree.nodes if n.type == "TEX_NOISE")
    socket(shader.inputs, "Coat Weight").default_value = .22
    socket(shader.inputs, "Coat Roughness").default_value = .27
    socket(noise.inputs, "Detail").default_value = 2
    socket(grain.inputs, "Strength").default_value = .14
    veins = tree.nodes.new("ShaderNodeTexWave")
    assert isinstance(veins, bpy.types.ShaderNodeTexWave)
    veins.bands_direction = "X"
    socket(veins.inputs, "Scale").default_value = 5.6
    tree.links.new(coords.outputs["UV"], socket(veins.inputs, "Vector"))
    relief = tree.nodes.new("ShaderNodeBump")
    socket(relief.inputs, "Strength").default_value = .28
    socket(relief.inputs, "Distance").default_value = .012
    tree.links.new(socket(veins.outputs, "Fac"), relief.inputs["Height"])
    tree.links.new(grain.outputs["Normal"], relief.inputs["Normal"])
    tree.links.new(relief.outputs["Normal"], shader.inputs["Normal"])
    tree.links.new(relief.outputs["Normal"], shader.inputs["Coat Normal"])
    transmitted = tree.nodes.new("ShaderNodeBsdfTranslucent")
    ramp = next(n for n in tree.nodes if n.type == "VALTORGB")
    tree.links.new(ramp.outputs["Color"], transmitted.inputs["Color"])
    finish = tree.nodes.new("ShaderNodeMixShader")
    socket(finish.inputs, "Fac").default_value = .17
    tree.links.new(shader.outputs[0], finish.inputs[1])
    tree.links.new(transmitted.outputs[0], finish.inputs[2])
    output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    tree.links.new(finish.outputs[0], output.inputs["Surface"])


def palm_materials():
    material("bark", "#966343", grain=6, vary=.55)
    material("scar", "#b48556", grain=8, vary=.42)
    material("rib", "#b6a547", grain=2)
    material("coconut", "#c47731", grain=4, vary=.24, rough=.48)
    material("unripe", "#7e8a36", grain=4, vary=.24, rough=.43)
    material("spadix", "#dabc75", grain=3, vary=.15, rough=.59)
    material("root", "#806142", grain=7, vary=.41)
    material("flower", "#ee4e35", glow=.19)
    material("pollen", "#ffce2c", glow=.34)
    material("vein", "#a7b952", rough=.46)
    material("husk", "#813e28", grain=6, vary=.37)
    for name in ("bark", "scar", "root", "husk", "coconut", "unripe"):
        tree = MATERIALS[name].node_tree
        assert tree
        coords = next(n for n in tree.nodes if n.type == "TEX_COORD")
        noise = next(n for n in tree.nodes if n.type == "TEX_NOISE")
        fibres = tree.nodes.new("ShaderNodeVectorMath")
        assert isinstance(fibres, bpy.types.ShaderNodeVectorMath)
        fibres.operation = "MULTIPLY"
        socket(fibres.inputs, "Vector_001").default_value = (1.8, 1.8, .37)
        tree.links.new(coords.outputs["Object"], socket(fibres.inputs, "Vector"))
        tree.links.new(socket(fibres.outputs, "Vector"), noise.inputs["Vector"])
    for i, color in enumerate(("#115344", "#227549", "#469d38", "#87bd35", "#c7d745")):
        material(f"blade{i}", color, grain=2, vary=.29, rough=.49, glow=.045)
        leaf_finish(f"blade{i}")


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
    palm_materials()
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
            palm(grove, rng, foot-RIGHT*side*.6, height, lean, radius, i==8, map_detail=True)
            palm(grove, rng, foot+RIGHT*side*2.3, height*.61, side*.39, radius*.76, i==6, map_detail=True)
        else:
            palm(grove, rng, foot-RIGHT*lean*height, height, lean, radius, i in (1,5), map_detail=True)
    grove.finish({})
    with TemporaryDirectory() as tmp:
        render_frame(f"{tmp}/palms.png")
        save_webp(ROOT / "art/palm-renders.webp", scene.render.filepath)


if __name__ == "__main__":
    main()
