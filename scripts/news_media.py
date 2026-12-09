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
    33: "piranhas", 47: "stink", 48: "ratten",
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


def headlines(english: bool) -> list[str]:
    title, *categories = (("Island Dispatch", "Situation update", "Report from the bay", "News from the pier")
                          if english else ("Inselrundschau", "Lagebericht", "Meldung aus der Bucht", "Nachrichten vom Kai"))
    messages = [f"{category} {i + 1:02d}.*" for i in range(90) for category in categories]
    landmarks = {
        0: ("Moai-Statuen", "Moai statues"),
        9: ("Stonehenge", "Stonehenge"),
        12: ("Eiffelturm", "Eiffel Tower"),
        15: ("Freiheitsstatue", "Statue of Liberty"),
        18: ("Schiefer Turm", "Leaning Tower"),
        50: ("Sphinx", "Sphinx"),
        53: ("Pyramide", "Pyramid"),
        56: ("Brandenburger Tor", "Brandenburg Gate"),
        59: ("Big Ben", "Big Ben"),
    }
    for index, (german_name, english_name) in landmarks.items():
        name = english_name if english else german_name
        notices = (
            (f"{name} is coming up for auction.", f"Auction now open for {name}.",
             f"&1 placed the winning bid for {name}.")
            if english else
            (f"Versteigerung angekündigt: {name}.", f"Die Auktion beginnt. Angebot: {name}.",
             f"&1 erhält den Zuschlag für {name}.")
        )
        if english and index == 0:
            notices = ("The Moai statues are coming up for auction.", *notices[1:])
        messages[index * 3:index * 3 + 9] = [f"{notice}*" for notice in notices for _ in range(3)]
    incidents = {
        21: ("Ferienanlage steht zum Verkauf.", "Resort offered for sale."),
        22: ("Ferienbetrieb vor der Übernahme.", "Resort faces a takeover."),
        25: ("Die Hotelleitung steht in der Kritik.", "Resort management faces criticism."),
        28: ("Verdächtige Person hat die Insel verlassen.", "Suspect has left the island."),
        29: ("Anschlag auf eine Ferienanlage vereitelt.", "Resort security has foiled an attack."),
        30: ("Bestechung auf der Baustelle aufgedeckt.", "Construction bribery uncovered."),
        31: ("Ermittlungen gegen die Hotelleitung.", "Resort management faces an investigation."),
        33: ("Badebetrieb nach einem Unfall unterbrochen.", "Pool closed after an accident."),
        41: ("Die Ferienanlage hat einen neuen Eigentümer.", "Resort changes hands."),
        42: ("Die Übernahme des Ferienbetriebs ist abgeschlossen.", "Resort takeover completed."),
        47: ("Starker Geruch stört den Hotelbetrieb.", "A foul smell disrupts the resort."),
        62: ("Die belästigenden Gerüche sind beseitigt.", "Resort cleanup clears the air."),
        65: ("Die Inselstraße ist wieder frei.", "Coastal road reopens."),
        85: ("Gesucht wird ein Sponsor für Miss Holiday.", "Miss Holiday seeks a sponsor."),
        86: ("Der Strandwettbewerb hat einen Sponsor.", "Beach contest finds a sponsor."),
        89: ("Miss Holiday beginnt am Strand.", "Miss Holiday opens at the beach."),
    }
    for index, (german, translated) in incidents.items():
        messages[index * 3:index * 3 + 3] = [f"{translated if english else german}*"] * 3
    return [title, *messages]
