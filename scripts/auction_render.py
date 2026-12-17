"""Render the auction props with Blender, then pack the eleven poses losslessly."""

import math
import sys
from pathlib import Path
from typing import Any, cast

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from auction_props import BELL_SIZE, GAVEL_SIZE


def material(name, color, metal, roughness, grain=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = cast(Any, mat.node_tree)
    shader = tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Metallic'].default_value = metal
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Coat Weight'].default_value = 0.3
    coord = tree.nodes.new('ShaderNodeTexCoord')
    mapping = tree.nodes.new('ShaderNodeVectorMath')
    mapping.operation = 'MULTIPLY'
    mapping.inputs[1].default_value = grain or (1, 1, 1)
    tree.links.new(coord.outputs['Object'], mapping.inputs[0])
    noise = tree.nodes.new('ShaderNodeTexNoise')
    tree.links.new(mapping.outputs[0], noise.inputs[0])
    noise.inputs['Scale'].default_value = 1.2 if grain else 9.5
    noise.inputs['Detail'].default_value = 4
    noise.inputs['Distortion'].default_value = 0.38
    if grain:
        ramp = tree.nodes.new('ShaderNodeValToRGB')
        for stop, value, factor in zip(ramp.color_ramp.elements, (0.26, 0.7), (0.23, 1.5)):
            stop.position = value
            stop.color = (*[c * factor for c in color], 1)
        tree.links.new(noise.outputs['Fac'], ramp.inputs[0])
        tree.links.new(ramp.outputs[0], shader.inputs['Base Color'])
    bump = tree.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.21
    bump.inputs['Distance'].default_value = 0.065 if grain else 0.009
    tree.links.new(noise.outputs['Fac'], bump.inputs['Height'])
    tree.links.new(bump.outputs[0], shader.inputs['Normal'])
    return mat


def turn(mat, profile, parent=None, grooves=0, depth=0.0):
    """Revolve a list of (height, radius) pairs around the local spindle."""
    count = max(128, grooves * 12)
    vertices = []
    faces = []
    for row, (z, radius) in enumerate(profile):
        relief = math.sin(math.pi * row / (len(profile) - 1)) ** 2
        for column in range(count):
            angle = math.tau * column / count
            r = radius + depth * relief * math.cos(angle * grooves)
            vertices.append((r * math.cos(angle), r * math.sin(angle), z))
            if row:
                i = row * count + column
                j = row * count + (column + 1) % count
                faces.append((i - count, j - count, j, i))
    mesh = bpy.data.meshes.new(mat.name)
    top = len(vertices) - count
    faces.extend([tuple(reversed(range(count))), tuple(range(top, len(vertices)))])
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(mat)
    for polygon in mesh.polygons:
        polygon.use_smooth = polygon.index < top
    obj = bpy.data.objects.new(mat.name, mesh)
    collection = bpy.context.collection
    assert collection is not None
    collection.objects.link(obj)
    obj.parent = parent
    return obj


def band(mat, z, radius, width, parent=None):
    return turn(mat, [(z + width * math.sin(angle), radius + width * math.cos(angle))
                      for angle in (math.radians(i) for i in range(-90, 91, 15))], parent)


def spindle(name, parent=None):
    obj = bpy.data.objects.new(name, None)
    collection = bpy.context.collection
    assert collection is not None
    collection.objects.link(obj)
    obj.parent = parent
    return obj


def gavel(brass, walnut, ebony, copper):
    turn(ebony, [(0, 16.7), (0.2, 17.5), (0.7, 18), (1.4, 18), (1.9, 17.4),
                 (2.4, 16.5), (5.4, 16.5), (5.8, 17.1), (6.2, 17.1), (6.5, 16.7)])
    band(brass, 1.4, 17.9, 0.29)
    turn(walnut, [(2.2, 16.5), (2.6, 17), (4.75, 17), (5.2, 16.5)], grooves=96, depth=0.15)
    band(brass, 5.5, 17, 0.22)
    turn(walnut, [(6.45, 16.4), (6.85, 16), (7.12, 15), (7.2, 14)])
    band(copper, 7.12, 13.6, 0.14)
    pivot = spindle('Swing')
    pivot.location = (-21, 0, 10.3)
    head = spindle('Mallet', pivot)
    head.location.x = 27
    handle = spindle('Grip', pivot)
    handle.rotation_euler.y = math.pi / 2
    turn(walnut, [(-2, 1.5), (-1.8, 2.2), (-1.35, 2.4), (-0.5, 2.4), (0, 2.2),
                  (3, 2.35), (7, 2.25), (9, 1.95), (10, 1.58), (11, 1.5),
                  (14, 1.22), (18, 1.16), (20, 1.45), (22, 1.65), (24, 1.65)], handle)
    for z, r, width in [(-1, 2.4, 0.28), (0, 2.2, 0.15), (9, 2, 0.22), (10, 1.66, 0.28),
                        (18, 1.23, 0.17), (19, 1.41, 0.23)]:
        band(brass, z, r, width, handle)
    turn(brass, [(19.3, 1.4), (19.6, 1.8), (20.3, 1.9), (21, 2.25), (23, 2.35)], handle)
    turn(walnut, [(-7.8, 5.55), (-7.64, 6), (-7.32, 6.2), (-6.55, 6.2), (-6.3, 6),
                  (-5.9, 5.1), (-5.35, 5), (-4.8, 5.4), (-4.15, 5.7), (-3.2, 5.7),
                  (-2.9, 5.4), (2.9, 5.4), (3.2, 5.7), (4.15, 5.7), (4.8, 5.4),
                  (5.35, 5), (5.9, 5.1), (6.3, 6), (6.55, 6.2), (7.32, 6.2),
                  (7.64, 6), (7.8, 5.55)], head)
    turn(brass, [(-2.9, 5.4), (-2.7, 5.68), (-2.3, 5.7), (-2, 5.6), (2, 5.6),
                 (2.3, 5.7), (2.7, 5.68), (2.9, 5.4)], head)
    for side in (-1, 1):
        band(brass, side * 6.28, 5.95, 0.22, head)
        band(copper, side * 2.0, 5.61, 0.09, head)
        band(brass, side * 5.52, 5.08, 0.12, head)
    return pivot


def bell(brass, walnut, ebony, copper):
    turn(ebony, [(0, 17.5), (0.4, 18.8), (1, 19), (1.7, 19), (2.2, 18.7), (3, 17.3),
                 (3.4, 17.1), (4.2, 17.1), (4.6, 16.7), (4.85, 15.5)])
    band(brass, 1.2, 19, 0.28)
    band(brass, 3.65, 17.1, 0.19)
    turn(walnut, [(4.76, 16.4), (5.15, 15.8), (5.4, 15.2)])
    turn(ebony, [(5.3, 11.2), (7.4, 10.8)])
    lip = [(6.4, 13.7), (6.55, 14.15), (7.2, 14.2), (7.5, 14), (7.8, 13.4), (8.3, 13.1)]
    dome = [(8.3 + 11.6 * math.sin(math.radians(a)), 13.1 * math.cos(math.radians(a)))
            for a in range(3, 82, 3)]
    turn(brass, lip + dome)
    band(copper, 7.9, 13.4, 0.19)
    band(brass, 8.5, 13.1, 0.17)
    turn(brass, [(8.9, 13.1), (9.2, 13.13), (9.9, 13.05), (10.5, 12.93),
                 (10.9, 12.82), (11.2, 12.7)], grooves=72, depth=0.095)
    band(copper, 11.2, 12.7, 0.11)
    turn(copper, [(19.3, 3.7), (19.8, 3.6), (20.3, 2.7), (20.5, 2.5), (20.6, 2)])
    band(brass, 19.92, 3.5, 0.18)
    button = spindle('Plunger')
    turn(ebony, [(16, 1.15), (23.55, 1.15)], button)
    turn(brass, [(23.1, 1.5), (23.6, 3.9), (24, 4.3), (24.7, 4.3), (25.1, 3.9),
                 (25.4, 3), (25.6, 1)], button, grooves=40, depth=0.07)
    return button


def softbox(position, color, power, width, height):
    bpy.ops.object.light_add(type='AREA', location=position)
    lamp = cast(Any, bpy.context.object)
    lamp.rotation_euler = (Vector((0, 0, 11)) - lamp.location).to_track_quat('-Z', 'Y').to_euler()
    lamp.data.shape = 'RECTANGLE'
    lamp.data.size = width
    lamp.data.size_y = height
    lamp.data.color = color
    lamp.data.energy = power


def render(folder, samples, scale, is_bell):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = cast(Any, bpy.context.scene)
    width, height = BELL_SIZE if is_bell else GAVEL_SIZE
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = width * scale
    scene.render.resolution_y = height * scale
    scene.render.film_transparent = True
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.world = bpy.data.worlds.new('Auction house')
    scene.world.color = (0.22, 0.14, 0.10)
    angle = math.radians(10)
    focus = Vector((0, 0, (height / 2 - 3.44) / math.cos(angle)))
    eye = focus + Vector((0, -100 * math.cos(angle), 100 * math.sin(angle)))
    bpy.ops.object.camera_add(location=eye)
    camera = cast(Any, bpy.context.object)
    camera.rotation_euler = (focus - eye).to_track_quat('-Z', 'Y').to_euler()
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = width
    scene.camera = camera
    softbox((32, -24, 43), (1, 0.78, 0.5), 29000, 17, 40)
    softbox((-30, -15, 23), (0.76, 0.88, 1), 11000, 9, 38)
    softbox((10, 23, 30), (1, 0.65, 0.35), 23500, 32, 10)
    softbox((-5, -34, 36), (1, 0.89, 0.8), 6500, 24, 5)
    materials = (material('Polished brass', (0.89, 0.52, 0.145), 0.94, 0.22),
                 material('Rosewood', (0.27, 0.049, 0.013), 0.03, 0.32, (3, 3, 0.4)),
                 material('Ebonised oak', (0.016, 0.033, 0.028), 0.05, 0.29, (2, 2, 0.35)),
                 material('Old bronze', (0.38, 0.133, 0.036), 0.92, 0.31))
    motion = bell(*materials) if is_bell else gavel(*materials)
    poses = (0, -2.4, -0.85, 0.51) if is_bell else (0.235, 0.33, 0.376, 0.399, 0.364, 0.226, 0.25)
    for index, pose in enumerate(poses):
        if is_bell:
            motion.location.z = pose
        else:
            motion.rotation_euler.y = -pose
        scene.render.filepath = str(folder / f'{index + (7 if is_bell else 0)}.png')
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    folder, samples, scale = sys.argv[sys.argv.index('--') + 1:]
    for is_bell in (False, True):
        render(Path(folder), int(samples), int(scale), is_bell)
