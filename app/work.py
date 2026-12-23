"""What characters do for a living, to go with the country they live in. A * marks work that is of our time: not for a theme of long ago."""
import random

ANY = ("baker", "carpenter", "gardener", "tailor", "bookbinder", "clockmaker", "potter", "innkeeper", "translator", "beekeeper", "map maker", "librarian*", "photographer*", "nurse*", "architect*", "pilot*", "chef", "florist", "vet*", "journalist*")
JOBS = {
    "England": ("tea blender", "thatcher", "pub landlord", "antiques dealer*", "rose grower", "cheesemonger", "lighthouse keeper", "taxi driver*", "canal boat captain", "crime novelist*", "saddle maker"),
    "Scotland": ("whisky distiller", "kilt maker", "sheep farmer", "bagpipe maker", "ghillie", "castle guide*", "tweed weaver", "mountain rescuer*", "oyster farmer", "ferry captain*"),
    "Wales": ("sheep farmer", "slate worker", "choir conductor", "harp maker", "mountain railway driver*", "coracle builder", "love spoon carver", "surf instructor*"),
    "Ireland": ("harp maker", "pub landlord", "horse trainer", "storyteller", "wool weaver", "stone mason", "cheesemaker", "fiddle player", "game designer*"),
    "France": ("perfumer", "pastry chef", "winemaker", "cheesemaker", "fashion designer*", "bookseller", "glassblower", "oyster farmer", "lavender farmer", "museum curator*", "milliner"),
    "Germany": ("brewer", "toolmaker", "organ builder", "pretzel baker", "car engineer*", "clockmaker", "forester", "instrument maker", "sound engineer*", "toy maker"),
    "Netherlands": ("tulip grower", "miller", "bicycle mechanic*", "cheesemaker", "canal boat captain", "diamond cutter", "water engineer*", "ship builder", "graphic designer*"),
    "Belgium": ("chocolatier", "lace maker", "brewer", "comic book artist*", "waffle baker", "diamond cutter", "tapestry weaver", "interpreter*"),
    "Portugal": ("tile painter", "cork harvester", "fado singer", "fisher", "port winemaker", "surf instructor*", "custard tart baker", "tram driver*", "guitar maker"),
    "Spain": ("flamenco dancer", "guitar maker", "olive farmer", "winemaker", "tapas chef", "fan painter", "saffron grower", "architect*", "horse trainer"),
    "Italy": ("violin maker", "gelato maker", "mosaic artist", "shoemaker", "opera singer", "coffee roaster", "marble sculptor", "winemaker", "car designer*", "pasta maker", "gondola builder"),
    "Monaco": ("yacht captain*", "race engineer*", "jeweller", "perfumer", "hotel manager*", "harbour master", "ballet dancer"),
    "Switzerland": ("watchmaker", "chocolatier", "mountain guide", "cheesemaker", "ski instructor*", "alphorn maker", "train conductor*", "music box maker", "botanist"),
    "Austria": ("pastry chef", "piano maker", "mountain guide", "waltz teacher", "ski instructor*", "salt miner", "coffee house owner", "glassblower", "violinist"),
    "Czechia": ("glassblower", "puppet maker", "brewer", "bridge painter", "clockmaker", "animator*", "garnet jeweller", "bookbinder"),
    "Poland": ("amber jeweller", "salt miner", "dumpling chef", "stained glass maker", "game developer*", "pianist", "gingerbread baker", "mountain guide"),
    "Romania": ("wood carver", "shepherd", "icon painter", "castle guide*", "plum brandy distiller", "software developer*", "pottery painter", "beekeeper"),
    "Greece": ("olive farmer", "fisher", "marble sculptor", "archaeologist*", "sponge diver", "ship captain", "honey maker", "potter", "sandal maker"),
    "Estonia": ("software developer*", "marzipan maker", "choir conductor", "wool knitter", "bog guide*", "wood carver", "blacksmith"),
    "Sweden": ("furniture designer*", "music producer*", "crystal glassblower", "forester", "cinnamon bun baker", "boat builder", "dog sled driver", "wooden horse carver"),
    "Norway": ("fisher", "fjord guide*", "boat builder", "ski maker", "dog sled driver", "reindeer herder", "marine biologist*", "fiddle maker", "northern lights photographer*"),
    "Iceland": ("wool knitter", "horse trainer", "volcano scientist*", "fisher", "glacier guide*", "storyteller", "greenhouse tomato grower*", "whale watching captain*"),
    "Finland": ("sauna builder", "game developer*", "glass designer*", "reindeer herder", "forester", "knife maker"),
    "Denmark": ("candle maker", "furniture designer*", "pastry chef", "windmill engineer*", "silversmith", "toy designer*", "boat builder"),
    "USA": ("jazz musician", "park ranger*", "diner owner*", "rancher", "film editor*", "blues singer", "storm chaser*", "pie baker", "firefighter*", "guitar maker", "saddle maker", "astronomer", "railroad engineer"),
    "Canada": ("maple syrup maker", "park ranger*", "ice hockey coach*", "ice sculptor", "lumberjack", "canoe builder", "bush pilot*", "fur hat maker", "wildlife biologist*"),
    "Mexico": ("silversmith", "mariachi musician", "chocolate maker", "mural painter", "agave farmer", "pottery painter", "taco chef", "archaeologist*", "weaver"),
    "Cuba": ("cigar roller", "salsa dancer", "classic car mechanic*", "bolero singer", "drum maker", "sugar cane farmer", "ballet dancer", "fisher"),
    "Jamaica": ("reggae musician*", "coffee grower", "sprint coach*", "drum maker", "fisher", "jerk chef", "sound system builder*", "diver"),
    "Bahamas": ("diver", "boat captain", "conch fisher", "straw weaver", "marine biologist*", "rum distiller", "shell jeweller"),
    "Brazil": ("samba dancer", "coffee grower", "football coach*", "capoeira master", "carnival costume maker", "botanist", "gemstone cutter", "surf instructor*"),
    "Argentina": ("tango dancer", "gaucho", "winemaker", "leather worker", "grill chef", "polo horse trainer", "bookseller", "glacier guide*"),
    "Peru": ("alpaca wool weaver", "mountain guide", "potato farmer", "ceviche chef", "archaeologist*", "silversmith", "pan flute maker", "cocoa farmer"),
    "South Africa": ("safari guide*", "winemaker", "bead artist", "penguin keeper*", "geologist*", "jazz singer", "protea grower", "wildlife vet*"),
    "Nigeria": ("film director*", "drum maker", "textile dyer", "afrobeat musician*", "bronze caster", "fashion designer*", "spice trader", "software developer*"),
    "Kenya": ("safari guide*", "tea grower", "marathon coach*", "basket weaver", "wildlife ranger*", "coffee grower", "bead artist", "soapstone carver"),
    "Morocco": ("carpet weaver", "spice trader", "lantern maker", "tile maker", "leather tanner", "mint tea seller", "desert guide", "argan oil maker"),
    "Egypt": ("archaeologist*", "papyrus maker", "felucca captain", "perfume oil trader", "coppersmith", "date farmer", "oud player", "museum curator*"),
    "Jordan": ("desert guide", "mosaic artist", "archaeologist*", "sand bottle artist", "coffee roaster", "camel breeder", "silversmith"),
    "Oman": ("frankincense trader", "dhow builder", "pearl diver", "camel breeder", "silversmith", "date farmer", "falcon trainer"),
    "Turkey": ("carpet weaver", "coffee roaster", "tile painter", "balloon pilot*", "baklava baker", "lamp maker", "ferry captain*", "spice trader", "oud maker"),
    "India": ("tea grower", "spice trader", "silk weaver", "sitar maker", "film choreographer*", "software developer*", "block printer", "yoga teacher", "jeweller", "train driver*"),
    "Nepal": ("mountain guide", "singing bowl maker", "tea grower", "yak herder", "wood carver", "paper maker", "trekking cook"),
    "China": ("tea master", "calligrapher", "silk weaver", "porcelain painter", "lantern maker", "dim sum chef", "electronics engineer*", "kite maker", "herbalist", "film stunt performer*"),
    "Philippines": ("jeepney painter*", "dive guide*", "pearl diver", "boat builder", "nurse*", "halo-halo maker", "weaver", "singer", "coconut grower"),
    "Thailand": ("street food cook", "orchid grower", "silk weaver", "umbrella painter", "dive guide*", "boxing trainer", "puppet maker", "long boat pilot"),
    "Vietnam": ("lantern maker", "pho cook", "silk tailor", "coffee grower", "potter", "rice farmer", "lacquer painter", "motorbike mechanic*"),
    "Malaysia": ("batik painter", "kite maker", "tea grower", "food stall cook", "rainforest guide", "pewter smith", "architect*"),
    "Singapore": ("hawker cook", "orchid grower", "ship broker", "game designer*", "robot engineer*", "tea merchant", "garden architect"),
    "Indonesia": ("batik maker", "surf teacher*", "wood carver", "shadow puppet maker", "coffee grower", "dancer", "silversmith", "spice trader"),
    "South Korea": ("webtoon artist*", "hanbok maker", "music producer*", "celadon potter", "kimchi maker", "game designer*", "pearl diver", "skincare chemist*", "paper maker"),
    "Japan": ("tea master", "ramen chef", "kimono maker", "swordsmith", "manga artist*", "sake brewer", "train driver*", "paper maker", "bonsai gardener", "sushi chef", "robot engineer*", "calligrapher", "inn owner"),
    "Australia": ("opal miner", "marine biologist*", "sheep shearer", "surf instructor*", "wildlife rescuer*", "winemaker", "pearl diver", "helicopter pilot*", "stock rider", "barista*"),
    "New Zealand": ("sheep farmer", "film set builder*", "kiwi fruit grower", "jade carver", "sailing coach*", "wool knitter", "mountain guide", "hot spring keeper"),
}
_BY = {k.lower(): v for k, v in JOBS.items()}
SAME = {"united states": "usa", "united states of america": "usa", "us": "usa", "america": "usa", "uk": "england", "united kingdom": "england", "great britain": "england", "czech republic": "czechia", "korea": "south korea", "holland": "netherlands", "the netherlands": "netherlands", "the bahamas": "bahamas", "türkiye": "turkey"}


def new(land, old=False, r=random):
    """land: the country, in small letters. old: a theme of long ago"""
    rows = _BY.get(SAME.get(land, land), ANY)
    job = r.choice([x for x in rows if not (old and x.endswith("*"))]).rstrip("*")
    return job[0].upper() + job[1:]
