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
    33: "piranhas", 38: "oel", 47: "stink", 48: "ratten",
    62: "stink", 63: "ratten", 87: "surfwm", 88: "tennis", 89: "miss",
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


BUILDING_NEWS_KINDS = (17, 18, 38, 39, 55, 56, 66, 67, 68, 62, 69, 70, 44, 46, 48, 50, 100, 104)


# Auction settlement pairs each announcement with a construction kind.
AUCTION_LANDMARKS = {
    29: (0, "Moai-Statuen", "Moai statues"),
    30: (9, "Stonehenge", "Stonehenge"),
    60: (12, "Eiffelturm", "Eiffel Tower"),
    35: (15, "Freiheitsstatue", "Statue of Liberty"),
    37: (18, "Schiefer Turm", "Leaning Tower"),
    108: (50, "Sphinx", "Sphinx"),
    125: (53, "Pyramide", "Pyramid"),
    126: (56, "Brandenburger Tor", "Brandenburg Gate"),
    110: (59, "Big Ben", "Big Ben"),
}


def headlines(english: bool, building_names: list[str]) -> list[str]:
    title = "Island Dispatch" if english else "Inselrundschau"
    messages = [""] * 270
    for index, german_name, english_name in AUCTION_LANDMARKS.values():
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
        3: ("Warnung vor Piranhas in der Lagune.", "Piranhas reported in the lagoon."),
        4: ("Haie vor dem Badestrand gesichtet.", "Sharks sighted off the bathing beach."),
        5: ("Öl ist in die Bucht gelangt.", "Oil has spilled into the bay."),
        6: ("Auf der Insel wurde ein Erdbeben gemeldet.", "An earthquake has struck the island."),
        7: ("Die Surfmeisterschaft sucht einen Sponsor.", "The surfing championship seeks a sponsor."),
        8: ("Für das Tennisturnier wird ein Sponsor gesucht.", "The tennis tournament seeks a sponsor."),
        21: ("Ferienanlage steht zum Verkauf.", "Resort offered for sale."),
        22: ("Ferienbetrieb vor der Übernahme.", "Resort faces a takeover."),
        23: ("Gasexplosion in einer Ferienanlage.", "Gas explosion reported at a resort."),
        24: ("Streik unterbricht die Bauarbeiten.", "A strike halts construction work."),
        25: ("Die Hotelleitung steht in der Kritik.", "Resort management faces criticism."),
        26: ("Die beschädigte Strecke bleibt gesperrt.", "The damaged route remains closed."),
        27: ("Piranhas wurden rechtzeitig entdeckt.", "Piranhas found before the pool opened."),
        28: ("Verdächtige Person hat die Insel verlassen.", "Suspect has left the island."),
        29: ("Anschlag auf eine Ferienanlage vereitelt.", "Resort security has foiled an attack."),
        30: ("Bestechung auf der Baustelle aufgedeckt.", "Construction bribery uncovered."),
        31: ("Ermittlungen gegen die Hotelleitung.", "Resort management faces an investigation."),
        32: ("Die Ermittlungen zur Haiwarnung führen zu einem Hotelbetrieb.",
             "The shark scare investigation leads to a resort operator."),
        33: ("Badebetrieb nach einem Unfall unterbrochen.", "Pool closed after an accident."),
        34: ("Die Arbeiten auf der Baustelle ruhen.", "Work at the construction site has stopped."),
        35: ("Die Hotelleitung nimmt Stellung.", "Resort management issues a statement."),
        36: ("Die Ermittlungen auf der Insel dauern an.", "The island investigation continues."),
        37: ("Die Surfmeisterschaft hat einen Sponsor.", "The surfing championship has a sponsor."),
        38: ("Der Ölteppich in der Bucht ist eingedämmt.", "The oil spill in the bay has been contained."),
        39: ("Das Erdbeben ist vorbei. Die Schäden werden geprüft.",
             "The earthquake has passed. Damage is being assessed."),
        40: ("Die Inselmeisterschaft kann stattfinden.", "The Island Open has been confirmed."),
        41: ("Die Ferienanlage hat einen neuen Eigentümer.", "Resort changes hands."),
        42: ("Die Übernahme des Ferienbetriebs ist abgeschlossen.", "Resort takeover completed."),
        43: ("Eine Sturmflut trifft die Küste.", "A storm surge is hitting the coast."),
        44: ("Die Sturmflut ist vorüber.", "The storm surge has passed."),
        45: ("Der Finanzbericht liegt im Inselbüro aus.", "The financial report is available at the island office."),
        46: ("Die Insel erwartet neue Feriengäste.", "New holiday guests are expected on the island."),
        47: ("Starker Geruch stört den Hotelbetrieb.", "A foul smell disrupts the resort."),
        48: ("Ratten wurden in einer Ferienanlage gesichtet.", "Rats reported at a resort."),
        49: ("Ein Erdrutsch blockiert die Zufahrt zum Flugplatz.", "A landslide blocks access to the airfield."),
        62: ("Die belästigenden Gerüche sind beseitigt.", "Resort cleanup clears the air."),
        63: ("Eine verdächtige Person wurde festgenommen.", "A suspect has been arrested."),
        64: ("Die Startbahn ist gereinigt und wieder frei.", "The runway has been cleaned and reopened."),
        65: ("Die Inselstraße ist wieder frei.", "Coastal road reopens."),
        66: ("Ein Flugzeugunglück wurde gemeldet.", "A plane crash has been reported."),
        85: ("Gesucht wird ein Sponsor für Miss Holiday.", "Miss Holiday seeks a sponsor."),
        86: ("Der Strandwettbewerb hat einen Sponsor.", "Beach contest finds a sponsor."),
        87: ("Die Surfmeisterschaft läuft.", "The surfing championship is underway."),
        88: ("Das Tennisturnier lockt Zuschauer an.", "The tennis tournament is drawing a crowd."),
        89: ("Miss Holiday beginnt am Strand.", "Miss Holiday opens at the beach."),
    }
    for index, (german, translated) in incidents.items():
        messages[index * 3:index * 3 + 3] = [f"{translated if english else german}*"] * 3
    for index, kind in enumerate(BUILDING_NEWS_KINDS, 67):
        name = building_names[kind]
        announcement = f"Now open: {name}." if english else f"Neu eröffnet: {name}."
        messages[index * 3:index * 3 + 3] = [f"{announcement}*"] * 3
    assert all(messages)
    return [title, *messages]
