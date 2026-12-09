"""German strings and tuning values written for the replacement pack."""

BUILDING_NAMES = ("Strandhaus", "Hafenkiosk", "Gartenpension", "Duenencafe", "Fahrtenbuero",
                  "Riffbad", "Bootshaus", "Sonnenhof", "Markthalle", "Buchtterrasse",
                  "Wasserstation", "Gartenhalle", "Nordpier", "Leuchtturm", "Inselwerft",
                  "Kanalhaus")
DISTRICTS = ("Sued", "Ost", "Nord", "West", "Hafen", "Riff", "Hang", "Duenen")
BUILDINGS = [f"{name} {area}" for area in DISTRICTS for name in BUILDING_NAMES][:127]
CAPTIONS = {
    "AUKTION": ["Versteigerung", "Zurueck", "Gebot abgeben", "Hoechstgebot", "Geboten von",
                "Naechste Runde", "Zum Verkauf", "Grundstueck", "Zuschlag", "Kein Gebot",
                "Kauf bestaetigen", "Auktion geschlossen"],
    "AUSWAHL": ["Baukategorien","Unterkunft","Gastronomie","Freizeit","Hafen","Verkehr",
                "Versorgung","Landschaft","Sonderbauten"],
    "FEHLER": [
        f"{i:2d} {label}" for i,label in enumerate((
            "Hier ist kein Bauplatz.", "Das Feld ist belegt.", "Der Platz ist zu klein.",
            "Die Flaeche ist zu steil.", "Die Bucht ist zu flach.", "Eine Zufahrt fehlt.",
            "Die Kasse reicht nicht.", "Das Ufer liegt zu weit weg.", "Die Leitung fehlt.",
            "Hier ist das Bauamt zustaendig.", "Dieser Betrieb ist geschlossen.",
            "Die Flaeche liegt ausserhalb der Insel.", "Nur am Wasser moeglich.",
            "Nur an Land moeglich.", "Grenze erreicht.", "Dieser Platz ist reserviert.",
            "Die Verbindung ist unterbrochen.", "Das Gelaende ist uneben.",
            "Dieser Betrieb gehoert jemand anderem.", "Hier gibt es nichts abzureissen.",
            "Auftrag wartet.", "Ein anderer Auftrag laeuft.", "Zurzeit gesperrt.",
            "Falsche Richtung.", "Das Feld ist bereits erschlossen.",
            "Dieser Abschnitt ist geschuetzt.", "Die Auswahl ist unvollstaendig.",
            "Der Platz liegt am Kartenrand.", "Das Bauamt wartet auf die Freigabe.",
            "Bitte einen neuen Standort waehlen.", "Vorgang abgebrochen."
        ),1)
    ],
    "HAUSNAME": [name[:20] for name in BUILDINGS] + ["***"] +
                [f"{name} an der Bucht" for name in BUILDINGS] + ["***"],
    "MODATYP": ["Werbung","Kaiwerbung","Reiseblatt","Plakate","Funkmeldung","Inselpost",
                "Hafenfest","Reisemesse","Buchtmagazin","Wartung","Ohne Termin",
                "Bei Stillstand","Jede Saison","Jedes Halbjahr","Jedes Jahr","Sofort"],
    "MONATE": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(),
    "NACHRICH": ["Inselrundschau"] + [
        f"{headline} {i+1:02d}#" for i in range(90)
        for headline in ("Lagebericht", "Meldung aus der Bucht", "Nachrichten vom Kai")
    ],
    "NAMEN": ["Freies Land", "Mein Betrieb", "Amrum", "Birk", "Caleta", "Dorn",
              "Ebbe", "Fink", "Grote", "Havel", "Ines", "Jaro", "Klint", "Lenz",
              "Moor", "Nebel", "Ostsee", "Priel", "Rabe", "Sande", "Tiden",
              "Ufer", "Voss", "Wiek", ""],
    "SABOTEXT": ["Titel", "Sabotage", "Zurueck", "Abbrechen", "Auftrag", "Ausfuehren"],
    "START": ["", "Neue Insel", "Ablegen", "Farbe", "Gegner", "Anzahl",
              "Freies Spiel", "Wettbewerb", "Aufgaben", "Gelaende", "Inselprofil",
              "Relief", "Flach", "Huegelig", "Bergig", "Keine Fluesse",
              "Ein Fluss", "Mehrere Fluesse", "Inselbetrieb", "", "Bestenliste",
              "Laden", "", "Freies Spiel", "Hafenmeisterei", "Erste Farbe", "Zweite Farbe"],
    "SZENARIO": [
        "Handel an der Mole", "Erhoehe die Ruecklagen des kleinen Hafens.",
        "Volles Gaestebuch", "Fuellen sich die Betten auch ausserhalb der Saison?",
        "Inselkrone", "Verbinde drei Orte mit einer funktionierenden Infrastruktur.",
        "Blick aufs Riff", "Entwickle einen ruhigen Kurort am Wasser.",
        "Wind aus Westen", "Baue einen Stuetzpunkt fuer den Wassersport.",
        "Stille Lagune", "Schuetze die Bucht und halte den Betrieb rentabel.",
        "Inselaufgaben",
    ],
    "UEBERMAP": ["Uebersicht der Insel", "Drehen"],
    "UMENU": ["Betriebsliste","Name","Belegung","Zustand","Ertrag","Sortieren",
              "Vorherige Seite","Naechste Seite","Anzeigen","Alle Betriebe","Schliessen"],
    "WASNUN": ["Karte oeffnen", "Insel anlegen", "Spiel vorbereiten", "Kueste vermessen"],
}

ECONOMY = [
    ("Sprache","D"), ("Wirkungsradius",5), ("Strukturuebersicht",3),
    ("Reparaturfaktor",12), ("Verwaltungsfaktor",8), ("Kreditschritt",75_000),
    ("Kreditgrenze",2_000_000), ("Kreditzinsfaktor",6), ("Startkapital",250_000),
    ("Anheben am Ufer",380), ("Anheben im Inland",750), ("Absenken am Ufer",450),
    ("Absenken im Inland",660), ("Abriss",260), ("Leitungsbau",180),
    ("Palmenentfernung",90), ("Ausgleichskosten",120), ("Fixkosten",500),
    ("Statistikteiler",100),
]
TABLES = {
    "MODATYP": [str(value) for row in ECONOMY for value in row] + ["Statistikmatrix"] +
               [" ".join(str(10 + 3*i + 2*j) for j in range(10)) for i in range(10)] +
               ["Strassenanschluss: Teiler", "12", "Strassenanschluss: Umrechnung",
                "1 2 4 6 9 12", "Verschleiss", "1 3 6", "Kategorien",
                "70 95 125 155 195 232 278 320"],
    "HAUSPREI": [f"{3200+170*i} {450+24*i} {90+7*i}" for i in range(127)],
    "FILENAME": [("TVBILD.BMP", "NHFLUG1.BMP", "NHCLUB1.BMP", "NHHAFEN1.BMP")[i%4]
                 if i%3 == 0 else "kein" for i in range(90)],
    "FILMNAME": [("Sunflow.avi", "Surfwm.avi", "TENNIS.AVI", "Haitauch.avi")[i//23]
                 if i%11 == 0 else "kein" for i in range(90)],
    "SOUNNAME": [("sturm.wav", "surfwm.wav", "ratte.wav", "bigben.wav")[i//23]
                 if i%7 == 0 else "kein" for i in range(90)],
}


CHALLENGES = CAPTIONS["SZENARIO"][::2][:6]
CAPTIONS["HIGHSCOR"] = ["Hafenrekorde", "Schliessen", "Eintrag entfernen", "Inselaufgaben", *CHALLENGES,
                       "Rang", "Betrieb", "Ergebnis", "Datum", "Neues Spiel", "Zurueck"]
CAPTIONS["BAUMENU"] = [
    "Bauamt", "Gaestehaeuser", "Gaststaetten", "Vergnuegen", "Strand", "Hafen", "Verkehr",
    "Versorgung", "Parks", "Sport", "Wasser", "Wahrzeichen", "Inselservice",
    "Bauwerk", "Drehen", "Zurueck", "Weiter", "Lage", "Kosten", "Bauen",
    "Abriss", "Info", "Schliessen", "Auswahl",
]
CAPTIONS["SONSTIGE"] = ["Geldfaktor", "1"] + [
    line for i,label in enumerate((
        "Inselbetrieb", "Spiel verlassen?", "Rueckkehr zum Hafen", "Beenden", "Weiterspielen",
        "DM", "Wind", "Kasse", "Kredit", "Zustand", "Betriebe", "Inselkarte", "Optionen", "Speichern",
        "Laden", "Neues Spiel", "Bauen", "Drehen", "Finanzen", "Nachrichten", "Hilfe",
        "Freies Feld", "Aufgaben", "Pause"
    )) for line in (f"Text {i+1}", label)
] + ["Hinweise"] + [
    f"{action} {item}" for action in ("Anzeigen", "Pruefen", "Waehlen", "Oeffnen", "Schliessen")
    for item in ("Karte", "Kasse", "Hafen", "Bericht", "Bauamt", "Menue", "Liste")
]

grids = [
    ("Scatter odds", 4, 2), ("Scatter radius", 9, 2), ("Central radius", 28, 4),
    ("Central odds", 5, 3), ("Offset central odds", 3, 2), ("Primary polygon count", 3, 1),
    ("Secondary polygon count", 2, 1), ("Primary polygon radius", 17, 2),
    ("Secondary polygon radius", 8, 1), ("Primary polygon jitter", 3, 1),
    ("Secondary polygon jitter", 2, 1),
]
TABLES["MAPERSTE"] = ["Terrain parameters"]
for label,base,step in grids:
    TABLES["MAPERSTE"].extend([" ".join(str(base+step*((x+y)//2)) for x in range(5)) for y in range(5)])
    TABLES["MAPERSTE"].append(label)
del grids

CAPTIONS.update({
    "GELDMENU": ["Finanzamt", "Werbung", "Monatliche Werbung", "Wartungsplan", "Versicherung",
                 "Beitrag", "Kredit", "Kredit aufnehmen", "Tilgen", "Kontostand", "Verfuegbar",
                 "Zinsen", "Kreditgrenze", "Ausgaben", "Einnahmen", "Monat", "Jahr",
                 "Verwaltung", "Lohn", "Reparatur", "Baukosten", "Ueberschuss", "Ruecklage",
                 "Laufende Kosten", "Gesamt", "Bilanz", "Schliessen"],
    "HAUPTSCH": [line for i,text in enumerate(("Inselbetrieb", "Hafen schliessen?", "Beenden",
                                                "Weiterspielen", "Neues Spiel", "Laden", "Speichern"))
                 for line in (f"Feld {i+1} =", text)],
    "OPTIONEN": ["Einstellungen", "Musik an", "Musikpegel", "Effekte an", "Effektpegel",
                 "Meldungen vorlesen", "Sprachpegel", "Spieltempo", "Nachrichten", "Betrieb",
                 "Wettbewerb", "Wetter", "Veranstaltungen", "Kartenansicht", "Besitz",
                 "Schaeden", "Ohne Markierung", "Automatik", "Monatsbilanz zeigen",
                 "Auktionen melden", "Hinweise", "Bewegte Figuren", "Schwierigkeit koppeln",
                 "Fertig", "Rekorde", "Mitwirkende"],
})

ACTIONS = (
    ("Pool sperren","SAPIRANH.BMP","Der Bademeister meldet ein Problem."),
    ("Ruf stoeren","SARUF.BMP","Am Kai haengt ein falsches Flugblatt."),
    ("Hafen blockieren","SASTRASS.BMP","Eine Lieferung versperrt die Zufahrt."),
    ("Lager pruefen","SARATTE.BMP","Im Vorratsraum beginnt eine Kontrolle."),
    ("Baustelle sperren","SASPRENG.BMP","Das Bauamt haelt die Arbeit an."),
    ("Warnflagge","SAHAITAU.BMP","Die Wache ruft alle Badenden ans Ufer."),
    ("Bad schliessen","SAOELAUF.BMP","Am Ufer laeuft eine Reinigung."),
    ("Zugang sperren","SASTURM.BMP","Der Weg zum Anleger ist gesperrt."),
    ("Betrieb anhalten","SASTINK.BMP","Der Hausdienst untersucht eine Stoerung."),
)
CAPTIONS["SABOTAGE"] = ["Ziel", "Aufwand"] + [
    line for i,(title,image,description) in enumerate(ACTIONS)
    for line in (title,image,description,"Der Auftrag kostet Geld.",str(900+250*i),
                 "".join(f"{v:5d}" for v in (i+1,i+2,-1,-1,-1,-1)))
]
CAPTIONS["INFOBOX"] = ["Daten zum Betrieb"] + [
    line for title in ("Name","Art","Besitz","Besucher","Belegung","Zustand","Ertrag","Baukosten",
                       "Kredit","Zufahrt","Wasser","Strom","Pflege","Werbung","Kapazitaet","Hoehe","Region")
    for line in (title,"")
] + ["Details"] + [
    "Unterkunft", "Essen", "Freizeit", "Land", "Wasser", "Verkehr", "Versorgung", "Kultur", "Natur", "Sonstiges",
    "", "", "",
    "Resort","Hafen","Wiese","Strand","Insel","Kanal","Riff","Promenade",
    "", "", "",
    "Mehr","Weniger","Plan","Markieren","Karte","Kosten","Details","Hilfe","Schliessen",
    "", "",
    "Hotel","Cafe","Bad","Kai","Garten","Pension","Tour","Park","Boot","Kiosk",
]
CAPTIONS["SCHLUSS"] = [
    "Saisonende", "Schlussbilanz", "Die Aufgabe ist erfuellt.", "Die Aufgabe bleibt offen.",
    "Wertung ausgesetzt.",
] + [f"{name}: Ziel erfuellt." for name in ("Freies Spiel","Tutorial",*CHALLENGES)] + [
    f"{name}: Saison geschlossen." for name in ("Freies Spiel","Tutorial",*CHALLENGES)
] + ["Ertrag","Kasse","Besucher","Wertung","Bericht","Auswertung",
     "Weitere Saison","Schliessen","Zurueck","Insel wechseln","Ende"]

TABLES["SOUNDDAT"] = ["brandung", "moew2", "hupe"]
TABLES["COMPBAU"] = [" ".join(str(1+(row*7+i)%120) for i in range(5))+" -1 -1" for row in range(13)]
