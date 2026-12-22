"""Overhead tennis rally and campground reveal for the news films."""

from bisect import bisect_right
from math import atan2, cos, pi, sin, sqrt, tau
from random import Random

import bpy
from campsite_render import bell_tent, finishes, picnic, place, ridge
from cinema_events import palm as court_palm
from cinema_guest import guest
from cinema_service import (
    box,
    camera,
    curve,
    ellipsoid,
    frame,
    group,
    lathe,
    material,
    mesh,
    smooth,
)
from film_timing import RALLY_SECONDS, RALLY_STROKES, rally_bounce
from landmark_render import MATERIALS, Model
from landmark_render import material as paint
from mathutils import Matrix, Vector
from palm_render import palm, palm_materials


def sunlight(energy, azimuth=(-10, -12, 16)):
    scene = bpy.context.scene
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("Sunny coastal skylight")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.47, .67, 1, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = .31
    scene.world = world
    data = bpy.data.lights.new("Low afternoon sun", "SUN")
    data.energy, data.angle, data.color = energy, .078, (1, .83, .63)
    light = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(light)
    light.rotation_euler = (-Vector(azimuth)).to_track_quat("-Z", "Y").to_euler()


def racquet(grip, graphite, string, trim):
    root = group("Strung graphite racquet")
    lathe("Perforated racquet grip", (0, 0, 0),
          [(0, 0), (.021, 0), (.026, .022), (.021, .127), (.021, .147), (0, .149)],
          grip, 22).parent = root
    for i in range(10):
        curve("Grip tape spiral", [[(.022*cos(a), .022*sin(a), .016+i*.0113+j*.0004, 1)
              for j in range(25) for a in (tau*j/24,)]], .0017, trim).parent = root
    curve("Racquet throat", [[(sign*x, 0, z, 1) for x, z in ((0, .13), (.034, .222), (.094, .302))]
                             for sign in (-1, 1)], .011, graphite).parent = root
    rim = [(.137*cos(a), 0, .404+.166*sin(a), 1) for i in range(80) for a in (tau*i/79,)]
    curve("Oval racquet frame", [rim], .010, graphite).parent = root
    curve("Terra cotta frame pinstripe", [[(x, .011, z, 1) for x, _, z, _ in rim]], .0029, trim).parent = root
    strings = []
    for i in range(-7, 8):
        value = i/8
        length = sqrt(1-value*value)
        strings.extend(([(.131*value, 0, .404-.158*length, 1), (.131*value, 0, .404+.158*length, 1)],
                        [(-.131*length, .001, .404+.158*value, 1), (.131*length, .001, .404+.158*value, 1)]))
    curve("Crosswoven string bed", strings, .0012, string).parent = root
    return root


_CONTACT_TIMES = tuple(item[0] for item in RALLY_STROKES)
_BALL_RADIUS = .089


def ball_track(t):
    index = min(len(RALLY_STROKES)-2, bisect_right(_CONTACT_TIMES, t)-1)
    t0, x0, y0, z0 = RALLY_STROKES[index]
    t1, x1, y1, z1 = RALLY_STROKES[index+1]
    bounce = rally_bounce(t0, t1)
    before = t <= bounce
    axis = Vector((x0, y0, z0))
    end = Vector((x1, y1, z1))
    impact = axis.lerp(end, .75)
    impact.z = _BALL_RADIUS
    if before:
        a, b, start, stop = axis, impact, t0, bounce
    else:
        a, b, start, stop = impact, end, bounce, t1
    seconds = (t-start)/(stop-start)
    result = a.lerp(b, seconds)
    result.z += 4.905*(t-start)*(stop-t)
    return result, bounce


def move_player(player, racket, t, index):
    side = 1 if index == 0 else -1
    strokes = RALLY_STROKES[index::2]
    strike = min(strokes, key=lambda s: abs(s[0]-t))
    time, x, y, z = strike
    delta = t-time
    heading = pi/2*side + .12*sin(t*1.8)
    step = bisect_right(tuple(item[0] for item in strokes), t)
    from_time, from_x, from_y, _ = strokes[max(0, step-1)]
    to_time, to_x, to_y, _ = strokes[min(len(strokes)-1, step)]
    cross = smooth((t-from_time-.19)/max(.01, to_time-from_time-.38))
    walk_x = from_x+(to_x-from_x)*cross
    walk_y = from_y+(to_y-from_y)*cross
    footwork = .13*sin(t*5.1)*min(1., abs(delta)*3)
    stride = .37*sin(t*18.9) * min(1., abs(delta)*2)
    swing = smooth((delta+.25)/.23) * (1-smooth((delta-.02)/.32))
    figure = Vector((walk_x-.65*side+footwork, walk_y-.31*side+.11*sin(t*4.1)*min(1., abs(delta)*3), .012+.04*abs(stride)))
    player.root.location = figure
    player.root.rotation_euler = (.015*sin(t*7), -.08-.08*swing, heading)
    player.pose(head=(.27*sin(delta*2.1), .09+swing*.15), left=(-.32-.24*swing, .26, 1.1),
                right=(.37+.65*swing, .70, .24), legs=(stride+.12, -.77*stride-.05),
                knees=(.11+max(0., -stride), .13+max(0., stride)))
    bpy.context.view_layer.update()

    # Keep the racket at the animated hand and solve the reach at contact.
    contact = Vector((x, y, z))
    axis = Vector((.78*side, -.13*side, .59)).normalized()
    shoulder = player.right_arm.matrix_world.translation
    resting = player.right_hand.matrix_world.translation
    wanted = contact-axis*.404
    hand_target = resting.lerp(wanted, swing)
    local = player.root.matrix_world.inverted() @ hand_target
    upper = local-player.right_arm.location
    # A bent elbow fits the fixed lengths of the upper and lower arm.
    alen, blen = .264, .234
    reach = min(alen+blen-.0005, max(.053, upper.length))
    direction = upper.normalized()
    axial = (alen*alen + reach*reach - blen*blen)/(2*reach)
    perpendicular = direction.cross(Vector((0, 0, 1))).normalized()
    upper_point = direction*axial+perpendicular*sqrt(max(0., alen*alen-axial*axial))
    lower_point = direction*reach-upper_point
    down = Vector((0, 0, -1))
    upper_turn = down.rotation_difference(upper_point.normalized())
    lower_turn = down.rotation_difference((upper_turn.inverted() @ lower_point).normalized())
    player.right_arm.rotation_euler = upper_turn.to_euler()
    player.right_elbow.rotation_euler = lower_turn.to_euler()
    grip = shoulder + player.root.matrix_world.to_3x3() @ (upper_point+lower_point)
    tilt = Vector((.44*side, .41*side, .80)).lerp(axis, swing).normalized()
    frame_x = Vector((0, side, 0)).cross(tilt).normalized()
    frame_y = tilt.cross(frame_x)
    racket.location = grip
    racket.rotation_euler = Matrix((frame_x, frame_y, tilt)).transposed().to_euler()


def tennis():
    rng = Random(371)
    sunlight(2.65, (-8, -11, 16))
    MATERIALS.clear()
    court = material("Rolled red clay", (.50, .145, .058), .88,
                     grain=(76, (1, 1.9, 1), .38, .012))
    out = material("Pale brushed clay apron", (.44, .179, .097), .88,
                   grain=(62, (1, 2.2, 1), .43, .015))
    path = material("Resort apron limestone", (.57, .52, .40), .77,
                    grain=(43, (1, 1, 2), .4, .016))
    lawn = material("Lawn at the tennis club", (.117, .228, .047), .88,
                    grain=(37, (1, 1, 1), .66, .026))
    white = material("Painted chalk lines", (.88, .87, .72), .69)
    net = material("Dark twine and post finish", (.026, .037, .032), .74)
    brown = material("Cedar spectator benches", (.19, .079, .032), .62,
                     grain=(25, (.3, 4, 4), .68, .017))
    dark = material("Graphite fibre and synthetic grip", (.021, .025, .032), .46)
    copper = material("Burnt enamel detail", (.80, .283, .075), .31)
    cord = material("Polymer racquet strings", (.75, .69, .52), .52)
    box("Club lawn", (0, 0, -.35), (102, 103, .38), lawn)
    box("Court foundation", (0, 0, -.10), (20, 34, .16), path)
    box("Clay runout", (0, 0, -.043), (16.4, 30.7, .070), out, .006)
    box("Clay playing surface", (0, 0, -.020), (11.08, 23.90, .040), court, .008)
    for x in (-5.486, -4.115, 4.115, 5.486):
        box("Singles or doubles sideline", (x, 0, .001), (.051, 23.83, .003), white, 0)
    for y in (-11.88, 11.88):
        box("Court baseline", (0, y, .001), (10.99, .065, .003), white, 0)
        box("Center mark", (0, y*.994, .002), (.045, .19, .003), white, 0)
    for y in (-6.40, 6.40):
        box("Service line", (0, y, .001), (8.25, .048, .003), white, 0)
    box("Center service line", (0, 0, .001), (.049, 12.79, .003), white, 0)
    net_points = [[(-6.13+j*.098, 0, z, 1)
                   for j in range(126) for z in (.055+i*.083,)] for i in range(11)]
    net_points.extend([[(x, 0, .050, 1), (x, 0, .902+.148*(x/6.15)**2, 1)]
                       for j in range(126) for x in (-6.13+j*.098,)])
    curve("Tennis net knots", net_points, .0071, net)
    curve("Taped regulation net top", [[(x, 0, .914+.155*(x/6.15)**2, 1)
                                        for i in range(109) for x in (-6.15+i*12.30/108,)]], .031, white)
    for x in (-6.22, 6.22):
        lathe("Metal net post and cap", (x, 0, 0),
              [(0, 0), (.101, 0), (.078, .085), (.046, .10), (.046, 1.06), (.061, 1.09), (0, 1.115)], net, 24)
    curve("White center net strap", [[(0, -.012, .03, 1), (0, -.012, .914, 1)]], .028, white)
    rail = []
    for x in (-9.9, 9.9):
        for i in range(16):
            y = -15.85+i*2.11
            box("Dark painted fence post", (x, y, 1.008), (.08, .08, 2.04), net, .015)
        for z in (.21, 1.96):
            rail.append([(x, -16, z, 1), (x, 16, z, 1)])
        for k in range(102):
            y = -15.9+k*.316
            rail.append([(x, y, .22, 1), (x, y+.34, 1.96, 1)])
            rail.append([(x, y, .22, 1), (x, y-.34, 1.96, 1)])
    curve("Court perimeter fence", rail, .009, net)
    for x in (-8.9, 8.9):
        for y in (-7.2, 3.5, 9.4):
            for d in (-.75, .75):
                box("Bench concrete foot", (x, y+d, .21), (.39, .17, .42), path)
            for d in (-.16, .0, .16):
                box("Bench cedar slat", (x+d, y, .435), (.14, 2.18, .085), brown)
    palm_bark = material("Date palm bark", (.21, .119, .066), .74)
    palm_green = material("Gusty green palm ribbons", (.076, .249, .047), .63)
    for i in range(14):
        x = (-1 if i%2 else 1)*rng.uniform(12, 14.5)
        court_palm("Court-side palm", x, -14.6+i*2.24, -.2, rng.uniform(2.3, 4.9), palm_bark, palm_green)
    players = (guest((0, 0, 0), shirt="#f0f0e1", trousers="#404f68", hair="#4f301f"),
               guest((0, 0, 0), shirt="#4b8f88", trousers="#e5d8b7", skin="#aa6740", hair="#251d18"))
    racquets = tuple(racquet(dark, dark, cord, copper) for player in players)
    ball = group("Flying chartreuse ball")
    felt = material("Fiber-rich chartreuse wool", (.72, .93, .016), .89, emission=.60,
                    grain=(61, (1, 1, 1), .37, .003))
    ellipsoid("Felt tennis ball", (0, 0, 0), (_BALL_RADIUS,)*3, felt, 28).parent = ball
    ring = [(_BALL_RADIUS*cos(h)*cos(a), _BALL_RADIUS*cos(h)*sin(a),
             _BALL_RADIUS*sin(h), 1) for i in range(90) for a in (tau*i/89,) for h in (.69*cos(2*a),)]
    curve("Pale welt on the ball", [ring], .0019, white).parent = ball
    kicker = camera(43, 8)
    kicker.data.dof.use_dof = False

    def pose(q):
        t = RALLY_SECONDS*q
        position, bounce = ball_track(t)
        ball.location = position
        compression = .15*max(0., 1-abs(t-bounce)*34)
        ball.scale = (1+.42*compression, 1+.42*compression, 1-compression)
        ball.rotation_euler = (t*16.2, -.66+t*11.6, .73+t*8.6)
        for i, (player, racket) in enumerate(zip(players, racquets)):
            move_player(player, racket, t, i)
        rise = smooth(q/.45)
        sweep = sin(q*pi*.86)
        kicker.data.lens = 45-8*rise
        frame(kicker, (-10.1+7.5*q, -14+6.9*q, 21.8+12.5*rise),
              (.7+1.3*sweep, -.82+.41*q, .03))

    return pose


def coast():
    turf = material("Coastal meadow grasses", (.186, .288, .054), .90,
                    grain=(58, (1, 1, 1), .84, .043))
    sand = material("Apricot-white dunes", (.77, .63, .397), .87,
                    grain=(65, (1, 1, 1), .36, .018))
    shallows = material("Sunlit turquoise shallows", (.087, .50, .46), .39,
                        grain=(36, (1, 1, 1), .48, .027))
    blue = material("Blue offshore water", (.020, .21, .354), .33,
                    grain=(45, (1, 1, 1), .51, .029))
    foam = material("Seafoam tips", (.71, .86, .79), .77)
    rock = material("Exposed island granite", (.263, .230, .174), .86,
                    grain=(38, (1, 1, 2), .83, .021))
    water_shader = blue.node_tree.nodes.get("Principled BSDF")
    water_shader.inputs["Coat Weight"].default_value = .35
    water_shader.inputs["Coat Roughness"].default_value = .18
    box("Open turquoise ocean", (0, 6, -.35), (370, 356, .32), blue, 0)

    def coast_point(a, t, z):
        wiggle = 1+.067*sin(3*a+.5)+.052*sin(5*a-.83)+.019*sin(10*a)
        return 31.8*t*wiggle*cos(a), 5+27.3*t*wiggle*sin(a), z

    sectors = 180
    bands = (0., .10, .20, .33, .48, .62, .71, .77, .83, .91, 1., 1.10, 1.20, 1.34)
    vertices = []
    for zone, t in enumerate(bands):
        for i in range(sectors):
            a = i*tau/sectors
            hummocks = (.13*sin(8*a+t*17)+.13*cos(5*a-t*19)) * max(0, 1-t*.92)
            z = .01+hummocks+.15*sin(pi*t)**2 if 6 <= zone <= 9 else .015
            if zone >= 9:
                z = (.12, -.099, -.169, -.182, -.188)[zone-9]
                z += .0075*sin(a*16) if zone <= 10 else 0
            vertices.append(coast_point(a, t, z))
    terrain = mesh("Campsite terrain and foreshore", vertices,
                   [(j*sectors+i, (j+1)*sectors+i, (j+1)*sectors+(i+1)%sectors,
                     j*sectors+(i+1)%sectors) for j in range(len(bands)-1) for i in range(sectors)],
                   turf, True)
    terrain.data.materials.append(shallows)
    spectrum = terrain.data.color_attributes.new(name="Shore color", type="FLOAT_COLOR", domain="POINT")
    colors = tuple(Vector(mat.diffuse_color[:3]) for mat in (turf, sand, shallows, blue))
    for index, attribute in enumerate(spectrum.data):
        ring, sector = divmod(index, sectors)
        t = bands[ring]
        a = sector*tau/sectors
        boundary = .737+.034*sin(5*a+.7)+.018*cos(8*a)
        land = colors[0].lerp(colors[1], smooth((t-boundary+.021)/.11))
        sea = colors[2].lerp(colors[3], smooth((t-1.04)/.30))
        color = land.lerp(sea, smooth((t-.998)/.10))
        attribute.color = (*color, 1)
    for coating in (turf, shallows):
        tree = coating.node_tree
        vertex = tree.nodes.new("ShaderNodeVertexColor")
        vertex.layer_name = "Shore color"
        grain = tree.nodes.get("Noise Texture")
        mix = tree.nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = .37
        tree.links.new(vertex.outputs["Color"], mix.inputs[1])
        tree.links.new(grain.outputs["Fac"], mix.inputs[2])
        shader = tree.nodes.get("Principled BSDF")
        tree.links.new(mix.outputs[0], shader.inputs["Base Color"])
    for face in terrain.data.polygons:
        face.material_index = int(face.index//sectors >= 10)

    for x, y, sx, sy, sz in ((-8.1, 21.7, 5.4, 4.2, 4.1), (.44, 24, 6.7, 4.67, 5.8),
                             (-3.6, 25.4, 3.5, 3.6, 3.7), (10.2, 22.9, 3.6, 2.9, 2.65),
                             (13.9, 21.5, 2.1, 2.3, 2.14), (-17.4, 14.94, 2.2, 3.9, 2.6)):
        obj = ellipsoid("Rounded granite headland", (x, y, -.27), (sx, sy, sz), rock, 37)
        for vertex in obj.data.vertices:
            a = atan2(vertex.co.y, vertex.co.x)
            m = 1+(1-vertex.co.z**2)*(.056*sin(8*a+4*vertex.co.z)+.047*cos(5*a-4*vertex.co.z))
            vertex.co *= m

    rng = Random(571)
    strips = []
    for i in range(36):
        a, reach = rng.uniform(0, tau), rng.uniform(.033, .16)
        points = []
        for j in range(21):
            t = j/20
            pts = coast_point(a+t*reach, 1.012+.009*sin(2.4*t+i)+.009*cos(4.5*t+i), -.090)
            points.append((*pts, .26+.72*sin(pi*t)))
        strips.append(curve("Ripple washing the shore", [points], .025, foam))

    def waves(q):
        for i, strip in enumerate(strips):
            strip.location.z = .022+.042*sin(tau*q*2.7+i*.32)
            strip.scale.x = strip.scale.y = 1+.0023*sin(tau*q*2.7+i*.32)

    return waves


def campsite():
    from cinema_camper import lounging_camper, pull_back

    rng = Random(98)
    sunlight(2.65, (-9, -17, 13.6))
    MATERIALS.clear()
    finishes()
    palm_materials()
    for key, color in (("canvas-red", "#df5637"), ("canvas-scarlet", "#aa382b"),
                       ("canvas-blue", "#5c8cbb"), ("canvas-royal", "#35537e"),
                       ("canvas-lime", "#9bbd3e"), ("canvas-olive", "#527536"),
                       ("canvas-cream", "#e7cf9c"), ("canvas-rust", "#bc8550"),
                       ("camp-post", "#865b35"), ("camp-paver", "#b9a483")):
        paint(key, color, grain=14, rough=.69, vary=.2)

    waves = coast()
    pitch = Vector((.5, -6.0, .015))
    occupant = lounging_camper(pitch)
    scene = bpy.context.scene
    model = Model()
    ridge(model, place(-.60, -.95, -1.23), 2.30, 1.98, 2.48, "canvas-lime", "canvas-olive")
    ridge(model, place(-7.6, 1.31, .43), 1.61, 1.36, 1.80, "canvas-red", "canvas-scarlet")
    ridge(model, place(6.08, .1, -2.31), 1.63, 1.49, 2.13, "canvas-blue", "canvas-royal")
    bell_tent(model, place(5.0, 6.3, .25), 2.07, 2.91, -.22)
    picnic(model, -4.35, -4.61, .44)
    picnic(model, 9.4, 6.1, -.62)
    for i in range(17):
        y = -.3+i*1.09
        x = -3.16+.87*sin(y*.28)
        for j in range(3):
            model.box("camp-paver", (x+j*.265, y, .001), (x+.23+j*.265, y+.50, .027))
    palette = (("canvas-red", "canvas-scarlet"), ("canvas-royal", "canvas-blue"),
               ("canvas-gold", "canvas-ochre"), ("canvas-foam", "canvas-teal"),
               ("canvas-lime", "canvas-olive"), ("canvas-cream", "canvas-rust"),
               ("canvas-purple", "canvas-lilac"))
    for j in range(5):
        for i in range(8):
            x, y = -22+6.15*i+rng.uniform(-.62,.62), -12+6.7*j+rng.uniform(-.61,.61)
            if ((x/26)**2 + ((y-5)/20.3)**2 > .92 or
                    (abs(x)<12 and -7<y<9) or (abs(x-pitch.x)<4.2 and y<0) or abs(x+3.17)<1.35):
                continue
            angle = rng.uniform(-pi, pi)
            r = rng.uniform(.76, 1.13)
            if (i+j)%7 == 0:
                bell_tent(model, place(x, y, angle), 1.75*r, 2.48*r, .22)
            else:
                body, wall = palette[(i+2*j)%len(palette)]
                ridge(model, place(x, y, angle), 1.86*r, 1.43*r, 1.99*r, body, wall)
            if (i+j) % 4 == 0:
                picnic(model, x+2.8, y+1.94, angle)
    model.finish({})

    palms = Model()
    palm(palms, rng, Vector((0,0,0)), 7.6, .17, 3.9, True)
    originals = tuple(palms.finish({}).values())
    roots = ((-6.9, -7.9), (5.5, -6.9), (12.7, -.3), (-11.5, 3.3), (-11.4, 9.7),
             (-20.4, -5.9), (-24, 3.4), (24.2, 5.1), (22.8, -1.7), (17.9, 15.5),
             (10.4, 15.91), (-8.61, 15.43), (-23.4, 12.7), (23, 11.31))
    for i, (x, y) in enumerate(roots):
        placement = Matrix.Translation((x, y, .06)) @ Matrix.Rotation(i*1.91, 4, "Z")
        placement @= Matrix.Scale(rng.uniform(.62, 1.01), 4)
        for original in originals:
            current = original.copy() if i else original
            if i:
                scene.collection.objects.link(current)
            current.matrix_world = placement

    grass = Model()
    for j in range(3500):
        x, y = rng.uniform(-28, 28), rng.uniform(-17, 24)
        if ((x/26)**2+((y-5)/21.2)**2 > .93 or abs(x-pitch.x)<1.0 and abs(y-pitch.y)<1.25 or
                abs(x+3.1-.9*sin(y*.28))<.52 and -.6<y<17):
            continue
        for i in range(rng.randint(3, 7)):
            xp = x+rng.uniform(-.21, .21)
            yp = y+rng.uniform(-.18, .18)
            height, width = rng.uniform(.07, .24), rng.uniform(.012, .037)
            grass.solid(rng.choice(("leaf-lime", "leaf-green", "leaf-olive")),
                        [(xp-width, yp, .023), (xp+width, yp, .023),
                         (xp+rng.uniform(-.096, .092), yp+rng.uniform(-.05, .09), height)],
                        [(0, 1, 2)])
    grass.finish({})

    denim = material("Taut resort flags", (.83, .21, .072), .66)
    yellow = material("Taut camp pennants", (.96, .66, .074), .58)
    wood = material("Wooden tent marker stakes", (.36, .229, .106), .72)
    flags = []
    for i in range(8):
        y = .8+2.12*i
        x = -4.26+.91*sin(y*.28)
        lathe("Camp trail marker", (x, y, 0), [(0, 0), (.026, 0), (.022, 1.31), (0, 1.34)], wood, 12)
        flag = mesh("Wind-tugged pennant", [(x, y, 1.31), (x, y, 1.04), (x, y, 1.17)],
                    [(0, 1, 2)], denim if i%2 else yellow)
        flags.append((flag, x, y))

    hikers = (guest((-2.7, -4.9, 0), shirt="#c84d39", trousers="#dac5a0", outfit="explorer",
                    skin="#d29461"),
              guest((1.8, -4.42, 0), shirt="#eec879", trousers="#687e65", outfit="beach",
                    skin="#aa654d", hair="#38291f"),
              guest((-1.7, 5, 0), shirt="#6e9eb3", trousers="#ba9c76", outfit="explorer",
                    skin="#a66c46", hat=True))
    cam = camera(31, 9)
    cam.data.dof.use_dof = False
    scene.view_settings.exposure = .3

    def pose(q):
        distance, elevation, azimuth, travel = pull_back(q)
        focus = (pitch+Vector((0, -1.0, .52))).lerp(Vector((1.0, 3.2, 0)), travel)
        away = Vector((sin(azimuth)*cos(elevation), -cos(azimuth)*cos(elevation), sin(elevation)))
        cam.data.lens = 40-6*travel
        frame(cam, focus+away*distance, focus)
        occupant(q, 14*q)
        lead = q
        waves(q)
        for i, (flag, x, y) in enumerate(flags):
            a = 6.1*q+i*.67
            flag.data.vertices[2].co = (x+.31+.09*sin(a), y+.13*cos(a), 1.16+.065*cos(a*1.4))
            flag.data.update()
        for i, (hiker, x, y, angle) in enumerate(zip(hikers, (-3.2, 3.6, -1.7), (-3.9, -4.1, 5.33),
                                                   (1.18, 1.99, 1.5))):
            walk = sin(q*95+i*2.31)
            distance = lead*(2.03+i*.77)
            hiker.root.location = (x+distance*cos(angle), y+distance*sin(angle), .01+.032*abs(walk))
            hiker.root.rotation_euler.z = angle+.075*sin(q*51+i)
            hiker.pose(head=(.18*sin(q*17+i), .11), left=(.33*walk,.10,.33),
                       right=(-.39*walk,.12,.28), legs=(.41*walk,-.41*walk),
                       knees=(max(0, -.53*walk), max(0, .53*walk)))

    return pose


def setup(name):
    return {"tennis": tennis, "abcamper": campsite}[name]()
