"""Articulated resort guests for the film inserts."""

from dataclasses import dataclass
from math import cos, sin, tau

import bpy
from landmark_render import MATERIALS, Model, material, sphere
from mathutils import Matrix, Vector

Angles = tuple[float, float, float]
Pair = tuple[float, float]


@dataclass
class Guest:
    root: bpy.types.Object
    head: bpy.types.Object
    left_arm: bpy.types.Object
    right_arm: bpy.types.Object
    left_elbow: bpy.types.Object
    right_elbow: bpy.types.Object
    left_leg: bpy.types.Object
    right_leg: bpy.types.Object
    left_knee: bpy.types.Object
    right_knee: bpy.types.Object
    left_hand: bpy.types.Object
    right_hand: bpy.types.Object

    def pose(
        self, *, head: Pair = (0, 0),
        left: Angles = (.03, .09, .10), right: Angles = (-.03, .09, .10),
        legs: Pair = (0, 0), knees: Pair = (0, 0),
    ) -> None:
        """Set local head, shoulder, elbow, hip, and knee rotations in radians."""
        yaw, pitch = head
        self.head.rotation_euler = (0, -pitch, yaw)
        for sign, arm, elbow, angles in (
            (1, self.left_arm, self.left_elbow, left), (-1, self.right_arm, self.right_elbow, right),
        ):
            swing, spread, bend = angles
            arm.rotation_euler = (sign*spread, -swing, 0)
            elbow.rotation_euler = (0, -bend, 0)
        self.left_leg.rotation_euler.y = -legs[0]
        self.right_leg.rotation_euler.y = -legs[1]
        self.left_knee.rotation_euler.y = knees[0]
        self.right_knee.rotation_euler.y = knees[1]


def finish(label, color, rough=.71):
    key = f"guest-{label}-{color.lstrip('#')}"
    if key not in MATERIALS:
        material(key, color, rough=rough, vary=.051, grain=44)
        tree = MATERIALS[key].node_tree
        assert tree is not None
        for bump in (node for node in tree.nodes if node.type == "BUMP"):
            bump.inputs["Strength"].default_value = .21
            bump.inputs["Distance"].default_value = .0013 if label == "skin" else .0024
    return key


def joint(name, parent, position):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = position
    return obj


def attach(model, parent):
    for obj in model.finish({}).values():
        obj.parent = parent


def ellipsoid(model, paint, center, axes, tilt=0):
    frame = Matrix.Translation(center) @ Matrix.Rotation(tilt, 4, "Y")
    sphere(model, paint, (0,0,0), axes, frame)


def section(model, paint, rings, sides=32):
    model.loft(paint, [[(x + rx*cos(a), y + ry*sin(a), z)
                       for a in (tau*i/sides for i in range(sides))]
                      for z,x,y,rx,ry in rings])


def rod(model, paint, start, end, radius, tip, sides=12):
    axis = Vector(end)-Vector(start)
    frame = Matrix.Translation(start) @ axis.to_track_quat("Z","Y").to_matrix().to_4x4()
    model.frustum(paint, (0,0), 0, axis.length, radius, tip, sides, frame)


def bust(palette, outfit, beard, hat, smile=False):
    skin, hair, brows, lips, white, iris, black = (
        palette[key] for key in ("skin","hair","brows","lips","white","iris","black")
    )
    model = Model()
    section(model, skin, (
        (-.098,.025,0,.053,.057),(-.080,.023,0,.078,.073),(-.044,.014,0,.098,.085),
        (.006,.010,0,.111,.097),(.057,.007,0,.105,.106),(.107,.004,0,.105,.100),
        (.143,-.010,0,.083,.085),(.164,-.014,0,.033,.041),
    ))
    for side in (-1,1):
        y = side*.094
        ellipsoid(model, skin, (-.012,y,.012), (.024,.017,.034), -.28)
        ellipsoid(model, lips, (.004,side*.104,.011), (.009,.006,.018), -.4)
        ellipsoid(model, skin, (.073,side*.046,-.017), (.047,.045,.038))
        y = side*.044
        ellipsoid(model, brows, (.098,y,.042), (.016,.033,.019))
        ellipsoid(model, white, (.107,y,.042), (.014,.024,.0125))
        ellipsoid(model, iris, (.121,y,.042), (.004,.0105,.0109))
        ellipsoid(model, black, (.124,y,.043), (.003,.006,.0068))
        ellipsoid(model, white, (.127,y-.002,.047), (.002,.0025,.0025))
        if smile:
            ellipsoid(model, skin, (.114,y,.027), (.012,.027,.009))
            ellipsoid(model, hair, (.116,y,.053), (.009,.025,.003))
        rod(model, hair, (.108,side*.024,.073),(.095,side*.066,.079),.0062,.004)
    ellipsoid(model, skin, (.111,0,.020), (.028,.016,.039), -.46)
    ellipsoid(model, skin, (.134,0,.002), (.021,.021,.015))
    for side in (-1,1):
        ellipsoid(model, lips, (.131,side*.013,-.007), (.009,.008,.004))
    if smile:
        for i in range(-8,9):
            t = i/8
            corner = t*t
            center = (.118-.006*corner,.039*t,-.044+.013*corner)
            ellipsoid(model, lips, center, (.009,.006,.011-.006*corner))
            if abs(i)<8:
                ellipsoid(model, white, (center[0]+.007,center[1],center[2]),
                          (.004,.005,.005*(1-corner)))
    else:
        ellipsoid(model, lips, (.102,0,-.045), (.014,.042,.010))
        ellipsoid(model, skin, (.113,0,-.052), (.014,.034,.008))
    ellipsoid(model, skin, (.083,0,-.073), (.036,.061,.017))
    if beard:
        ellipsoid(model, hair, (.053,0,-.077), (.068,.078,.035))
        for side in (-1,1):
            ellipsoid(model, hair, (.076,side*.050,-.049),(.042,.030,.029),-.32)
            ellipsoid(model, hair, (.113,side*.020,-.029),(.014,.025,.006),-.20)

    scalp, faces = [], []
    sides = 72
    for row in range(16):
        for index in range(sides):
            angle = index*tau/sides
            front = max(0,cos(angle))
            hairline = 1.81-.67*front+.095*sin(angle*5)**2
            phi = .013+(hairline-.013)*row/15
            ridge = 1+.012*cos(angle*23+phi*.95)+.009*sin(angle*39-phi*2)
            scalp.append((-.011+.158*sin(phi)*cos(angle)*ridge,
                          .120*sin(phi)*sin(angle)*ridge, .044+.137*cos(phi)))
            if row:
                a = (row-1)*sides+index
                b = (row-1)*sides+(index+1)%sides
                faces.append((a,b,b+sides,a+sides))
    faces.append(tuple(reversed(range(sides))))
    model.solid(hair, scalp, faces, smooth=True)
    if hat or outfit == "explorer":
        section(model, palette["hat"], ((.119,-.009,0,.184,.167),(.139,-.006,0,.181,.166),
                                        (.144,-.007,0,.118,.108),(.194,-.011,0,.089,.088)), 48)
        section(model, palette["trim"], ((.143,-.006,0,.120,.109),(.157,-.007,0,.117,.105)))
    return model


def guest(
    position: tuple[float,float,float], *, heading: float = 0.0, scale: float = 1.0,
    outfit: str = "tourist", skin: str = "#c78359", shirt: str = "#63a9a6",
    trousers: str = "#ddd0aa", hair: str = "#4a3026", beard: bool = False, hat: bool = False, smile: bool = False,
) -> Guest:
    """Create a guest facing local +X, with the object origin between their feet."""
    business = outfit == "business"
    short = outfit in {"beach","explorer","tourist"}
    palette = {
        "skin": finish("skin",skin,.64), "hair": finish("hair",hair,.68),
        "brows": finish("socket","#aa6e53"), "lips": finish("lips","#8c4d41"),
        "white": finish("white","#fff2dd",.36), "iris": finish("iris","#547264",.32),
        "black": finish("leather","#28271f",.46), "shirt": finish("cloth",shirt,.73),
        "trousers": finish("cloth",trousers,.74), "trim": finish("trim","#d4b481"),
        "hat": finish("straw","#ca984d"),
    }
    trim = palette["trim"]
    fabric = palette["shirt"]
    pants = palette["trousers"]
    leather = palette["black"]
    flesh = palette["skin"]
    root = joint("Resort guest",None,position)
    root.rotation_euler.z = heading
    root.scale = (scale,)*3
    head = joint("Head",root,(.011,0,1.60))
    attach(bust(palette,outfit,beard,hat,smile),head)
    torso = Model()
    section(torso, fabric, ((.90,-.022,0,.077,.157),(.972,-.016,0,.100,.166),
                           (1.10,-.015,0,.105,.156),(1.23,-.014,0,.120,.181),
                           (1.38,-.015,0,.108,.215),(1.45,-.014,0,.087,.16),
                           (1.474,-.011,0,.047,.09)))
    section(torso, flesh, ((1.425,-.013,0,.058,.065),(1.487,.005,0,.050,.057),(1.548,.013,0,.052,.055)))
    section(torso, pants, ((.795,-.025,0,.095,.132),(.910,-.022,0,.107,.154),
                          (.991,-.015,0,.096,.160)))
    section(torso, leather if business else trim, ((.921,-.015,0,.110,.163),(.953,-.015,0,.113,.165)))
    torso.box(trim,(.095,-.026,.925),(.112,.025,.955))
    if business:
        collar = finish("collar","#eee7cf")
        tie = finish("tie","#a84b38")
        torso.solid(collar,[(.082,-.071,1.462),(.114,-.068,1.33),(.128,0,1.235),
                            (.114,.068,1.33),(.082,.071,1.462)],[(0,1,2,3,4)])
        torso.solid(tie,[(.12,0,1.431),(.132,-.023,1.291),(.133,0,1.193),(.132,.025,1.286)],[(0,1,2,3)])
        for side in (-1,1):
            torso.solid(fabric,[(.079,side*.090,1.458),(.122,side*.108,1.34),
                                (.129,side*.033,1.23),(.113,side*.049,1.39)],[(0,1,2,3)])
    else:
        for side in (-1,1):
            torso.solid(trim,[(.084,side*.067,1.452),(.097,side*.105,1.417),
                              (.106,side*.039,1.363),(.101,side*.014,1.439)],[(0,1,2,3)])
        if outfit != "veranda":
            torso.box(trim,(.103,-.119,1.23),(.111,-.063,1.283))
    attach(torso,root)

    arms,elbows,legs,lower_legs,hands = [],[],[],[],[]
    for side,name in ((1,"Left"),(-1,"Right")):
        arm = joint(f"{name} shoulder",root,(-.012,side*.194,1.394))
        elbow = joint(f"{name} elbow",arm,(.004,0,-.264))
        hand = joint(f"{name} wrist",elbow,(.007,0,-.234))
        leg = joint(f"{name} hip",root,(-.019,side*.082,.857))
        knee = joint(f"{name} knee",leg,(.012,0,-.411))
        m = Model()
        sleeve = -.255 if business else -.123
        section(m, fabric, ((sleeve,0,0,.054,.054),(-.064,0,0,.061,.061),
                           (.012,0,0,.069,.067),(.054,0,-side*.015,.037,.050)))
        if not business:
            section(m,flesh,((-.275,.005,0,.042,.043),(-.185,0,0,.044,.045),
                             (-.104,0,0,.051,.050)))
        attach(m,arm)
        m = Model()
        if business:
            section(m,fabric,((-.203,.008,0,.036,.035),(-.112,.003,0,.042,.040),
                              (.028,0,0,.050,.048)))
            section(m,finish("collar","#eee7cf"),((-.222,.008,0,.036,.036),(-.201,.008,0,.038,.037)))
        else:
            section(m,flesh,((-.234,.008,0,.028,.031),(-.112,.003,0,.041,.035),
                             (-.040,0,0,.048,.041),(.034,0,0,.043,.043)))
        attach(m,elbow)
        m = Model()
        ellipsoid(m,flesh,(.005,0,-.030),(.025,.037,.046),.17)
        for index in range(4):
            y = (index-1.5)*.015
            end = -.105+.009*(abs(index-1.4))
            rod(m,flesh,(.008,y,-.044),(.014,y,end),.010,.007)
            ellipsoid(m,flesh,(.014,y,end),(.007,.007,.010))
        rod(m,flesh,(.009,-side*.025,-.026),(.027,-side*.044,-.060),.012,.008)
        attach(m,hand)
        m = Model()
        if short:
            section(m,flesh,((-.428,.012,0,.057,.058),(-.249,.012,0,.067,.066)))
        # Long trousers taper inside the lower leg so the knee shows no step.
        section(m,pants,(*(((-.275,.011,0,.063,.063),) if short else ((-.450,.012,0,.047,.047),(-.415,.011,0,.0595,.059))),
                         (-.187,.006,0,.074,.072),(-.025,-.008,0,.091,.081),(.073,-.003,0,.085,.084)))
        attach(m,leg)
        m = Model()
        section(m,flesh if short else pants,((-.346,-.013,0,.044,.045),(-.255,-.017,0,.051,.048),
                                             (-.104,-.010,0,.064,.059),(.026,0,0,.058,.059)))
        section(m,leather,((-.441,.041,0,.097,.052),(-.414,.039,0,.104,.055),
                           (-.368,.024,0,.084,.052),(-.327,-.009,0,.050,.047)))
        if outfit != "beach":
            rod(m,trim,(.049,-.033,-.367),(.060,.029,-.367),.005,.005,6)
        ellipsoid(m,flesh if short else pants,(.004,0,-.004),(.054,.056,.048))
        attach(m,knee)
        arms.append(arm)
        elbows.append(elbow)
        legs.append(leg)
        lower_legs.append(knee)
        hands.append(hand)
    actor = Guest(root,head,*arms,*elbows,*legs,*lower_legs,*hands)
    actor.pose()
    return actor
