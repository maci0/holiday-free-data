"""The island council, where the last flag settles the challenge."""

from math import atan2, cos, exp, hypot, pi, sin, tau

import bpy
from cinema_bathers import aim_head
from cinema_guest import guest
from cinema_lagoon import empty, mesh
from cinema_passengers import combed_hair
from cinema_pensioner import ball, curve, ease, eyelids, paint, point_fingers, pulse, reach, stroke
from landmark_render import linear
from mathutils import Matrix, Vector

TOP = .755
RELIEF = Vector((-.66, -.10, TOP))
PLANTED = Vector((-.90, -.15, TOP+.105))


def chair(s, center, yaw):
    root = s.empty("Teak beach chair", center)
    root.rotation_euler.z = yaw
    s.box("Teak chair seat", (0, 0, .43), (.43, .43, .055), s.wood, .019, root)
    s.box("Canvas chair seat cushion", (.012, 0, .479), (.37, .372, .068), s.cream, .037, root)
    for sign in (-1, 1):
        y = sign*.192
        s.line("Teak chair stretcher", [(-.21, y, .26), (.19, y, .26)], .020, s.wood, root)
        s.line("Chair back upright", [(-.255, y, .024), (-.18, y, .48), (-.252, y, .99)], .025, s.wood, root)
        s.line("Chair front leg", [(.235, y, .024), (.184, y, .45)], .028, s.wood, root)
    for j in range(9):
        y = -.16+.04*j
        s.line("Curved rattan chair back", [(-.168, y, .49), (-.219, y, .68), (-.243, y, .96)], .013, s.wood, root)
    s.line("Rounded top rail", [(-.255, -.205, .962), (-.248, 0, 1.013), (-.255, .205, .962)], .028, s.wood, root)
    return root


def pennant(name, color, size=1.):
    """A flag standing on its own origin. Returns the rig and a flutter control."""
    cloth = paint(name, color, rough=.7)
    pole = paint("Brass flag pin", (.62, .42, .14), rough=.3, metal=.8)
    rig = empty(name)
    stroke("Flag pin", [(0, 0, 0), (0, 0, .30*size)], [.0045*size, .0055*size], pole, rig, 12)
    ball("Pin head", (0, 0, .305*size), (.011*size,)*3, pole, rig)
    columns = 12
    flag = mesh(name, [(0, 0, 0)]*(2*columns+2), [(2*i, 2*i+2, 2*i+3, 2*i+1) for i in range(columns)], [cloth], smooth=True)
    flag.parent = rig

    def flutter(t):
        coords = []
        for i in range(columns+1):
            u = i/columns
            wave = .022*size*u*sin(8*u-t*7)
            for edge in (.29-.045*u, .165+.045*u):
                coords.extend((u*.19*size, wave, edge*size))
        flag.data.vertices.foreach_set("co", coords)
        flag.data.update()

    flutter(0)
    return rig, flutter


def relief():
    """A tabletop model of the island in its own tray of sea."""
    sea = paint("Lacquered model sea", (.018, .22, .33), rough=.16)
    rim = paint("Relief tray rim", (.20, .078, .027), rough=.4)
    land = [paint("Model beaches", (.76, .60, .34), rough=.9), paint("Model forests", (.095, .27, .055), rough=.95, relief=.004, grain=60),
            paint("Model peaks", (.30, .26, .21), rough=.9)]
    walls = paint("Model hotels", (.88, .80, .66), rough=.6)
    roofs = paint("Model roofs", (.60, .13, .055), rough=.6)
    tray = empty("Island relief")
    tray.location = RELIEF
    stroke("Relief sea", [(0, 0, .004), (0, 0, .030)], [.45, .45], sea, tray, 80)
    stroke("Tray rim", [(.455*cos(tau*i/80), .455*sin(tau*i/80), .024) for i in range(81)], [.018]*81, rim, tray, 10)

    def height(x, y):
        a, r = atan2(y, x), hypot(x, y)
        shore = .345*(1+.10*sin(3*a+.4)+.07*cos(5*a))
        rise = max(0., 1-r/shore)
        peaks = (.125*exp(-((x-.05)**2+(y-.13)**2)/.0085)+.085*exp(-((x-.18)**2+(y+.03)**2)/.0068)
                 +.055*exp(-((x+.12)**2+(y-.16)**2)/.0060))
        return .024+.052*rise**.55+peaks*min(1., rise*3)+.004*sin(61*x+9)*sin(53*y)*rise if rise else .012

    n = 84
    step = .86/n
    grid = [(-.43+i*step, -.43+j*step) for j in range(n+1) for i in range(n+1)]
    points = [(x, y, height(x, y)) for x, y in grid]
    faces, tint = [], []
    for j in range(n):
        for i in range(n):
            face = (j*(n+1)+i, j*(n+1)+i+1, (j+1)*(n+1)+i+1, (j+1)*(n+1)+i)
            z = sum(points[k][2] for k in face)/4
            if z > .017:
                faces.append(face)
                tint.append(0 if z < .047 else 1 if z < .125 else 2)
    mesh("Model island", points, faces, land, tint, True).parent = tray
    for x, y, w, h in ((-.03, -.17, .045, .075), (.04, -.21, .034, .045), (.24, -.12, .034, .055), (-.21, .06, .038, .038), (.12, -.13, .03, .035)):
        z = height(x, y)-.006
        for dz, half, tall, mat in ((0, w/2, h, walls), (h, w/2+.004, .007, roofs)):
            corners = [(x+sx*half, y+sy*half, z+dz+k*tall) for k in (0, 1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            mesh("Model hotel", corners, [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], [mat]).parent = tray
    return height


def captains_cap():
    white = paint("White cotton cap", (.88, .86, .79), rough=.8, relief=.002, grain=90)
    band = paint("Navy cap band", (.018, .030, .075), rough=.6)
    peak = paint("Glossy cap peak", (.012, .013, .018), rough=.16)
    gold = paint("Gold cap braid", (.80, .52, .12), rough=.3, metal=.7)
    cap = empty("Captain's cap")
    stroke("Cap crown", [(0, 0, .038), (-.002, 0, .062), (-.004, 0, .088), (-.006, 0, .106), (-.006, 0, .114)],
           [.119, .136, .150, .132, .05], white, cap, 56)
    stroke("Cap band", [(0, 0, 0), (0, 0, .004), (0, 0, .040), (0, 0, .043)], [.112, .1195, .1205, .112], band, cap, 56)
    vertices = []
    for i in range(25):
        a = -1.05+2.10*i/24
        reach_out = .068*cos(a*1.38)**.7 if abs(a) < 1.04 else 0
        for lift in (.012, .004):
            vertices.append((.116*cos(a), .116*sin(a), lift))
            vertices.append(((.118+reach_out)*cos(a), (.118+reach_out)*sin(a), lift-.030*reach_out/.068))
    faces = []
    for i in range(24):
        k = 4*i
        faces += [(k, k+1, k+5, k+4), (k+2, k+6, k+7, k+3), (k+1, k+3, k+7, k+5)]
    mesh("Cap peak", vertices, faces, [peak], smooth=True).parent = cap
    stroke("Gold braid", [(.1225*cos(-1.05+2.1*i/20), .1225*sin(-1.05+2.1*i/20), .013) for i in range(21)], [.0042]*21, gold, cap, 8)
    ball("Cap badge", (.124, 0, .043), (.005, .017, .017), gold, cap)
    return cap


def table_setting(s):
    teak = s.mat("Sun-polished council teak", (.34, .15, .049), .39)
    s.texture(teak, ((.145, .052, .017), (.48, .224, .075)), 11, .22, (.6, 13, 2))
    s.lathe("Round council table", (0, .03, TOP), [(0, -.07), (1.42, -.07), (1.48, -.050), (1.49, -.022), (1.47, 0), (0, 0)], teak, n=96)
    s.lathe("Copper table inlay", (0, .03, TOP+.001), [(1.30, 0), (1.32, 0)], s.gold, n=96)
    for i in range(4):
        a = pi/4+pi/2*i
        x, y = .91*cos(a), .91*sin(a)+.03
        s.box("Oak table leg", (x, y, .35), (.115, .115, .68), s.wood, .025)
        s.line("Carved table support", [(x, y, .50), (x*.62, (y-.03)*.62+.03, .67)], .042, s.wood)
    sheet = s.mat("Formal ivory letter paper", (.90, .82, .64), .79)
    for x, y, angle in ((-.62, .98, -.6), (.02, 1.08, .1), (.62, .92, .5), (1.05, .38, 1.2), (.35, -.42, -.2)):
        root = s.empty("Council papers", (x, y, TOP+.006))
        root.rotation_euler.z = angle
        s.box("Ballot sheet", (0, 0, 0), (.27, .205, .008), sheet, .003, root)
        for i in range(6):
            s.line("Written voting notes", [(-.10, -.065+.025*i, .0055), (.10-.03*(i % 3), -.065+.025*i, .0055)], .0016, s.blue, root)
        s.line("Ballot pen", [(-.07, -.125, .006), (.10, -.112, .008)], .0055, s.gold, root)


def tumbler(s, at):
    root = empty("Water tumbler")
    root.location = at
    glass = s.lathe("Glass", (0, 0, 0), [(0, 0), (.031, 0), (.041, .012), (.046, .100), (.043, .101), (.039, .095), (.035, .020), (0, .016)], s.glass, n=36)
    glass.parent = root
    stroke("Iced tea", [(0, 0, .017), (0, 0, .070)], [.034, .039], paint("Iced tea", (.52, .17, .025), rough=.18), root, 32)
    return root


def council(s):
    s.shore(16.5, 11.6)
    s.hotel(4.6, 7.1, 6.25)
    s.villa(-6.5, 5.82, 2.56, 1.49, .3)
    s.villa(8.8, 4.5, 2.86, 1.65, -.24)
    s.villa(-8.9, 7.47, 2.3, 1.36, .17)
    for x, y, h, lean in ((-3.3, 4.4, 3.7, -.6), (-2.2, 6.0, 4.4, .5), (.35, 5.2, 3.9, -.45), (1.4, 4.4, 3.4, .55),
                          (4.3, 3.4, 4.1, .7), (-4.9, 2.9, 4.2, -.7), (5.9, 1.4, 4.4, .7), (-5.8, -.4, 4.0, -.6), (-7.6, 4.2, 4.6, .8)):
        s.palm(x, y, .01, h, lean, h*1.77)
        s.grasses((x, y, .04), .62, 21)
        s.shrub(x+.4, y+.3, .02, .42)
    for x, y in ((-5.4, 2.35), (-6.05, 2.98), (-6.25, 1.83), (-8.4, -1.1)):
        outcrop = s.ball("Rounded beach outcrop", (x, y, .31), (1.35, 1.14, .92), s.stone, n=24)
        outcrop.rotation_euler = (.14, .37, y)
    pressed = s.mat("Worn compacted ground", (.54, .398, .236), .92)
    s.texture(pressed, ((.365, .249, .125), (.675, .54, .345)), 8.9, .23)
    s.lathe("Level council gathering place", (0, 0, -.037), [(0, .105), (3.1, .095), (3.37, .027), (3.6, -.04)], pressed, n=96)
    for j in range(54):
        r = 4+s.rng.uniform(0, 3.9)
        s.grasses((r*cos(j*2.4), r*sin(j*2.4), .012), .29, 4)
    table_setting(s)
    height = relief()

    seats = ((-1.93, -.20, "#efe6cf", "#e2d5b4", "#b9794d", "#342a24", "#5b4632"),
             (-1.40, 1.42, "#536a62", "#d4c5a3", "#c68664", "#7a4a26", "#a56f3d"),
             (-.36, 1.96, "#8fb0a6", "#b8a480", "#8a4e35", "#1d1512", "#3c2c24"),
             (.86, 1.80, "#4c6d8c", "#a99c83", "#d2a27e", "#8f8a80", "#c3beb2"),
             (1.94, .68, "#8f5657", "#363e4f", "#b37954", "#2a1d17", "#57402f"))
    actors, chairs = [], []
    for i, (x, y, jacket, slacks, skin, dark, light) in enumerate(seats):
        heading = atan2(.03-y, -x)
        chairs.append(chair(s, (x, y, .058), heading))
        actor = guest((x, y, -.355), heading=heading, outfit="business", skin=skin, shirt=jacket, trousers=slacks,
                      hair=dark, beard=i in (0, 3), smile=i in (0, 1, 4))
        combed_hair(actor.head, dark, light)
        actors.append((actor, Vector((x, y, -.355)), heading, eyelids(actor.head, tuple(c*.80 for c in linear(skin)[:3]))))
    winner, home, facing, _ = actors[0]
    cap = captains_cap()
    gold, wave_gold = pennant("Winning gold flag", (.93, .42, .010), 1.15)
    rivals = []
    for k, (x, y, color) in enumerate(((-.05, .02, (.10, .22, .15)), (.10, -.03, (.12, .30, .55)), (.23, .06, (.45, .06, .08)), (-.10, -.12, (.28, .12, .42)))):
        flag, flutter = pennant("Rival flag", color, .62)
        flag.location = RELIEF+Vector((x, y, height(x, y)-.006))
        rivals.append((flag, flutter, .432+.022*k, (.9, 2.1, -.5, 3.6)[k]))
    glass = tumbler(s, (0, 0, 0))
    for x, y in ((-.90, .82), (-.22, 1.16), (.92, .86)):
        tumbler(s, (x, y, TOP))
    s.camera.data.dof.aperture_fstop = 9.

    def clap(actor, t, strength, phase):
        body = actor.root.matrix_world
        gap = .032+.105*abs(sin(t*8.2+phase))
        lift = .05*strength
        for side in (-1, 1):
            rest = body @ Vector((.40, side*.17, TOP+.355+.045))
            meet = body @ Vector((.34, side*gap, 1.26+lift))
            reach(actor, side, rest.lerp(meet, strength), (-.2, side*.8, -.8))
            point_fingers(actor, side, (body @ Vector((.60, side*.10, TOP+.365))).lerp(body @ Vector((.47, side*.012, 1.42+lift)), strength),
                          side*pi/2*strength)

    def pose(q):
        t = 14*q
        s.animate(q)
        rise = ease(.13, .25, q)
        turn = ease(.44, .54, q)
        lean = .10*pulse(.0, .03, .10, .16, q)+.50*pulse(.27, .345, .40, .47, q)+.32*pulse(.12, .17, .19, .25, q)
        spring = .035*abs(sin(t*4.4))*pulse(.55, .60, .94, 1.05, q)
        yaw = facing-1.22*turn
        bend = 1-rise
        # Fold at the hips and keep the soles on the ground while he rises and leans.
        stance = home.lerp(Vector((-1.58, -.17, 0)), rise)+Vector((-.22*turn, -.34*turn, 0))
        stance.z = .060-.411*(1-cos(1.50*bend))+.857*(1-cos(lean))+spring
        winner.root.location = stance-Vector((cos(yaw), sin(yaw), 0))*.857*sin(lean)
        winner.root.rotation_euler = (0, lean-.05*turn, yaw)
        pushed = ease(.135, .205, q)
        chairs[0].location = home+Vector((-.44*pushed, .12*pushed, .413))
        chairs[0].rotation_euler.z = facing+.22*pushed
        winner.pose(legs=(1.52*bend+.05*rise+lean, 1.49*bend-.05*rise+lean), knees=(1.50*bend+3*spring, 1.52*bend+3*spring))
        bpy.context.view_layer.update()
        body = winner.root.matrix_world

        # The flag rides in his right hand until it stands on the relief.
        resting = home+Vector((.53, -.17, TOP+.355+.01))
        aloft = PLANTED+Vector((-.13, -.05, .30))
        tip = resting.lerp(aloft, ease(.17, .28, q)).lerp(PLANTED, ease(.29, .355, q))
        tip.z += .02*sin(t*5)*pulse(.0, .03, .12, .16, q)
        gold.location = tip
        held = 1-ease(.385, .43, q)
        gold.rotation_euler = (.10*sin(t*2)*(q < .28), -.12*(1-ease(.29, .35, q))+.16*exp(-max(0., t-5.0)*2.2)*sin((t-5.0)*13)*(t > 5.0), 0)
        wave_gold(t)
        grip = tip+Vector((-.085, -.02, .245))

        victory = ease(.50, .575, q)
        beat = .045*sin(t*8.8)
        right_up = body @ Vector((.10, -.33, 1.80+beat))
        left_up = body @ Vector((.10, .33, 1.80-beat))
        hip = body @ Vector((.16, -.27, 1.02))
        head = winner.head.matrix_world
        brim = head @ Vector((.10, -.135, .135))
        grab = pulse(.645, .685, .695, .735, q)
        right = grip.lerp(hip, 1-held).lerp(right_up, victory).lerp(brim, grab)
        throw = .735
        catch = .790
        right.z += .07*pulse(.72, .737, .745, .78, q)-.05*pulse(.782, .792, .80, .83, q)
        reach(winner, -1, right, (-.25, -.9, -.35))
        point_fingers(winner, -1, (tip+Vector((.03, 0, .235))).lerp(right+Vector((.02, 0, .3)), ease(.44, .52, q)).lerp(head @ Vector((.03, -.03, .16)), grab))
        table_hand = body @ Vector((.36, .22, 1.13))
        left = table_hand.lerp(Vector((-1.36, .22, TOP+.075)), pulse(.12, .17, .40, .46, q)).lerp(left_up, victory)
        reach(winner, 1, left, (-.25, .9, -.35))
        point_fingers(winner, 1, left+Vector((.14*(1-victory), 0, -.02+.3*victory)))

        bpy.context.view_layer.update()
        worn = winner.head.matrix_world @ Matrix.Translation((-.004, 0, .092)) @ Matrix.Rotation(-.08, 4, "Y")
        palm = winner.right_hand.matrix_world @ Vector((.012, 0, -.095))
        carried = Matrix.Translation(palm+Vector((.02, .0, .02))) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(.35*sin(t*8.8), 4, "X") @ Matrix.Translation((-.05, .10, -.02))
        if q < .69:
            cap.matrix_world = worn
        else:
            blend = ease(.69, .705, q)
            spot = worn.translation.lerp(carried.translation, blend)
            turn_q = worn.to_quaternion().slerp(carried.to_quaternion(), blend)
            matrix = Matrix.Translation(spot) @ turn_q.to_matrix().to_4x4()
            if throw < q < catch:
                u = (q-throw)/(catch-throw)
                matrix = Matrix.Translation((0, 0, 1.9*u*(1-u))) @ matrix @ Matrix.Rotation(tau*u, 4, "Y")
            cap.matrix_world = matrix
        aim_head(winner, RELIEF+Vector((-.1, 0, .1)), pulse(.12, .2, .43, .49, q), (.55*sin(t*.9)*(q < .15), .02))
        if turn:
            aim_head(winner, cap.matrix_world.translation, pulse(.735, .75, .785, .81, q)*.85, (.30*sin(t*1.7)*turn, .16*victory))

        for flag, flutter, fall, direction in rivals:
            drop = min(1., max(0., (q-fall)/.022))**2
            bounce = .13*abs(sin((q-fall-.022)*230))*exp(-(q-fall-.022)*75) if q > fall+.022 else 0
            flag.rotation_euler = (0, 1.42*drop-bounce, direction)
            flutter(t*(1-drop))

        applause = ease(.46, .54, q)
        for i, (actor, _, heading, blink) in enumerate(actors):
            blink(max(pulse(a, a+.007, a+.010, a+.018, q) for a in (.06+.013*i, .24+.02*i, .43-.01*i, .61+.017*i, .83-.012*i)))
            if not i:
                continue
            actor.root.rotation_euler = (0, .05+.05*pulse(.26, .34, .43, .5, q)+.012*sin(t*1.5+i)+.02*applause*sin(t*4.1+i), heading)
            actor.pose(legs=(1.55, 1.58), knees=(1.50, 1.54))
            bpy.context.view_layer.update()
            focus = winner.head.matrix_world.translation.lerp(PLANTED, pulse(.25, .31, .47, .53, q))
            aim_head(actor, focus, .88-.35*(i == 3)*pulse(.47, .53, .70, .78, q), (0, -.1))
            actor.head.rotation_euler.x = .05*sin(t*2.3+i)
            strength = applause
            if i == 3:
                strength = ease(.76, .84, q)
            clap(actor, t, strength if i != 4 else 0., i*1.3)
            body = actor.root.matrix_world
            if i == 3:
                # A bad loser: he hides his face before joining in.
                sorrow = pulse(.46, .52, .72, .79, q)
                if sorrow:
                    brow = actor.head.matrix_world @ Vector((.165, -.055, -.055))
                    rest = body @ Vector((.40, -.17, TOP+.40))
                    clapping = body @ Vector((.34, -.08, 1.26))
                    reach(actor, -1, rest.lerp(clapping, strength).lerp(brow, sorrow), (.3, -.6, -1))
                    point_fingers(actor, -1, (body @ Vector((.60, -.10, TOP+.365))).lerp(actor.head.matrix_world @ Vector((.135, -.005, .10)), sorrow), -pi/2*sorrow)
                    actor.head.rotation_euler = Vector(actor.head.rotation_euler).lerp(Vector((.07*sin(t*5), .42, .05)), sorrow)
            if i == 4:
                toast = ease(.50, .60, q)
                low = body @ Vector((.47, -.20, TOP+.355))
                high = body @ Vector((.36, -.27, 1.60+.03*sin(t*5)))
                cup = low.lerp(high, toast)
                glass.location = cup
                glass.rotation_euler = (.10*sin(t*5)*toast, 0, 0)
                side_grip = cup+body.to_quaternion() @ Vector((-.085, -.030, .035))
                reach(actor, -1, side_grip, (-.2, -.8, -.8))
                point_fingers(actor, -1, cup+Vector((0, 0, .050)), pi/2)
        travel = ease(0, 1, q)
        up = ease(.46, .62, q)
        s.camera.data.lens = 36.5
        s.frame((-.05-1.75*travel, -4.75+.55*travel, 1.72-.12*travel+.10*up),
                (-.22-.50*travel, .25, .93+.46*up), (-1.1, .1, 1.05))

    return pose
