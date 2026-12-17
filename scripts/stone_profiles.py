"""Carved stone cross sections shared by the map and cinema models."""

import math
from itertools import pairwise


def interpolate_section(rows, at):
    """Interpolate successive cross sections with continuous tangents."""
    for i, (left, right) in enumerate(pairwise(rows)):
        if at <= right[0] or i == len(rows)-2:
            t = max(0, min(1, (at-left[0])/(right[0]-left[0])))
            before = rows[max(0,i-1)]
            after = rows[min(len(rows)-1,i+2)]
            return tuple(
                b + .5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*b-a-3*c+d)))
                for a,b,c,d in zip(before[1:],left[1:],right[1:],after[1:],strict=True)
            )
    raise ValueError("A profile needs two sections")


def sculpt_moai(index: int) -> list[list[tuple[float, float, float]]]:
    """Return the horizontal rings of one of the four volcanic tuff figures."""
    profile = [
        # Height, front, back, half-width.
        (0, 1.88, -1.62, 2.54), (.4, 1.91, -1.65, 2.63),
        (1.3, 2.01, -1.71, 2.44), (3.62, 1.68, -1.72, 2.61),
        (4.79, 1.74, -1.62, 2.79), (5.45, 1.41, -1.60, 2.28),
        (6.0, 1.09, -1.57, 1.42), (6.48, 2.01, -1.61, 1.47),
        (7.05, 1.92, -1.64, 1.65), (8.08, 1.55, -1.70, 1.65),
        (9.27, 1.25, -1.86, 1.77), (10.72, 1.15, -1.92, 1.98),
        (11.62, 1.85, -1.92, 2.0), (12.77, 1.63, -1.89, 1.89),
        (13.72, 1.39, -1.81, 1.78), (14.12, 1.04, -1.56, 1.52),
        (14.23, .78, -1.31, 1.19),
    ]

    def ridge(u: float, v: float, width: float, height: float) -> float:
        return math.exp(-((u/width)**2+(v/height)**2))

    rings = []
    heights = sorted({14.23*j/304 for j in range(305)}|{row[0] for row in profile})
    for z in heights:
        front, back, width = interpolate_section(profile, z)
        ring = []
        for i in range(236):
            a = i*math.tau/236
            c, s = math.cos(a), math.sin(a)
            xx = (front if c >= 0 else -back)*math.copysign(abs(c)**.61,c)
            yy = width*math.copysign(abs(s)**.91,s)
            u = abs(yy)
            if c > 0:
                # Plane of the brow, recessed eyes, long nose and pursed lips.
                brow_height = 11.11-.23*u-.077*u*u+.071*math.sin(2*yy+index)
                brows = .79*ridge(u-.91,z-brow_height,1.06,.49)
                hollow = -.45*ridge(u-.96,z-10.27,.71,.52)
                hollow += .17*ridge(u-.89,z-10.22,.51,.204)
                hollow -= .089*ridge(u-.89,z-10.10,.56,.074)
                cheek = .28*ridge(u-1.10,z-9.49,.55,.66)
                nose_width = (.401,.336,.40,.374)[index]
                tip = (8.65,8.46,8.79,8.62)[index]
                nose = (1.04*ridge(yy,z-9.62,nose_width,1.76)
                        + .81*ridge(yy,z-tip,.51,.433))
                alae = .39*ridge(u-.428,z-8.62,.205,.22)-.18*ridge(u-.33,z-8.39,.13,.11)
                lip_height = 7.51-(.09,.165,.051,.129)[index]*u*u+.04*math.cos(yy*3.8)
                lips = (.36*ridge(yy,z-lip_height-.17,1.02,.155)
                        -.29*ridge(yy,z-lip_height,1.07,.074)
                        +.32*ridge(yy,z-lip_height+.17,.84,.143))
                chin = .37*ridge(yy,z-6.78,1.25,.37)
                shoulder = .31*ridge(u-1.69,z-4.89,.71,.67)
                shoulder += .21*ridge(u-1.04,z-4.16+.07*u*u,.99,.42)
                shoulder -= .089*ridge(u-.94,z-4.89-.29*u,1.11,.158)
                arm = .51*ridge(u-2.20,z-3.39,.39,1.91)-.22*ridge(u-1.81,z-3.26,.157,1.43)
                hand = .34*ridge(u-1.29,z-1.41,1.05,.34)
                fingers = sum(.12*ridge(u-1.02,z-height-.096*u,.84,.053)
                              for height in (1.11,1.24,1.37,1.50))
                ribs = sum(.049*ridge(u-1.12,z-h-.22*u,.71,.135) for h in (3.02,3.39,3.81))
                waist = -.112*ridge(u,z-.79,2.3,.12)
                xx += (ribs+waist+brows+hollow+cheek+nose+alae+lips+chin+shoulder+arm+hand+fingers)*min(1,c*4)
            # Long ear ridges emerge from the stone behind the cheek plane.
            ear_envelope = ridge(xx+.12,z-9.67,.55,1.82)
            yy += math.copysign(.53*ear_envelope-.32*ridge(xx+.19,z-9.87,.19,1.36)+.29*ridge(xx+.34,z-8.12,.34,.44), s)
            dent = .013*math.sin(xx*8.1+z*2.9+index)*math.cos(yy*6.6-z*3.4)
            tool = .024*math.sin(a*7+z*1.32+index)+.008*math.sin(a*13-z*4.42)
            cap = .066*min(1,max(0,(z-12.9)))*math.sin(a*5.0+index*.63)
            erosion = .026*math.sin(a*9+z*.57+index)*math.sin(a*7-z*.81)
            score = -.058*math.exp(-42*abs(math.sin(a*2+.18*math.cos(z*1.9)+.14*z+index)))
            relief = tool+dent+erosion+score
            # The brow sweeps back into a flatter crown on the rear pair.
            slope = (.117,.065,.033,.022)[index]
            height = z*.88 if z <= 6 else 5.28+(z-6)*8.95/8.23
            height += max(0., min(1., (z-7.1)/4.4))*xx*slope
            ring.append((xx+relief*c-.012*z, yy+relief*s, height+cap))
        rings.append(ring)
    return rings
