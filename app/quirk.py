"""Something odd about a character, for Extra info in the bio. Nobody gets one that somebody else had.

A line is one that was written for a theme, or it is put together from the parts below. data/quirks.json has
every line that was given out, and the one of characters without a bio of their own, so that it stays the same."""
import os
import random
import re

import mix
import store

THINGS = ("spoons", "buttons", "teapots", "bells", "keys that fit nothing", "umbrellas", "smooth stones", "lost gloves", "tiny hats", "odd socks", "candle stubs", "feathers", "empty jars", "old doorknobs",
          "corks", "wooden ducks", "broken clocks", "unsent letters", "bad paintings of horses", "walking sticks")
PETS = ("cat", "goose", "tortoise", "crow", "goat", "snail", "frog", "duck", "donkey", "hedgehog", "ferret", "moth", "rooster", "very old dog")
CALLED = ("Gerald", "Susan", "Professor", "Biscuit", "Admiral", "Kevin", "Duchess", "Turnip", "Mister Pickles", "Brenda", "Thunder", "Lord Crumb", "Agnes", "Pudding", "Nigel", "Waffles")
PARTS = {
    "thing": THINGS, "pet": PETS, "name": CALLED,
    "why": ("won't say why", "has run out of shelves", "gives each one a name", "can't stop", "keeps the best one under the pillow", "denies it", "has a spare for every day of the year", "plans to open a museum", "sorts them by mood", "swears they hum at night",
            "shows them to every visitor", "has never thrown one away"),
    "does": ("only listens to compliments", "disapproves of everybody", "steals socks", "always wins at cards", "is clearly in charge", "refuses to walk on grass", "snores louder than thunder", "hates Mondays", "greets nobody but the postman", "sulks when it rains",
             "is afraid of butterflies", "demands breakfast twice", "has bitten three mayors"),
    "beast": ("geese", "cats", "owls", "snails", "pigeons", "sheep", "bees", "frogs", "crows", "horses", "goats", "moths", "seagulls", "hedgehogs"),
    "belief": ("can keep a secret", "are plotting something", "understand poetry", "run the town at night", "know the weather a week ahead", "laugh behind people's backs", "used to be kings", "are excellent judges of character", "never really sleep", "can read maps",
               "hold a grudge for life", "would make fine lawyers"),
    "keeps": ("a lucky button", "half a biscuit", "a very small spoon", "a letter that was never opened", "a map of nowhere", "a pebble with a face", "a spare moustache", "an onion", "a bent key", "a list of enemies, all of them birds", "a whistle that nobody hears", "a ribbon from a prize cow"),
    "where": ("in the left boot", "under the hat", "in every coat", "behind the clock", "in a locked box", "up one sleeve", "beside the bed", "in a teapot", "on a string", "in the bread bin"),
    "case": ("just in case", "for emergencies", "and pats it for luck", "and tells nobody", "and has needed it twice", "and forgets it is there", "as a matter of principle", "because a stranger said so", "and blames an aunt for it"),
    "place": ("the village choir", "every bakery in town", "the local chess club", "a very quiet library", "the harvest fair", "two museums", "the pie contest", "a famous garden", "the town hall", "the ferry", "a duck pond", "three weddings", "the pottery class"),
    "crime": ("laughing", "bringing a goose", "winning too often", "correcting the menu", "whistling", "falling asleep in the soup", "asking too many questions", "rearranging the chairs", "arguing with a statue", "naming all the fish", "humming off key", "an incident with a ladder", "cheering at the wrong moment"),
    "feat": ("the longest sneeze", "stacking cheese", "walking backwards", "the loudest whisper", "peeling an apple in one go", "sleeping standing up", "getting lost indoors", "balancing eggs", "staring contests", "the slowest race ever won", "carrying too many plates", "skipping stones", "guessing the weight of a pumpkin"),
    "proof": ("and mentions it daily", "and has the trophy to prove it", "though nobody was watching", "and is still in training", "and would rather not talk about it", "and signs autographs", "but only on paper", "and lost the certificate", "to the despair of the neighbours"),
    "skill": ("whistle any tune", "imitate an owl", "juggle", "pick any lock", "tell the time by the sun", "guess anybody's birthday", "walk on their hands", "tie forty knots", "sing beautifully", "predict rain", "dance the tango", "win any argument", "find north", "draw a perfect circle"),
    "only": ("only when nobody asks", "only after soup", "only on Tuesdays", "only in the dark", "only with one shoe on", "only while annoyed", "only if a cat is watching", "only before breakfast", "only on somebody else's birthday", "only with an apology afterwards", "only when it rains", "only out of spite"),
    "fear": ("geese", "soup spoons", "puppets", "very small doors", "whistling kettles", "loose carpets", "pigeons in pairs", "unripe pears", "cuckoo clocks", "garden gnomes", "wet leaves", "people called Nigel", "folding chairs"),
    "since": ("ever since a certain picnic", "but hides it well", "and nothing else", "and has a plan for it", "for reasons that take an hour to tell", "since the last full moon", "and warns strangers about them", "and crosses the street to avoid them", "but keeps facing it bravely", "and blames a cousin"),
    "work": ("poems", "angry letters", "songs", "a very long novel", "reviews", "secret diaries", "love letters", "riddles", "speeches", "a play in nine acts"),
    "topic": ("soup", "a neighbour's fence", "the moon", "clouds", "one particular pigeon", "cheese", "left shoes", "a lost umbrella", "the smell of rain", "potatoes", "a cousin's wedding", "bridges", "naps", "the colour beige"),
    "lost": ("a boat", "both eyebrows", "a prize pumpkin", "a good hat", "the family recipe", "a week of sleep", "a wooden leg that wasn't theirs", "a staircase", "a piano", "their own nickname", "a barrel of pickles", "a coat with the key still in it"),
    "rival": ("a priest", "the postman", "a retired sailor", "three sisters", "a parrot", "a duke", "their own grandmother", "a travelling magician", "the entire town band", "a stranger with one glove", "a beekeeper", "a very polite thief"),
    "after": ("and wants it back", "and calls it a victory", "and still visits it", "and would do it again", "and now they are friends", "and has been careful since", "and tells it differently every time", "and blames the wind"),
    "act": ("eats", "leaves the house", "goes to sleep", "crosses a bridge", "opens a letter", "drinks tea", "sits down", "starts a journey", "enters a room", "picks a flower"),
    "rite": ("without knocking twice on wood", "without bowing to the moon", "before counting to seven", "without a speech", "without humming the same old tune", "without asking the cat", "without checking behind the door", "before turning around once", "without thanking somebody", "without a dramatic sigh"),
}
LINES = ("Collects {thing} and {why}", "Has a {pet} called {name} that {does}", "Is convinced that {beast} {belief}", "Keeps {keeps} {where}, {case}", "Was banned from {place} for {crime}", "Holds the local record for {feat}, {proof}",
         "Can {skill}, but {only}", "Is afraid of {fear}, {since}", "Writes {work} about {topic}", "Once lost {lost} in a bet with {rival}, {after}", "Never {act} {rite}")
SMALL = set("a an and are as at but by can for from has in is it its never not of off on once one only or that the their them they to too under was while with without".split())
READY = 1 / 3  # how often it is one that was written, as long as there are any left


def _file():
    return os.path.join(store.DATA, "quirks.json")


def _plain(x):
    return " ".join(re.findall(r"\w+", str(x or "").lower()))


def _make(r):
    line = r.choice(LINES)
    return re.sub(r"\{(\w+)\}", lambda m: r.choice(PARTS[m[1]]), line)


def _words(x):
    return set(_plain(x).split()) - SMALL


def new(written=(), others=(), name="", r=random):
    """A line that nobody had. written: lines that fit the theme. others: the ones that are in use.
    name: somebody without a bio, who gets the same one every time."""
    with mix.lock:
        d = store.read_json(_file(), {})
        given, of = d.get("given") or [], d.get("of") or {}
        if name and store._plain(name) in of:
            return of[store._plain(name)]
        used = {_plain(x) for x in (*given, *others)}
        left = [x for x in written if _plain(x) not in used]
        if left and r.random() < READY:
            got = r.choice(left)
        else:  # of some new ones, the one that is the least like the latest
            some = []
            for _ in range(500):
                x = _make(r)
                if _plain(x) not in used:
                    some.append(x)
                if len(some) == 12:
                    break
            late = [_words(x) for x in (*others, *given)[-40:]]
            got = min(some or left or [_make(r)], key=lambda x: sum(len(_words(x) & y) for y in late) + 3 * any(x.split()[0] == y.split()[0] for y in given[-4:] if y))
        d = {"given": [*given, got], "of": {**of, store._plain(name): got} if name else of}
        store.write_json(_file(), d)
        return got


def rename(old, to):
    d = store.read_json(_file(), {})
    if store._plain(old) in (d.get("of") or {}):
        d["of"][store._plain(to)] = d["of"].pop(store._plain(old))
        store.write_json(_file(), d)
