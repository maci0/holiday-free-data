"""Native news selectors point at the replacement photos, clips, and speech."""

PHOTOS = """
osterv oster ostern sapiranh hai oelpest erdbeben surfwm tennis
stonev stone stonen eifelv eifel eifeln freiv frei frein schiefv schief schiefn
spverk spplei explos arbfaul rufdoof strkaput piranisz sageldwe sabomb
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


# Bulletins open with the place they come from; everything else happens on the island.
DATELINES = {
    "Osterinseln": "Easter Island", "England": "England", "Paris": "Paris", "New York": "New York", "Pisa": "Pisa",
    "Ägypten": "Egypt", "Mexiko": "Mexico", "Berlin": "Berlin", "London": "London",
}
DATELINE_REPORTS = {
    0: "Osterinseln", **dict.fromkeys((9, 10, 11), "England"), **dict.fromkeys((12, 13, 14), "Paris"),
    **dict.fromkeys((15, 16, 17), "New York"), **dict.fromkeys((18, 19, 20), "Pisa"),
    **dict.fromkeys((50, 51, 52), "Ägypten"), **dict.fromkeys((53, 54, 55), "Mexiko"),
    **dict.fromkeys((56, 57, 58), "Berlin"), **dict.fromkeys((59, 60, 61), "London"),
}


# Auction settlement pairs each announcement with a construction kind.
AUCTION_LANDMARKS = {
    29: (0, "Osterinselstatuen", "the Easter Island statues"),
    30: (9, "Stonehenge", "Stonehenge"),
    60: (12, "Eiffelturm", "Eiffel Tower"),
    35: (15, "Freiheitsstatue", "Statue of Liberty"),
    37: (18, "Schiefer Turm", "Leaning Tower"),
    108: (50, "Sphinx", "Sphinx"),
    125: (53, "Maya-Pyramide", "Maya Pyramid"),
    126: (56, "Brandenburger Tor", "Brandenburg Gate"),
    110: (59, "Big Ben", "Big Ben"),
}


BUILDING_NEWS_CAPTION_DE = "{} jetzt im Baumenü."
BUILDING_NEWS_CAPTION_EN = "{} now in the build menu."


NEWS_REPORTS: dict[int, tuple[tuple[str, str, str], tuple[str, str, str]]] = {
    25: (
        ("Der Besitzer eines Ferienresorts steht in der Kritik.",
         "Gegen einen Resortbesitzer wurden schwere Vorwürfe erhoben.",
         "Vorwürfe gegen einen Resortbesitzer erschüttern die Hotelbranche."),
        ("A resort owner has come under fire.",
         "A resort owner faces serious accusations.",
         "Allegations against a resort owner have shaken fellow hoteliers."),
    ),
    26: (
        ("Einige Inselstraßen sind in sehr schlechtem Zustand.",
         "Die Insel prüft, wie ihre beschädigten Straßen saniert werden können.",
         "An mehreren Stellen muss das Straßennetz dringend repariert werden."),
        ("Several island roads are in poor condition.",
         "The island is considering repairs to its damaged roads.",
         "Parts of the island road network are badly in need of repair."),
    ),
    27: (
        ("Ein Anschlag mit Piranhas wurde gerade noch verhindert.",
         "Ein Sabotageversuch am Hotelpool wurde vereitelt.",
         "Piranhas im Hotelpool. Der Sabotageversuch wurde rechtzeitig entdeckt."),
        ("A piranha sabotage attempt was stopped just in time.",
         "An attempt to sabotage a hotel pool has been foiled.",
         "Investigators uncovered a plot to put piranhas in a hotel pool."),
    ),
    38: (
        ("Die Tiere können aufatmen. Der Ölteppich wurde beseitigt.",
         "Die Küste ist wieder sauber. Die Arbeiten sind abgeschlossen.",
         "Die Umweltgruppe meldet: Der Ölteppich vor der Küste ist beseitigt."),
        ("Wildlife can breathe again. The oil slick has been cleared.",
         "Crews have finished cleaning up the coast.",
         "An environmental group says the coastal cleanup is complete."),
    ),
    39: (
        ("Nach dem schweren Erdbeben gibt es jetzt Entwarnung.",
         "Das Erdbeben ist vorbei. Der Schaden geht in die Millionen.",
         "Das Beben der Stärke sechs ist endlich vorbei."),
        ("The all-clear has been given after the earthquake.",
         "The earthquake is over. Damage runs into the millions.",
         "The magnitude six earthquake has finally ended."),
    ),
    44: (
        ("Die Sturmflut an der Küste ist vorüber.",
         "Die Sturmflut ist vorbei. Die Aufräumarbeiten beginnen.",
         "Die Küste kann aufatmen. Das schwere Unwetter ist vorüber."),
        ("The storm surge that battered the coast has passed.",
         "The storm surge is over. Cleanup crews are getting to work.",
         "The coast can breathe again now that the storm has passed."),
    ),
    46: (
        ("Ein Hotelier meldet einen Gästerekord.",
         "Ein Inselhotel hatte dieses Jahr besonders viele Gäste.",
         "Ein Hotelier freut sich über steigende Besucherzahlen."),
        ("A hotelier reports a record number of guests.",
         "An island hotel had an exceptionally busy year.",
         "An island hotelier reports a steady rise in visitors."),
    ),
    47: (
        ("Urlaubsgäste klagen über einen üblen Geruch.",
         "In einem bekannten Ferienresort stinkt es gewaltig.",
         "Der Gestank vertreibt bereits erste Urlaubsgäste."),
        ("Holidaymakers are complaining about a foul smell.",
         "The drains at a well-known resort stink to high heaven.",
         "The stench is driving some holidaymakers off the island."),
    ),
    49: (
        ("Mit Schmierseife wurde eine Landebahn sabotiert.",
         "Jemand hat die Startbahn mit Schmierseife sabotiert.",
         "Die Polizei ermittelt, wie Schmierseife auf die Landebahn kam."),
        ("Someone has sabotaged a runway with liquid soap.",
         "A runway has been sabotaged. Someone covered it in liquid soap.",
         "Police are investigating how liquid soap ended up on a runway."),
    ),
    53: (
        ("Eine Maya-Pyramide kommt unter den Hammer. Archäologen sind besorgt.",
         "Auf dem Immobilienmarkt ist jetzt eine Maya-Pyramide im Angebot.",
         "Die nächste Auktion hat ein ungewöhnliches Los: eine Maya-Pyramide."),
        ("A Maya Pyramid is coming up for auction. Archaeologists are worried.",
         "The latest listing on the property market is a Maya Pyramid.",
         "The auction house has an unusual lot coming up: a Maya Pyramid."),
    ),
    54: (
        ("Die Versteigerung der Maya-Pyramide läuft. Gebote sind jetzt möglich.",
         "Die Gebote für die Maya-Pyramide laufen. Archäologen protestieren.",
         "Die Maya-Pyramide ist jetzt zur Auktion freigegeben. Wer bietet mit?"),
        ("Bidding is open for the Maya Pyramid. The auction is underway.",
         "Bids are open for the Maya Pyramid despite protests from archaeologists.",
         "Real estate is triangular today. The Maya Pyramid is open for bids."),
    ),
    55: (
        ("Die Maya-Pyramide ist verkauft. Weitere Verkäufe sind im Gespräch.",
         "Die Maya-Pyramide hat einen Käufer. Forscher sehen den Verkauf kritisch.",
         "Die Maya-Pyramide hat einen neuen Besitzer. Nächster Halt: die Karibik."),
        ("The Maya Pyramid has sold. There is talk of more sales to come.",
         "The Maya Pyramid has a buyer. Researchers are questioning the sale.",
         "The Maya Pyramid has a new owner. Next stop: the Caribbean."),
    ),
    61: (
        ("Big Ben ist verkauft. In London werden die Nächte ruhiger.",
         "Big Ben hat einen Käufer. Bald schläft London besser.",
         "Big Ben hat einen neuen Besitzer. London hört schon die Stille."),
        ("Big Ben has sold. London can look forward to quieter nights.",
         "Big Ben has a buyer. Londoners might get some sleep at last.",
         "Big Ben has a new owner. London is already enjoying the quiet."),
    ),
    62: (
        ("Die Polizei hat die Stinkbombenserie aufgeklärt.",
         "Die Ermittlungen zu den Stinkbomben sind abgeschlossen.",
         "Die Polizei hat den Täter der Stinkbombenserie gefasst."),
        ("Police have solved the stink-bomb attacks.",
         "Investigators have closed the case on the stink-bomb attacks.",
         "Police caught the culprit behind the stink-bomb attacks."),
    ),
    63: (
        ("Die Polizei hat einen Saboteur beim Anschlagsversuch gefasst.",
         "Ein gesuchter Saboteur sitzt jetzt in Polizeigewahrsam.",
         "Ein Saboteur wurde nach einem vereitelten Anschlag gefasst."),
        ("Police arrested a saboteur during an attempted attack.",
         "A wanted saboteur is now in police custody.",
         "Police arrested a saboteur after foiling an attack."),
    ),
    64: (
        ("Die Schmierseife auf der Landebahn wurde entfernt.",
         "Die Landebahn ist wieder frei. Die Schmierseife ist beseitigt.",
         "Die Startbahn wurde gereinigt und wieder freigegeben."),
        ("Crews cleared the liquid soap from the runway.",
         "The runway is open again after a liquid soap attack.",
         "The runway has been cleaned and cleared for takeoff."),
    ),
    65: (
        ("Ein Sabotageversuch an der Straße wurde gerade noch verhindert.",
         "Bei einem Anschlag auf die Inselstraße wurde ein Saboteur gefasst.",
         "Die Polizei verhinderte einen Anschlag auf die Straße."),
        ("A plot to sabotage an island road was stopped at the last minute.",
         "A saboteur was caught during an attempt to damage an island road.",
         "Police foiled an attempt to sabotage the road."),
    ),
    66: (
        ("Ein Flugzeugabsturz hat das Gelände am Flughafen verwüstet.",
         "Nach einem Flugzeugabsturz ist das Flughafengelände verwüstet.",
         "Ein Flugzeugabsturz hat die Debatte um die Landebahn neu entfacht."),
        ("A plane crash devastated the area around the airport.",
         "The area around the airport was devastated by a plane crash.",
         "A plane crash has reignited debate over the planned runway."),
    ),
}


def headlines(english: bool, building_names: list[str]) -> list[str]:
    title = "NEWS" if english else "Nachrichten"
    messages = [""] * 270
    for index, german_name, english_name in AUCTION_LANDMARKS.values():
        name = english_name if english else german_name
        notices = (
            (f"{name} is coming up for auction.", f"Auction now open for {name}.",
             f"&1 placed the winning bid for {name}.")
            if english else
            (f"Auktion angekündigt. Angebot: {name}.", f"Die Auktion beginnt. Angebot: {name}.",
             f"&1 erhält den Zuschlag für {name}.")
        )
        if english and index == 0:
            notices = ("The Easter Island statues are coming up for auction.", *notices[1:])
        messages[index * 3:index * 3 + 9] = [f"{notice}*" for notice in notices for _ in range(3)]
    incidents = {
        3: ("Piranhas in einem Hotelpool gesichtet.", "Piranhas sighted in a hotel pool."),
        4: ("Haie vor dem Badestrand gesichtet.", "Sharks sighted off the bathing beach."),
        5: ("Öl ist in die Bucht gelangt.", "Oil has spilled into the bay."),
        6: ("Auf der Insel wurde ein Erdbeben gemeldet.", "An earthquake has struck the island."),
        7: ("Die Surfmeisterschaft sucht einen Sponsor.", "The surfing championship seeks a sponsor."),
        8: ("Für das Tennisturnier wird ein Sponsor gesucht.", "The tennis tournament seeks a sponsor."),
        21: ("Ferienanlage steht zum Verkauf.", "Resort offered for sale."),
        22: ("Ferienbetrieb vor der Übernahme.", "Resort faces a takeover."),
        23: ("Gasexplosion in einer Ferienanlage.", "Gas explosion reported at a resort."),
        24: ("Streik unterbricht die Bauarbeiten.", "A strike halts construction work."),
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
        40: ("Die Inselmeisterschaft kann stattfinden.", "The Island Open has been confirmed."),
        41: ("Die Ferienanlage hat einen neuen Eigentümer.", "Resort changes hands."),
        42: ("Die Übernahme des Ferienbetriebs ist abgeschlossen.", "Resort takeover completed."),
        43: ("Eine Sturmflut trifft die Küste.", "A storm surge is hitting the coast."),
        45: ("Der Finanzbericht liegt im Inselbüro aus.", "The financial report is available at the island office."),
        48: ("Ratten wurden in einer Ferienanlage gesichtet.", "Rats reported at a resort."),
        85: ("Gesucht wird ein Sponsor für Miss Holiday.", "Miss Holiday seeks a sponsor."),
        86: ("Der Strandwettbewerb hat einen Sponsor.", "Beach contest finds a sponsor."),
        87: ("Die Surfmeisterschaft läuft.", "The surfing championship is underway."),
        88: ("Das Tennisturnier lockt Zuschauer an.", "The tennis tournament is drawing a crowd."),
        89: ("Miss Holiday beginnt am Strand.", "Miss Holiday opens at the beach."),
    }
    for index, (german, translated) in incidents.items():
        messages[index * 3:index * 3 + 3] = [f"{translated if english else german}*"] * 3
    for index, localized in NEWS_REPORTS.items():
        notices = localized[english]
        if index in {55, 61}:
            kind = 125 if index == 55 else 110
            _, german_name, english_name = AUCTION_LANDMARKS[kind]
            if index == 55:
                german_name = f"die {german_name}"
                english_name = f"the {english_name}"
            winner = f"&1 wins {english_name}." if english else f"&1 ersteigert {german_name}."
            notices = tuple(f"{winner} {notice.split('. ', 1)[1]}" for notice in notices)
        messages[index * 3:index * 3 + 3] = [f"{notice}*" for notice in notices]
    template = BUILDING_NEWS_CAPTION_EN if english else BUILDING_NEWS_CAPTION_DE
    for index, kind in enumerate(BUILDING_NEWS_KINDS, 67):
        messages[index * 3:index * 3 + 3] = [f"{template.format(building_names[kind])}*"] * 3
    assert all(messages)
    for row, message in enumerate(messages):
        place = DATELINE_REPORTS.get(row // 3, "Holiday Island")
        messages[row] = f"{DATELINES.get(place, place) if english else place}: {message}"
    return [title, *messages]
