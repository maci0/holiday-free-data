"""Native news selectors point at the replacement photos, clips, and speech."""

PHOTOS = """
osterv oster ostern sapiranh hai oelpest erdbeben surfwm tennis
stonev stone stonen eifelv eifel eifeln freiv frei frein schiefv schief schiefn
spverk spplei explos arbfaul rufdoof strkaput sapiranh sageldwe sabomb
sabau saruf sahai poolunf sabausz sarufgw sageldwe surfwm oelpest erdbeben
tennis spverk spplei sturm sturm geld urlauber stink saratte scflugab
sphinxv sphinx sphinxn pyramiv pyrami pyramin brandenv branden brandenn
bigbenv bigben bigbenn sastink saratte saoelauf sastrass scflugab
nhvilla1 nhvilla nhhotel1 nhhotel2 nhhotel3 nhhotel4 nhclub1 nhclub2
nhbigsto nhgourme nhzoo nhwasser nhflug1 nhflug2 nhflug3 nhflug4 nhhafen1
nhhafen2 msbikini msbikini surfwm tennis msbikini
""".split()

VIDEOS = {
    4: "haitauch", 22: "pleite", 23: "spreng", 24: "saufbier", 25: "tuschel",
    27: "piranhas", 29: "spreng", 30: "saufbier", 31: "tuschel", 32: "haitauch",
    33: "piranhas", 47: "stink", 48: "ratten", 49: "oel",
    62: "stink", 63: "ratten", 64: "oel", 87: "surfwm", 88: "tennis", 89: "miss",
}

SPEECH = """
osterv oster ostern - haie oelpest erdbeben surfwm tennis
stonev stone stonen eifelv eifel eifeln freiv frei frein schiefv schief schiefn
spverk spplei explos arbfaul rufdoof strkaput piranisz sageldwe sabombsz
sabausz sarufsz sahaitau poolunf - - - surfver oelvor erdvor
tennisve spverk2 nachlas sturm sturmvor geld urlauber stink ratte rutsch
sphinxv sphinx sphinxn pyramidv pyramid pyramidn brandenv branden brandenn
bigbenv bigben bigbenn stinknic sabent schmier strass flugab
""".split() + [f"neugeb{i}" for i in range(1, 19)] + [
    "mshovor", "mshonach", "surfstat", "tennstat", "mshostat",
]

NEWS_MEDIA: dict[str, list[str]] = {
    "FILENAME": [name + ".bmp" for name in PHOTOS],
    "FILMNAME": [VIDEOS[i] + ".avi" if i in VIDEOS else "kein" for i in range(90)],
    "SOUNNAME": [name + ".wav" if name != "-" else "kein" for name in SPEECH],
}
