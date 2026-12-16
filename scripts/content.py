"""German strings and tuning values written for the replacement pack."""
from main_toolbar import GERMAN_HINTS

from animation_art import animation_tables
from construction_menu import build_menu_table
from airfield_art import AIRFIELD_TIERS
from building_art import AIRFIELD_RULES, CONSTRUCTION_KIND, DUNE_CAMPSITE, HARBOR_KINDS, ROTATED_BASE_KIND, SURF_RENTAL, TERRACE_HOTEL, ai_rules, attributes, construction_weights, footprint_rows, palm_positions
from terrain_art import terrain_tables
from overview_menu import overview_table
from info_box import info_box_table
from finance_menu import finance_table, statement_table

from news_media import AUCTION_LANDMARKS, BUILDING_NEWS_KINDS, NEWS_MEDIA, headlines

BUILDING_LABELS = {
    DUNE_CAMPSITE: ("Dünenzeltplatz", "Dune campsite"),
    1: ("Bucht-Hütte", "Bay cabin"),
    2: ("Riffbungalow", "Reef bungalow"),
    3: ("Eiskiosk", "Ice cream kiosk"),
    4: ("Grillstand", "Grill stall"),
    5: ("Pavilloncafé", "Pavilion café"),
    6: ("Fußballplatz", "Soccer pitch"),
    7: ("Tennisplatz", "Tennis court"),
    8: ("Park am Teich", "Pondside park"),
    9: ("Freibad", "Swimming pool"),
    10: ("Fahrradverleih", "Bicycle rental"),
    11: ("Flussbrücke", "River bridge"),
    12: ("Dünenpalme", "Dune palm"),
    **dict.fromkeys((13, 14), ("Hafenbungalow", "Harbor bungalow")),
    **dict.fromkeys((15, 16), ("Gartenvilla", "Garden villa")),
    17: ("Herrenhaus", "Mansion"),
    18: ("Ferienvilla", "Holiday villa"),
    19: ("Dünencafé", "Dune café"),
    20: ("Fischbude", "Fish bar"),
    21: ("Souvenirkiosk", "Souvenir stall"),
    22: ("Bäckerei", "Bakery"),
    23: ("Heli-Rundflüge", "Helicopter tours"),
    24: ("Strandkörbe", "Beach chairs"),
    25: ("Buchtterrasse", "Bay terrace"),
    26: ("Offroad-Verleih", "4x4 rental"),
    27: ("Luxusautoverleih", "Luxury car rental"),
    28: ("Recyclinghof", "Recycling depot"),
    CONSTRUCTION_KIND: ("Baustelle", "Construction site"),
    32: ("Kraftwerk", "Power station"),
    33: ("Kläranlage", "Sewage plant"),
    34: ("Rettungsturm", "Lifeguard tower"),
    36: ("Feriengäste", "Tourists"),
    38: ("Grandhotel Deco", "Deco Grand Hotel"),
    39: ("Königshotel", "King's Hotel"),
    52: ("Seebrücke", "Sea bridge"),
    TERRACE_HOTEL: ("Terrassenhotel", "Terrace hotel"),
    54: ("Inselpension", "Budget inn"),
    55: ("Paradieshotel", "Paradise Hotel"),
    56: ("Resort der Königin", "Queen's Resort"),
    57: ("Inseljuwelier", "Island jeweller"),
    58: ("Strandplatz", "Beach court"),
    59: ("Obststand", "Produce stand"),
    61: ("Glasbistro", "Glasshouse bistro"),
    62: ("Grandrestaurant", "Grand Restaurant"),
    63: ("Markthalle", "Market hall"),
    64: ("Hotelpool", "Resort pool"),
    65: ("Insel-Minigolf", "Island mini golf"),
    66: ("Meeresclub", "Marine Club"),
    67: ("Dschungelclub", "Jungle Club"),
    68: ("Einkaufszentrum", "Shopping centre"),
    69: ("Inselzoo", "Island zoo"),
    70: ("Wasserpark", "Water park"),
    71: ("Champagnerbar", "Champagne bar"),
    72: ("Video-Spielhalle", "Video arcade"),
    73: ("Roulette-Casino", "Roulette casino"),
    74: ("Neon-Disco", "Neon disco"),
    75: ("Inseltheater", "Island theatre"),
    76: ("Blumenbeet", "Flowerbed"),
    77: ("Brunnenplatz", "Fountain court"),
    78: ("Palmenhain", "Palm grove"),
    79: ("Blütenpark", "Flower park"),
    80: ("Teichgarten", "Pond garden"),
    87: ("Aussichtsdeck", "Lookout deck"),
    **dict.fromkeys(HARBOR_KINDS, ("Fähranleger", "Ferry pier")),
    **dict.fromkeys(range(92, 96), ("Bootssteg", "Boat landing")),
    **dict.fromkeys(range(96, 100), ("Kleinhafen", "Small harbor")),
    **dict.fromkeys(range(100, 104), ("Fährterminal", "Ferry terminal")),
    **dict.fromkeys(range(104, 108), ("Großhafen", "Grand port")),
    SURF_RENTAL: ("Surfverleih", "Surf rental"),
    111: ("Tennisstadion", "Tennis stadium"),
    112: ("Tennis-Inselcup", "Island Tennis Open"),
    **dict.fromkeys(range(113, 117), ("Strandarena", "Beach arena")),
    **dict.fromkeys(range(117, 121), ("Surfmeisterschaft", "Surf Championship")),
    **dict.fromkeys((121, 122), ("Mode-Laufsteg", "Fashion catwalk")),
    **dict.fromkeys((123, 124), ("Inselkönigin", "Island pageant")),
}
AIRFIELD_LABELS = (
    ("Inselpiste", "Island runway"),
    ("Küstenflugplatz", "Coastal airfield"),
    ("Hangarflugplatz", "Hangar airfield"),
    ("Regionalflughafen", "Regional airport"),
    ("Inselflughafen", "Island airport hub"),
    ("Fernflughafen", "Overseas airport"),
)
for (_, _, kinds), labels in zip(AIRFIELD_TIERS, AIRFIELD_LABELS, strict=True):
    BUILDING_LABELS.update(dict.fromkeys(kinds, labels))
for kind, (_, german_name, english_name) in AUCTION_LANDMARKS.items():
    BUILDING_LABELS[kind] = (german_name, english_name)

assert BUILDING_LABELS.keys() == set(range(127))
BUILDINGS = [BUILDING_LABELS[kind][0] for kind in range(127)]
ENGLISH_BUILDINGS = [BUILDING_LABELS[kind][1] for kind in range(127)]
SHORT_BUILDING_LABELS = {
    6: ("Fußball", "Soccer"),
    7: ("Tennis", "Tennis"),
    8: ("Alter Park", "Old park"),
    9: ("Freibad", "Pool"),
    10: ("Radverleih", "Bike hire"),
    23: ("Rundflüge", "Heli tours"),
    34: ("Strandwacht", "Lifeguard"),
    57: ("Juwelier", "Jeweller"),
    65: ("Minigolf", "Mini golf"),
    72: ("Spielhalle", "Arcade"),
    73: ("Casino", "Casino"),
    74: ("Disco", "Disco"),
    75: ("Theater", "Theatre"),
}
SHORT_BUILDINGS = BUILDINGS.copy()
SHORT_ENGLISH_BUILDINGS = ENGLISH_BUILDINGS.copy()
for kind, (german, english) in SHORT_BUILDING_LABELS.items():
    SHORT_BUILDINGS[kind] = german
    SHORT_ENGLISH_BUILDINGS[kind] = english

# FEHLER rows follow MAP.Status* and the renderer's numbered message table.
STATUS_MESSAGES = (
    ("Gebäude blockiert den Platz.", "A building blocks the site."),
    ("Straße blockiert den Platz.", "A road blocks the site."),
    ("Tiefste Stufe erreicht.", "Lowest terrain level."),
    ("Höchste Stufe erreicht.", "Highest terrain level."),
    ("Zu nah am Südostrand.", "Near the southeast edge."),
    ("Zu nah am Nordostrand.", "Near the northeast edge."),
    ("Zu nah am Nordwestrand.", "Near the northwest edge."),
    ("Zu nah am Südwestrand.", "Near the southwest edge."),
    ("Kasse reicht nicht.", "Insufficient funds."),
    ("Gelände ist zu steil.", "The slope is too steep."),
    ("Bau auf Wasser gesperrt.", "Cannot build on water."),
    ("Gelände ist zu uneben.", "Ground is too uneven."),
    ("Wasser ist zu tief.", "The water is too deep."),
    ("Nicht genug Geld.", "You cannot afford this."),
    ("Brücke blockiert den Platz.", "A bridge blocks the site."),
    ("Fluss blockiert den Platz.", "A river blocks the site."),
    ("Nur auf Sand baubar.", "Build on sand."),
    ("Nur auf Gras baubar.", "Build on grass."),
    ("Bau nur am Ufer möglich.", "Build at the shoreline."),
    ("Ebener Bauplatz nötig.", "Build on level ground."),
    ("Hier ist kein Bau möglich.", "Cannot build at this site."),
    ("Außerhalb der Karte.", "Outside the map."),
    ("Das Land gehört Ihnen nicht.", "You do not own this land."),
    ("Aktion hier nicht möglich.", "Action unavailable here."),
    ("Das Land gehört Ihnen schon.", "You already own this land."),
    ("Sabotage hier nicht möglich.", "Sabotage unavailable here."),
    ("Hier steht bereits eine Palme.", "A palm already grows here."),
    ("Etwas bewegt sich im Weg.", "A moving object blocks it."),
    ("Das Publikum protestiert.", "The spectators protest."),
    ("blockiert.", "blocks it."),
    ("Hier ist keine Brücke möglich.", "Cannot build a bridge here."),
)

CAPTIONS = {
    "AUKTION": ["Auktion", "Verlassen", "Bieten", "Höchstgebot", "Bieter",
                "Zum Ersten", "Zum Zweiten", "Zum Dritten", "Mindestgebot",
                "erhält den Zuschlag", "Auktionshaus", "Starten"],
    "AUSWAHL": ["Bauzeit", "Tag", "Tage", "Woche", "Wochen", "Monat", "Monate", "Jahr", "Jahre"],
    "FEHLER": [f"{i:2d} {german}" for i, (german, _) in enumerate(STATUS_MESSAGES, 1)],
    "HAUSNAME": [*SHORT_BUILDINGS, "***", *BUILDINGS, "***"],
    "MODATYP": ["Werbung","Kaiwerbung","Reiseblatt","Plakate","Funkmeldung","Inselpost",
                "Hafenfest","Reisemesse","Buchtmagazin","Wartung","Ohne Termin",
                "Bei Stillstand","Jede Saison","Jedes Halbjahr","Jedes Jahr","Sofort"],
    "MONATE": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(),
    "NACHRICH": headlines(False, BUILDINGS),
    "NAMEN": ["Freies Land", "Mein Betrieb", "Amrum", "Birk", "Caleta", "Dorn",
              "Ebbe", "Fink", "Grote", "Havel", "Ines", "Jaro", "Klint", "Lenz",
              "Moor", "Nebel", "Ostsee", "Priel", "Rabe", "Sande", "Tiden",
              "Ufer", "Voss", "Wiek", ""],
    "SABOTEXT": ["Titel", "Sabotage", "Zurück", "Abbrechen", "Auftrag", "Ausführen"],
    "START": ["", "Neue Insel", "Ablegen", "Farbe", "Gegner", "Inseltyp",
              "Atoll", "Inselkette", "Einzelinsel", "Gelände", "Eben",
              "Gebirgig", "Landfläche", "Klein", "Groß", "Flüsse", "Keine", "Viele",
              "Name", "", "Bestenliste", "Laden", "", "Freies Spiel",
              "Hafenamt", "Eigen", "Rivalen"],
    "SZENARIO": [
        "Molenhandel", "Erreiche vor 2017 ein Nettovermögen von 50 Millionen DM.",
        "Gästebuch", "Zähle bis Ende 2016 insgesamt 120.000 Übernachtungsgäste in den letzten zwölf Abrechnungen.",
        "Inselkrone", "Bleibe bis Ende 2016 als einziger Betrieb zahlungsfähig.",
        "Riffblick", "Beherberge bis Ende 2026 mindestens 4.000 Gäste in teuren Unterkünften.",
        "Westwind", "Bediene bis zur Januarbilanz 2007 mindestens 4.000 Surfkunden.",
        "Stille Lagune", "Erreiche bis Ende 2016 eine Inselwertung über 70 und 12.000 Gäste in zwölf Abrechnungen.",
        "Inselaufgaben",
    ],
    "UEBERMAP": ["Karte", "Inselübersicht"],
    "UMENU": ["Betriebsliste","Name","Belegung","Zustand","Erlös","Sortieren",
              "Miete","DM","Anzeigen","Reparieren","Zeigen"],
    "WASNUN": ["Karte öffnen", "Insel anlegen", "Spiel vorbereiten", "Küste vermessen"],
}

ECONOMY = [
    ("Sprache","D"), ("Wirkungsradius",5), ("Strukturübersicht",3),
    ("Reparaturfaktor",12), ("Verwaltungsfaktor",8), ("Kreditschritt",75_000),
    ("Kreditgrenze",2_000_000), ("Kreditzinsfaktor",6), ("Startkapital",250_000),
    ("Anheben am Ufer",380), ("Anheben im Inland",750), ("Absenken am Ufer",450),
    ("Absenken im Inland",660), ("Abriss",260), ("Leitungsbau",180),
    ("Palmenentfernung",90), ("Ausgleichskosten",120), ("Fixkosten",500),
    ("Statistikteiler",100),
]
TABLES: dict[str, list[str]] = {
    "MODATYP": [str(value) for row in ECONOMY for value in row] + ["Statistikmatrix"] +
               [" ".join(str(10 + 3*i + 2*j) for j in range(10)) for i in range(10)] +
               ["Strassenanschluss: Teiler", "12", "Strassenanschluss: Umrechnung",
                "1 2 4 6 9 12", "Verschleiss", "1 3 6", "Kategorien",
                "70 95 125 155 195 232 278 320"],
    "HAUSPREI": [
        " ".join(map(str, AIRFIELD_RULES[i][2:])) if i in AIRFIELD_RULES else
        {DUNE_CAMPSITE: "1100 95 22", SURF_RENTAL: "5600 165 265"}.get(
            i, f"{3200+170*i} {450+24*i} {90+7*i}"
        )
        for i in (ROTATED_BASE_KIND.get(kind, kind) for kind in range(127))
    ],
}


TABLES.update(NEWS_MEDIA)

CHALLENGES = CAPTIONS["SZENARIO"][::2][:6]
CAPTIONS["HIGHSCOR"] = ["Hafenrekorde", "Schließen", "Liste leeren", "Inselaufgaben", *CHALLENGES,
                       "Freies Spiel", "Rang", "Betrieb", "Datum", "Punkte", "Vermögen"]
CAPTIONS["BAUMENU"] = [
    "Baukategorien", "Ferienhäuser", "Hotels", "Gastronomie", "Läden", "Sport",
    "Freizeit", "Grünanlagen", "Wege", "Verleih", "Flugplätze", "Häfen",
    "Versorgung", "Bauoptionen", "Preis", "Bauzeit", "Unterhalt", "/ Monat",
    "Kapazität", "Plätze", "Miete", "Umsatz", "Schließen", "Bauen",
]
CAPTIONS["SONSTIGE"] = ["Geldfaktor", "1"] + [
    line for i,label in enumerate((
        "Holiday Island", "Holiday Island verlassen?", "Sitzung beenden?", "OK", "Abbruch",
        "DM", "Dateimenü", "Laden", "Speichern", "Neu", "Beenden", "Inselkarte", "Optionen", "Schließen",
        "Finanzen", "Neues Spiel", "Bauen", "Drehen", "Finanzen", "Nachrichten", "Hilfe",
        "Betriebsliste", "Katastrophenschutz", "Kosten pro Monat"
    )) for line in (f"Text {i+1}", label)
] + ["Hinweise"] + [
    f"{action} {item}" for action in ("Anzeigen", "Prüfen", "Wählen", "Öffnen", "Schließen")
    for item in ("Karte", "Kasse", "Hafen", "Bericht", "Bauamt", "Menü", "Liste")
]

CAPTIONS["SONSTIGE"][-35:-12] = GERMAN_HINTS
CAPTIONS["SONSTIGE"][-4:] = ["Barmittel", "Nettovermögen", "Übernachtungsgäste", "Inselbewertung"]

grids = [
    ("Scatter odds", 36, -4, 1), ("Scatter radius", 9, 0, 1),
    ("Central radius", 72, 0, 5), ("Central odds", 132, -11, 3),
    ("Offset central odds", 73, -6, 2), ("Primary polygon count", 10, -1, 1),
    ("Secondary polygon count", 4, 1, 0), ("Primary polygon radius", 16, 1, 2),
    ("Secondary polygon radius", 7, 1, 1), ("Primary polygon jitter", 24, 2, 1),
    ("Secondary polygon jitter", 19, 1, 2),
]
TABLES["MAPERSTE"] = ["Terrain parameters"]
for label,base,row_step,column_step in grids:
    TABLES["MAPERSTE"].extend(
        [" ".join(str(base+row_step*y+column_step*x) for x in range(5)) for y in range(5)]
    )
    TABLES["MAPERSTE"].append(label)
del grids

CAPTIONS.update({
    "GELDMENU": [
        "Finanzen", "Werbung", "Werbekosten pro Monat", "Automatische Wartung", "Versicherung",
        "Aufnehmen", "Tilgen", "Vorperiode", "Laufende Periode", "Einnahmen",
        "Ferienhäuser", "Hotels", "Gastronomie", "Andere Betriebe", "Ausgaben",
        "Ferienhäuser", "Hotels", "Gastronomie", "Andere Betriebe", "Neubauten",
        "Werbung", "Zinsen", "Sonstiges", "Periodensumme", "Saldo",
        "Kredit", "Schließen",
    ],
    "HAUPTSCH": [line for i,text in enumerate(("Holiday Island", "Holiday Island verlassen?", "Beenden",
                                                "Weiterspielen", "Neues Spiel", "Laden", "Speichern"))
                 for line in (f"Feld {i+1} =", text)],
    "OPTIONEN": ["Optionen", "Musik", "Lautstärke:", "Geräusche", "Lautstärke:",
                 "Sprachausgabe", "Lautstärke:", "Spieltempo:", "Nachrichten", "Auktionen",
                 "Neue Gebäude", "Sabotage", "Gratulationen", "Kartenansicht", "Besitzer",
                 "Auslastung", "Keine", "Sonstiges", "Jahresbilanz",
                 "Auktion melden", "Buttonhilfe", "Animationen", "Katastrophen",
                 "OK", "Rekorde", "Info", "Morgenfähre", "Letzte Fähre", "Glaswasser",
                 "Strandsamba", "Am Kap", "Markttanz", "Auslaufen"],
})

# Action slots follow MAP.PAS. SOUND.RequestSabotageAtTile checks the first slot against kinds 1 and 2.
def sabotage_rows(actions: list[tuple[str, str, str]]) -> list[str]:
    images = ("SAPIRANH", "SABOMB", "SASTINK", "SAHAITAU", "SARATTE", "SAOELAUF", "SASPRENG", "SARUF", "SASTRASS")
    rows = []
    for i, (image, (title, description, target)) in enumerate(zip(images, actions, strict=True)):
        kinds = "".join(f"{v:5d}" for v in (i+1,i+2,-1,-1,-1,-1))
        rows.extend((title, image+".BMP", description, target, str(900+250*i), kinds))
    return rows


CAPTIONS["SABOTAGE"] = ["Ziel", "Kosten"] + sabotage_rows([
    ("Piranhas", "Piranhas treiben die Gäste der Bucht-Hütte oder des Riffbungalows ans Ufer.", "Hütte oder Bungalow"),
    ("Räumung", "Die Polizei sperrt das Gelände. Die Gäste müssen das Gebäude verlassen.", "Gebäude"),
    ("Gestank", "Ein übler Geruch vertreibt die Gäste.", "Gebäude"),
    ("Haialarm", "Eine Rückenflosse im Wasser! Die Strandwache hisst die rote Flagge.", "Offenes Wasser"),
    ("Ratten", "Ratten im Vorratsraum! Die Gäste reisen ab.", "Gebäude"),
    ("Piste sperren", "Ein Reinigungstrupp muss die Landebahn räumen. Die Flüge fallen aus.", "Flugplatz/Flughafen"),
    ("Baustopp", "Das Bauamt legt die Arbeiten still. Die Eröffnung verzögert sich.", "Baustelle"),
    ("Ruf schädigen", "Ein Gerücht macht die Runde. Der Ruf des Betriebs leidet.", "Gebäude"),
    ("Weg sperren", "Eine Straßensperre zwingt die Gäste zum Umkehren.", "Straße oder Brücke"),
])
CAPTIONS["INFOBOX"] = ["Daten zum Betrieb"] + [
    line for label in (
        "", "", "", "Besitz", "Wert", "Unterhalt", "Belegung", "Auslastung", "Zimmerpreis",
        "Preis", "Zustand", "", "Höhe", "Region", "Bewertung", "Schlafplätze", "Landfläche",
    ) for line in (label, "")
] + [
    "", "Wasser", "Untiefe", "Sand", "Gras", "Fels", "Wiese", "Gestrüpp", "Wald", "Hochland", "Küste",
    "", "", "", "", "Preis", "", "", "", "", "", "",
    "", "", "", "Reparieren", "", "", "Schneller", "Auktion", "", "Schließen", "Markieren", "Menü",
    "", "", "Hotel", "Café", "Bad", "Kai", "Garten", "Pension", "Tour", "Park", "Boot", "Kiosk",
]
CAPTIONS["SCHLUSS"] = [
    "Saisonende", "Schlussbilanz", "Die Aufgabe ist erfüllt.", "Die Aufgabe bleibt offen.",
    "Wertung ausgesetzt.",
] + [f"{name}: Ziel erfüllt." for name in ("Freies Spiel","Tutorial",*CHALLENGES)] + [
    f"{name}: Saison geschlossen." for name in ("Freies Spiel","Tutorial",*CHALLENGES)
] + ["Nettovermögen:", "DM", "Gäste:", "in 12 Monaten", "Wertung:", "",
     "Ergebnis gespeichert.", "Weiter", "Bestenliste", "Ende", "Startmenü"]

TABLES["HAUSNR"] = footprint_rows()
TABLES.update(terrain_tables())
TABLES["SOUNDDAT"] = ["brandung", "moew2", "hupe"]
TABLES["COMPBAU"] = ai_rules()
TABLES["HAUSDATA"] = attributes()


def event_schedule(scenario: int) -> list[str]:
    """Build the 41 native TIMEEVNT rows with a new timetable for each scenario."""
    # These row IDs, message selectors and construction kinds are engine dispatch keys.
    auctions = {
        0: (7,0,0), 1: (9,10,11), 2: (0,1,2), 5: (8,0,0),
        6: (12,13,14), 7: (15,16,17), 8: (18,19,20), 14: (59,60,61),
        15: (50,51,52), 38: (53,54,55), 39: (56,57,58), 40: (85,0,0),
    }
    rows = []
    for slot in range(41):
        first = 260 + slot*310 + scenario*(23+slot%7)
        if scenario == 10 and slot in (38, 39):
            # Word Travels needs both one-use landmarks before the 2026 review.
            first = 5500 + (slot - 38) * 320
        threshold = 65001
        last = first + 18
        elapsed = completion = cash = building = end = unresolved = 0
        kind = 4
        message = 45 if slot%2 == 0 else 46
        if slot in auctions:
            message,end,unresolved = auctions[slot]
            kind = int(end != 0)
            completion = 24 if kind else 0
            cash = 50_000 + (slot+1)*19_000 + scenario*6_000
        elif slot in (3,4,11):
            message,end = {3:(5,38),4:(6,39),11:(43,44)}[slot]
            kind = 2
            completion = 12 + scenario%6
            threshold = (580,820,460)[slot%3]
            last = first + 80
        elif slot in (9,10):
            # ArmTimedEvent supplies the owner, amount and position at runtime.
            threshold,first,last,completion = 0,0,2_000_000,7
            kind,message,end = (5,21,41) if slot == 9 else (3,22,42)
        elif 20 <= slot < 38:
            kind = 6
            message = 67 + slot-20
            building = BUILDING_NEWS_KINDS[slot-20]
        else:
            # Accounting arms the balance milestone rows during play.
            threshold,first,last = 0,0,2_000_000
        values = (threshold,first,last,elapsed,completion,cash,message,end,unresolved,building,kind,0)
        rows.append("".join(f"{value:10d}" for value in values))
    return rows


TABLES["EREIGNIS"] = event_schedule(0)
TABLES.update({f"EREIGN{scenario}":event_schedule(scenario) for scenario in range(1,13)})


def accounting_table() -> list[str]:
    metrics = (
        "Lodging condition", "Lodging access", "Lodging site", "Island appeal", "Island rating",
        "Lodging reputation", "Lodging publicity", "Lodging demand", "Rent level",
        "Lodging surroundings", "Business condition", "Business access", "Business site",
        "Visitor pressure", "Category pressure", "Category reputation", "Category publicity",
        "Category demand", "General visitor pressure", "General reputation", "General publicity",
        "General demand", "Business prices", "Business surroundings", "Green space",
        "Local prices", "Leisure capacity", "Sports capacity", "Nature capacity",
        "Power capacity", "Water capacity", "Waste capacity", "Category pricing",
        "Food service", "Retail service", "Rental service", "Actor pricing", "Actor capacity",
    )
    rows = []
    for index,metric in enumerate(metrics):
        low,high = 0,100
        if index in (0,2,7,10,12,17,21):
            high = 245
        elif index in (1,11,29,30,31):
            high = 185
        elif index in (5,15,19):
            low,high = 5,180
        elif index in (6,16,20):
            low,high = -8,8
        elif index in (13,14,18):
            low,high = -90,90
        response = 12 if index in (36,37) else 3 + index%3
        rows.extend((metric,f"1 {response} {low} {high}"))
    rows.extend(("Lodging minimum", "0", "Lodging maximum", "680",
                 "Prices minimum", "0 0 0 0 0 0 0 0 0 0",
                 "Prices maximum", "1570 950 870 620 830 120 250 11 11 11"))
    return rows


TABLES["ABRECHNE"] = accounting_table()

TABLES.update(animation_tables())
TABLES["BAUMENU"] = build_menu_table()
TABLES["UEBERMAP"] = overview_table()
TABLES["INFOBOX"] = info_box_table()
TABLES["GELDMENU"] = finance_table()
TABLES["BILANZ"] = statement_table()
TABLES["BAUWAHR"] = construction_weights(BUILDINGS)
TABLES["PALMEPOS"] = ["".join(f"{value:5d}" for value in row) for row in palm_positions()] + [""]
