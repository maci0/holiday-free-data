// Names and groupings the pack's own tables do not hold.
import { say } from "./language.js";

// In a table of groups, the names of the groups and titles are texts. The keys within a group are file names.
const titles = (names) => Object.fromEntries(Object.entries(names).map(([file, title]) => [file, say(title)]));
const grouped = (groups) => Object.fromEntries(Object.entries(groups).map(([group, names]) => [say(group), titles(names)]));

export const landmarks = [
  { id: 29, name: "Moai statues", picture: "oster", triptych: "moai" },
  { id: 30, name: "Stonehenge", picture: "stone", triptych: "stone-circle" },
  { id: 60, name: "Eiffel Tower", picture: "eifel", triptych: "lattice-tower" },
  { id: 35, name: "Statue of Liberty", picture: "frei", triptych: "liberty-statue" },
  { id: 37, name: "Leaning Tower of Pisa", picture: "schief", triptych: "leaning-tower" },
  { id: 108, name: "Great Sphinx", picture: "sphinx", triptych: "sphinx" },
  { id: 125, name: "Maya Pyramid", picture: "pyrami", triptych: "pyramid" },
  { id: 126, name: "Brandenburg Gate", picture: "branden", triptych: "brandenburg-gate" },
  { id: 110, name: "Big Ben", picture: "bigben", triptych: "clock-tower" },
].map((landmark) => ({ ...landmark, name: say(landmark.name) }));

export const filmSubjects = grouped({
  Openings: {
    titel: "The pilot arrives",
    sunflow: "Studio opening",
  },
  News: {
    haitauch: "A dive off the beach",
    miss: "The contestant",
    oel: "Soap on the avenue",
    piranhas: "Piranhas",
    pleite: "The puzzled beachgoer",
    ratten: "Rats at the hotel",
    saufbier: "Beer break at the building site",
    spreng: "The suitcase in the hall",
    stink: "The green fumes",
    surfwm: "Windsurfing championship",
    tennis: "Clay-court rally",
    tuschel: "A quiet tip",
  },
  Endings: {
    abende: "A pilot’s farewell",
    abgeld: "A dive into gold",
    abking: "The island crown",
    ableute: "A flyover at the beach",
    abluxus: "Through town in a convertible",
    aboeko: "Under the palms",
    abpleite: "The money daydream",
    abrente: "Retirement on the porch",
    absurfer: "Windsurfers on the horizon",
    abbbonly: "Guesthouse arrival",
    abcamper: "The island campsite",
    abchalle: "The beachside meeting",
    abfries: "The farmer and the cow",
    abhurry: "High-score bulletin",
    abprwund: "Visitors at the stone heads",
  },
});
export const filmNames = Object.assign({}, ...Object.values(filmSubjects));

// Catalogue spelling, which the address keeps.
export const filmFiles = {
  titel: "Titel.avi", sunflow: "Sunflow.avi", haitauch: "Haitauch.avi", miss: "Miss.avi", oel: "Oel.avi",
  piranhas: "Piranhas.avi", pleite: "Pleite.avi", ratten: "Ratten.avi", saufbier: "Saufbier.avi", spreng: "Spreng.avi",
  stink: "Stink.avi", surfwm: "Surfwm.avi", tennis: "TENNIS.AVI", tuschel: "Tuschel.avi", abende: "Abende.avi",
  abgeld: "Abgeld.avi", abking: "Abking.avi", ableute: "Ableute.avi", abluxus: "Abluxus.avi", aboeko: "Aboeko.avi",
  abpleite: "Abpleite.avi", abrente: "ABRENTE.AVI", absurfer: "Absurfer.avi", abbbonly: "ABBBonly.avi",
  abcamper: "ABCamper.avi", abchalle: "ABChalle.avi", abfries: "ABFries.avi", abhurry: "ABHurry.avi", abprwund: "ABPRWund.avi",
};

export const resortTour = titles({
  estuary: "Coastal estuary",
  sailing: "Sailing the bay",
  reef: "Reef garden",
  lagoon: "Lagoon landing",
  terrace: "Reef terrace",
  ferry: "Closing ferry",
  coastal_title: "Coastal title",
  aerial: "Morning aerial",
  port: "Grand port",
  grass_strip: "Grass airfield",
  flyby: "Airstrip flyby",
  crossing: "Bay crossing",
  airstrip_title: "Airstrip title",
});

// In the order of the sleeves, which join into one coastline.
export const records = [
  { file: "HOLIDAY", title: "Cast Off", style: "Steel drums and marimba calypso in C", seconds: 145, note: "The flute takes the harbor theme, two flutes answer the steel drums, and the surf closes it." },
  { file: "CUBAN", title: "Market Steps", style: "Son montuno in C minor, terrace theme in C major", seconds: 350, note: "Piano, vibraphone and low flute take turns before a strolling mambo rises a tone." },
  { file: "UKANCHI", title: "On the Headland", style: "Kalimba, balafon and pan flute in A mixolydian", seconds: 386, note: "A few voices hum the last theme in B, then C, over the same hand drums." },
  { file: "SAMBA", title: "Saturday on the Strand", style: "Swung samba with a full batucada", seconds: 389, note: "Piano and tenor sax solos, then voices and flute share the tune in D." },
  { file: "FLOATIN'", title: "Glasswater", style: "Deep house in A minor and F", seconds: 396, note: "A whale answers the ocarina in the dive, and a falling sub bass opens the last theme." },
  { file: "DUB", title: "After the Last Boat", style: "Dub reggae in D minor with played echoes", seconds: 327, note: "Twice the desk mutes the band and leaves bass, drums and echoes." },
  { file: "ANOTRIAN", title: "Morning Ferry", style: "Jazz funk in G minor", seconds: 263, note: "The fretless bass sings over the vamp, then flute, electric piano and vibes take a turn each." },
  { file: "GEWONN", title: "Flags Above the Harbor", style: "Brass call, then steel drums and kalimba in C", seconds: 91, note: "Piano and steel drums trade phrases before everyone plays the tune." },
  { file: "PLEITE", title: "Empty Quay", style: "Honky-tonk piano and muted trumpet in A minor", seconds: 102, note: "The clarinet laments over accordion and cello, and a telephone goes unanswered." },
  { file: "ENDELOOP", title: "Lamps Along the Pier", style: "Piano and steel drums in C", seconds: 183, note: "The title theme on steel drums and piano, then a curtain call of six other tunes from the set." },
].map((record) => ({ ...record, title: say(record.title), style: say(record.style), note: say(record.note) }));

// The soundfonts of the jukebox. The year is roughly the time whose sound a font stands for, not its release.
export const sounds = [
  { id: "chiptune", year: 1985, name: "Chiptune", about: "The plain waves of an 8-bit console, from Chiptune Soundfont 4.0." },
  { id: "piconica", year: 1985, name: "Piconica 8-bit", about: "The Android app Piconica as a soundfont, by William Borges dos Santos." },
  { id: "opl2", year: 1987, name: "AdLib OPL2", about: "FM tones of the AdLib card, from the soundfont OPL-2 FM v2 FAT." },
  { id: "sc-55", year: 1991, name: "Roland SC-55", about: "Samples of the Sound Canvas, a module many games of the time were scored for." },
  { id: "opl3", year: 1992, name: "AdLib OPL3", about: "FM tones of the Yamaha YMF262, from OPL-3 FM 128M by Zandro Reveille." },
  { id: "ultrasound", year: 1992, name: "Gravis Ultrasound", about: "The patches that came with the Gravis card, converted to a soundfont." },
  { id: "mario-paint", year: 1992, name: "Mario Paint", about: "The composer’s icons in Nintendo’s Mario Paint, from the soundfont of Super Mario Paint." },
  { id: "s-yxg50", year: 1997, name: "Yamaha S-YXG50", about: "Yamaha’s software synthesizer for Windows, as a soundfont." },
  { id: "airfont", year: 1999, name: "Airfont 380", about: "Airfont 380 Final by Milton Paredes, MPJ Factory." },
  { id: "jv-1010", year: 1999, name: "Roland JV-1010", about: "The General MIDI bank of the Roland module, sampled by Thomas K." },
  { id: "fluidr3", year: 2000, name: "FluidR3", about: "Fluid R3 GM by Frank Wen, which also plays the pack’s own recordings." },
  { id: "generaluser", year: 2000, name: "GeneralUser GS", about: "GeneralUser GS 2.0.3 by S. Christian Collins." },
  { id: "windows", year: 2001, name: "Windows XP", about: "The Roland set of 1996 that Windows plays MIDI files with." },
  { id: "windows-spessa", year: 2001, name: "Windows XP, SpessaSynth", about: "The same Roland set, converted by SpessaSynth instead." },
  { id: "sgm", year: 2003, name: "SGM", about: "SGM V2.01 by David Shan." },
  { id: "arachno", year: 2010, name: "Arachno", about: "Arachno SoundFont 1.0 by Maxime Abbey." },
  { id: "timbres", year: 2021, name: "Timbres of Heaven", about: "Timbres of Heaven 4.00 by Don Allen." },
];

export const effectGroups = grouped({
  "Building site": {
    HAMMER: "Hammer", SAEGE: "Hand saw", KREISSE: "Circular saw", PRESSL: "Jackhammer", KRANKU: "Crane winch",
    KLONGA8B: "Building placed", STRASB8B: "Road laid", ABRIS18B: "Demolition", CRASHKU1: "Collapse",
  },
  "On the move": {
    HUPE: "Car horn", HUPE3: "Truck horn", BREMS8B: "Tire squeal", CHIKLI8B: "Bicycle bell", BIKE38B: "Double bell",
    HUBLOP8B: "Helicopter", FLIEGST2: "Plane overhead", NEBEL48B: "Harbor horn",
  },
  "Coast and wildlife": {
    BRANDUNG: "Surf", MOEW2: "Herring gull", DUCK8B: "Ducks", WAAL: "Humpback whale", ELEFANT: "Elephant", LOEWE8B: "Lion",
  },
  "Out and about": {
    DISCO: "Disco", PUTT: "Mini golf putt", "HOLE-IN": "Hole in one", PAYEDIT2: "Payment", KLAERKU: "Sewage pump",
    ELEKTRIZ: "Power station", EXPLOKU1: "Small blast", EXPLOKU2: "Large blast",
  },
  "At the desk": {
    NEWSKURZ: "News chime", AUKHA8B: "Auction gavel", AUF8B: "Window opens", ZU8B: "Window closes",
    BUTTHI8B: "High button", BUTTMI8B: "Middle button", BUTTLO8B: "Low button", CLICLA8B: "Latch",
  },
});

export const fleet = [
  "Harbor ferry", "Coastal boat", "Ocean liner", "Tracked crane", "Violet airliner", "Small plane", "Red airliner", "Red car", "Taxi",
  "Red limousine", "Magenta limousine", "Surf wagon", "Pickup", "Helicopter", "Helicopter, second rotor frame", "Orange windsurfer",
  "Blue windsurfer", "Cyclist in blue", "Cyclist in red",
].map((name) => say(name));

export const swatches = [
  ["grass", "Grass", "art/grass.webp", "8192 × 4096"],
  ["sand", "Beach", "art/coast.webp", "8192 × 2048"],
  ["rock", "Volcanic rock", "art/coast.webp", "8192 × 2048"],
  ["water", "Lagoon", "art/terrain-materials.webp", "1536 × 1024"],
  ["enamel", "Enamel title bar", "art/title-enamel.webp", "8192 × 512"],
  ["walnut", "Walnut", "art/marquetry.webp", "8192 × 1024"],
  ["brass", "Brass and amber", "art/marquetry.webp", "8192 × 1024"],
  ["steel", "Brushed controls", "art/control-materials.webp", "8192 × 4096"],
].map(([file, name, ...rest]) => [file, say(name), ...rest]);

// Every sheet the site links to, by what it shows.
export const sheets = Object.fromEntries(Object.entries({
  "Buildings": [
    ["Island buildings", "resort-buildings"], ["Villas and hotels", "island-lodgings"], ["Lodging and transport", "resort-renders"],
    ["Restaurants and shops", "commercial-buildings"], ["Dining", "dining-facilities"], ["Shops", "shop-facilities"],
    ["Leisure venues", "leisure-facilities"], ["Sports and gardens", "sports-facilities"], ["Landscaping", "landscape-features"],
    ["Businesses and utilities", "island-enterprises"], ["Utilities", "island-services"], ["Event venues", "island-events"],
    ["Ports", "island-ports"], ["Piers and towers", "port-renders"], ["Airport terminals", "airport-terminals"],
    ["Airfields", "airfield-terminals"], ["Runways", "airfield-layouts"], ["Bridges", "bridges"], ["Campsites", "dune-campsite"],
    ["Surf rental", "surf-rental"], ["Nine landmarks", "landmark-renders"],
  ],
  "Nature and people": [
    ["Palms", "palm-renders"], ["Flowering cactus", "cactus"], ["Young palms", "palm-saplings"], ["Grass", "grass"],
    ["Beach and rock", "coast"], ["Terrain tiles", "terrain-tiles"], ["Beach scenes", "island-visitors"],
    ["Transport", "fleet-renders"], ["Island airstrip", "airstrip"],
  ],
  "Animation": [
    ["Cranes, slides and lights", "venue-renders"], ["Resort animations", "resort-animations"],
    ["Wildlife and machinery", "utility-wildlife-animations"], ["Tennis and marine life", "island-activities"],
  ],
  "Interface": [
    ["52 icons", "menu-symbols"], ["Icon renders", "menu-renders"], ["Control materials", "control-materials"],
    ["Walnut and brass", "marquetry"], ["Enamel title bar", "title-enamel"], ["Scroll rail", "scroll-rail"], ["Medals", "medals"],
    ["Font master", "font-atlas"],
  ],
}).map(([group, entries]) => [say(group), entries.map(([name, file]) => [say(name), file])]));

// file, label, language, width, height. The first view is the print on the wall.
const view = (file, label, language, width = 640, height = 480) => ({ file, label: say(label), language, width, height });
export const scenes = [
  { group: "island", title: "Nine landmarks", alt: "Nine landmarks in a clearing, with the Eiffel Tower between the Maya Pyramid and the Statue of Liberty", big: true,
    views: [view("hd-landmarks-2x-de.png", "2× map", "German", 1920, 1080), view("hd-landmarks-de.png", "1× map", "German", 1280, 720), view("landmarks.png", "Native", "English")],
    links: [["Landmark models", "?landmark=35"], ["Maya Pyramid", "?landmark=125"]] },
  { group: "island", title: "Shops and rentals", alt: "A bicycle rental kiosk, a jeweller with a pink gemstone roof and a champagne bar above the disco and theatre",
    views: [view("hd-shops-en.webp", "2× map", "English", 1280, 720), view("shops-en.png", "Native", "English")],
    links: [["Bicycle rental", "?asset=GFXHAUS5.BMP"], ["Shops", "?asset=GFXHAUS1.BMP"]] },
  { group: "island", title: "Resort crossing", alt: "A road connects the ferry pier to a river crossing between beach shops and the Eiffel Tower", big: true,
    views: [view("hd-resort-de.webp", "2× map", "German", 1920, 1080), view("resort-en.webp", "Native", "English"), view("hd-resort-4k-en.webp", "4K", "English", 3840, 2160)] },
  { group: "windows", title: "Bay Resort ledger", alt: "The finance window compares two periods above the tennis courts and coastline of Bay Resort",
    views: [view("win32-ledger-4k-en.webp", "4K", "English", 3840, 2160)], note: "Win32 build" },
  { group: "island", title: "Entertainment", alt: "Casino with a roulette wheel on its roof, video arcade, theatre, disco and three beach facilities",
    views: [view("hd-leisure-en.webp", "2× map", "English", 1920, 1080), view("leisure-en.png", "Native", "English")],
    links: [["Seven models", "art/leisure-facilities.webp"]] },
  { group: "island", title: "Sports and gardens", alt: "Football pitch, pondside park, tennis court, pool and miniature golf course",
    views: [view("hd-recreation-de.webp", "2× map", "German", 1920, 1080), view("sports-facilities.png", "Native", "German")],
    links: [["Tennis film", "?asset=TENNIS.AVI"]] },
  { group: "island", title: "Coastal garden", alt: "Red cactus flowers, sprouting coconuts and palm trees beside the beach courts", big: true,
    views: [view("cactus-2x-en.png", "2× map", "English", 1280, 720), view("cactus-en.png", "Native", "English")],
    links: [["Plant sprites", "?asset=GFXPALM2.BMP"], ["4096 px cactus", "art/cactus.webp"], ["Young palms", "art/palm-saplings.webp"]] },
  { group: "island", title: "Estuary beach", alt: "Three tent styles, deckchairs, parasols and a sandcastle by the river mouth",
    views: [view("estuary-beach-2x-en.png", "2× map", "English", 1280, 720), view("estuary-beach-en.png", "Native", "English")],
    links: [["Campsites", "art/dune-campsite.webp"], ["Beach scenes", "art/island-visitors.webp"]] },
  { group: "island", title: "Bay Resort", alt: "Blue tennis court, cabins and roads at double map scale in Bay Resort",
    views: [view("hd-map-2x-en.png", "2× map", "English", 1280, 720), view("hd-bay-en.png", "1× map", "English", 1280, 720),
      view("hd-map-2x-4k-en.png", "4K, 2× map", "English", 3840, 2160), view("hd-bay-4k-en.png", "4K, 1× map", "English", 3840, 2160)],
    links: [["Toolbar", "?asset=BUTTOFF.BMP"]] },
  { group: "island", title: "River Gardens", alt: "Fountains, flower beds and a river crossing at double map scale in River Gardens", big: true,
    views: [view("hd-map-2x-de.png", "2× map", "German", 1280, 720), view("hd-gardens-de.png", "1× map", "German", 1280, 720)],
    links: [["Garden artwork", "?asset=GFXHAUS6.BMP"]] },
  { group: "island", title: "Estuary", alt: "A river crosses grass and sand to meet the surf",
    views: [view("hd-estuary-en.png", "1280 × 720, 24-bit", "English", 1280, 720), view("island-estuary-en.png", "Native, 256 colors", "English"), view("island-estuary-de.png", "Earlier build", "German")],
    links: [["Terrain gallery", "?asset=GFXGROUN.BMP"]] },
  { group: "island", title: "Queen’s Resort", alt: "Queen’s Resort and the Marine Club beside a river bend",
    views: [view("hd-resort-en.png", "1× map", "English", 1280, 720)], links: [["Building gallery", "?asset=GFXHAUS1.BMP"]] },
  { group: "island", title: "Seaside villas", alt: "Seaside villas, a tennis stadium, restaurant and boat landing",
    views: [view("hd-villas-en.png", "1× map", "English", 1280, 720)], links: [["Villas and hotels", "art/island-lodgings.webp"]] },
  { group: "island", title: "Terrace hotels", alt: "Eight-storey Terrace Hotels with balconies in the English game",
    views: [view("terrace-hotels.png", "Native", "English"), view("hd-hotels-en.png", "Earlier 1× map", "English", 1280, 720)],
    links: [["Full renders", "art/resort-renders.webp"], ["Road and river tiles", "?asset=GFXGROUN.BMP"]] },
  { group: "island", title: "Westwind coast", alt: "Windsurfers along a row of beach huts in the German HD game",
    views: [view("hd-coast-de.png", "1× map", "German", 1280, 720), view("island-coast-en.png", "Native", "English")],
    links: [["8K beach and rock", "art/coast.webp"]] },
  { group: "island", title: "Island parks", alt: "Flower gardens, fountains and a red footbridge over a lily pond in the English game", views: [view("island-parks.png", "Native", "English")] },
  { group: "island", title: "Island hills", alt: "Sunlit and shaded grass slopes forming hills in the English game window",
    views: [view("island-hills.png", "Native", "English")], links: [["8K grass", "art/grass.webp"]] },
  { group: "island", title: "Ferry pier", alt: "A pier and construction sites on the beach in the English game",
    views: [view("ferry-pier.png", "Native", "English")], links: [["Palm renders", "art/palm-renders.webp"]] },
  { group: "island", title: "Island runway", alt: "A runway and the island management toolbar in the German game", views: [view("island-runway.png", "Native", "German")] },
  { group: "windows", title: "Auction house", alt: "Bidding for the Statue of Liberty at the auction house", note: "Auctions scheduled early for the capture",
    views: [view("auction-en.png", "Native", "English"), view("auction-de.png", "Native", "German"), view("hd-auction-4k-en.webp", "4K", "English", 3840, 2160)] },
  { group: "windows", title: "Island Dispatch", alt: "The news presenter reports a resort takeover", note: "The German report was scheduled early",
    views: [view("news-en.png", "Native", "English"), view("news-de.png", "Native", "German"), view("hd-news-4k-de.webp", "4K", "German", 3840, 2160)] },
  { group: "windows", title: "Finances", alt: "Statement of income and expenses with the finance toolbar in English",
    views: [view("finance-en.png", "Native", "English"), view("hd-ledger-en.png", "Win16 HD at 2×", "English", 1920, 1080), view("hd-finance-en.png", "Win32 HD text", "English", 896, 770)],
    links: [["Try the game font", "?font"], ["8K title bar", "art/title-enamel.webp"]] },
  { group: "windows", title: "Cash position", alt: "Cash history for competing companies on the finance chart",
    views: [view("cash-en.png", "Native", "English"), view("hd-cash-de.png", "HD at 1×", "German", 1600, 1024), view("hd-cash-en.png", "HD at 2×", "English", 1920, 1080)] },
  { group: "windows", title: "Hotel construction", alt: "Terrace Hotel preview with a lighthouse engraving in the construction menu",
    views: [view("construction-en.png", "Native", "English"), view("construction-de.png", "Native", "German"), view("hd-construction-en.webp", "HD", "English", 1920, 1080), view("hd-construction-de.webp", "Shops in HD", "German", 1920, 1080)] },
  { group: "windows", title: "Island challenges", alt: "The list of twelve challenges on the start screen",
    views: [view("scenarios-en.png", "Native", "English"), view("hd-challenges-de.png", "Win16 HD text", "German", 1000, 668)] },
  { group: "windows", title: "Island overview", alt: "Island overview and map layer controls in English", views: [view("overview-en.png", "Native", "English")] },
  { group: "windows", title: "Business directory", alt: "German directory showing bungalow occupancy, condition and earnings", views: [view("directory-de.png", "Native", "German")] },
  { group: "windows", title: "Settings", alt: "German sound, news and map settings over a grassy hillside",
    views: [view("options-de.png", "Native", "German")], links: [["Brushed rail", "art/scroll-rail.webp"]] },
  { group: "windows", title: "Sabotage menu", alt: "Piranha preview with eligible buildings and price in German", views: [view("sabotage-de.png", "Native", "German")] },
  { group: "windows", title: "File menu", alt: "A selected save in the German file menu", views: [view("files-de.png", "Native", "German")] },
  { group: "windows", title: "West wind records", alt: "A saved West wind score in the English records table",
    views: [view("records-en.png", "Native", "English")], links: [["Medals", "art/medals.webp"]] },
  { group: "results", title: "West wind results", alt: "West wind victory and saved score", views: [view("west-wind-en.png", "Native", "English"), view("west-wind-de.png", "Native", "German")] },
  { group: "results", title: "Pier trade results", alt: "Pier trade victory and saved score", views: [view("pier-trade-en.png", "Native", "English"), view("pier-trade-de.png", "Native", "German")] },
  { group: "results", title: "Guest book results", alt: "Guest book victory and saved score", views: [view("guest-book-en.png", "Native", "English"), view("guest-book-de.png", "Native", "German")] },
  { group: "results", title: "Island crown results", alt: "Island crown victory and saved score", views: [view("island-crown-en-victory.png", "Native", "English"), view("island-crown-de-victory.png", "Native", "German")] },
  { group: "results", title: "Reef view results", alt: "Reef view victory and saved score", views: [view("reef-view-en.png", "Native", "English"), view("reef-view-de.png", "Native", "German")] },
  { group: "results", title: "Still lagoon results", alt: "Still lagoon victory and saved score", views: [view("still-lagoon-en.png", "Native", "English"), view("still-lagoon-de.png", "Native", "German")] },
  { group: "results", title: "The headland results", alt: "The headland victory and saved score", views: [view("headland-victory.png", "Native", "English")] },
  { group: "results", title: "Dune camp results", alt: "Dune camp victory and saved score", views: [view("dune-camp-victory.png", "Native", "English")] },
  { group: "results", title: "Pier café results", alt: "Pier café victory and saved score", views: [view("pier-cafe-victory.png", "Native", "English")] },
  { group: "results", title: "Word travels results", alt: "Word travels victory and saved score", views: [view("word-travels-victory.png", "Native", "English")] },
  { group: "results", title: "Turning tide results", alt: "Turning tide victory and saved score", views: [view("turning-tide-victory.png", "Native", "English")] },
  { group: "results", title: "The far shore results", alt: "The far shore victory and saved score", views: [view("far-shore-victory.png", "Native", "English")] },
].map(({ title, alt, note, links = [], ...scene }) => ({
  ...scene, title: say(title), alt: say(alt), note: note && say(note), links: links.map(([name, target]) => [say(name), target]),
}));

const auctions = Object.fromEntries(landmarks.flatMap(({ name, picture }) => [["", say("{name}, open", { name })], ["v", say("{name}, up for auction", { name })], ["n", say("{name}, under construction", { name })]].map(([end, title]) => [(picture + end).toUpperCase(), title])));
const pictureNames = titles({
  AUKTBILD: "Auction studio", TVBILD: "Television studio", GFXGROUN: "Terrain, roads and rivers", GFXPALM2: "Palms and plants",
  BUTTOFF: "Toolbar", FONT: "Game font", HOLIDA1A: "Program icon", INSTALL: "Installer icon", GFXHAUS9: "Landmarks, lodgings and piers",
});
const effectNames = Object.assign({}, ...Object.values(effectGroups));
export const lines = new Map();

// The name people use for a catalogue entry, where it has one.
export function titleOf({ path, kind, edition }) {
  const [folder, file = folder] = path.split("/");
  const name = file.replace(/\.[^.]+$/, "");
  if (kind === "avi") return filmNames[name.toLowerCase()];
  if (kind === "mid") return records.find((record) => record.file === name)?.title;
  if (kind === "wav") return folder.startsWith("SOUND") ? effectNames[name] : lines.get(`${edition}/${path}`);
  return auctions[name] || pictureNames[name];
}
