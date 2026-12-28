# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The opening of a Wikipedia article, as something to say.

Only the topic is sent. Wikipedia needs no key, but asks programs to say what they are.
Its text is licensed CC BY-SA 4.0, so the answer says where it came from.
"""
import difflib
import http.client
import json
import re
import sys
import time
import unicodedata
from urllib.parse import quote, urlencode

from net import Connection

HOST = "en.wikipedia.org"
USER_AGENT = "pi-zero-voice-assist/1.0 (https://github.com/freemansoft/pi-zero-voice-assist)"
TIMEOUT_S = 8
BUSY_WAIT_S = 0.5
RESULTS = 8  # articles to choose from
MAX_CHARS = 320  # for a second sentence to be read too
MAX_DETAILS = 3000  # characters
ALIKE = 0.85  # how close a title has to be, so that a mishearing isn't answered with something else

# Asks for the start of each article, and whether it is only a list of meanings.
TEXT = {"action": "query", "format": "json", "formatversion": 2, "prop": "extracts|pageprops",
        "ppprop": "disambiguation", "exintro": 1, "explaintext": 1}

# For a model, which would otherwise answer from memory as if it had read an article.
# Hearing the topic shows the user when it was misheard.
NOT_FOUND = ("I couldn't find {0} on Wikipedia. Don't look up that title again. If you do know the topic, answer in one "
             "sentence that begins \"I couldn't find {0} on Wikipedia, but from memory,\". If not, say only "
             "\"I couldn't find {0} on Wikipedia.\"")
UNREACHABLE = "I can't reach Wikipedia right now."
HEARD_ALIKE = 0.75  # the same, among the few articles that were offered: "Freddy" is Freddie
PLACES = {"first": 0, "1": 0, "one": 0, "second": 1, "2": 1, "two": 1, "third": 2, "3": 2, "three": 2, "last": -1}
LEAD_IN = {"the", "a", "an", "i", "i'd", "id", "im", "mean", "meant", "want", "like", "it", "its", "is", "look", "up", "um", "uh", "about"}
ABBREVIATION = re.compile(r"(?:\b(?:[A-Za-z]|Dr|Mr|Mrs|Ms|St|Jr|Sr|Mt|Ft|Lt|Col|Gen|Prof|Rev|Inc|Co|Ltd|No|vs|c|ca|approx)|\.[A-Za-z])\.$")


class WhichOne(str):
    """A question to the user, with what they can choose from."""

    def __new__(cls, topic: str, names: list[str]):
        listed = f"{', '.join(names[:-1])}{', or ' if names[:-1] else ''}{names[-1].rstrip('.')}"
        start = f"On Wikipedia, {topic} can mean several things."
        self = super().__new__(cls, f"{start} Which one: {listed}?" if names[:-1] else f"{start} Do you mean {listed}?")
        self.topic, self.names = topic, names
        return self

    def chosen(self, answer: str) -> str | None:
        """The one that was meant by "the planet", "Freddie" or "the second one", if that is clear."""
        words = key(answer).split()
        while words and words[0] in LEAD_IN:
            words.pop(0)
        if len(self.names) == 1 and words and words[0] in ("yes", "yeah", "yep", "sure"):
            return self.names[0]
        place = " ".join(words).removeprefix("number ").removesuffix(" one")
        if place in PLACES:
            return self.names[PLACES[place]] if PLACES[place] < len(self.names) else None
        common = set(key(self.topic).split())
        said = [w for w in words if w not in common | {"one", "the"}]
        if not said:
            return None
        found = []
        for name in self.names:
            own = [w for w in key(name).split() if w not in common]
            if all(difflib.get_close_matches(w, own, 1, HEARD_ALIKE) for w in said) or "".join(said) == "".join(own):
                found.append(name)
        return found[0] if len(found) == 1 else None


class Busy(OSError):
    """Wikipedia answered, but only with an error. Its search was too busy for 1 in 12 tries on 28 December 2026."""


def fetch(**query) -> dict:
    try:
        return fetch_once(**query)
    except Busy as error:
        print(f"{error}. Trying again.", file=sys.stderr, flush=True)
        time.sleep(BUSY_WAIT_S)
        return fetch_once(**query)


def fetch_once(**query) -> dict:
    connection = Connection(HOST, timeout=TIMEOUT_S)
    try:
        connection.request("GET", f"/w/api.php?{urlencode(query)}", headers={"User-Agent": USER_AGENT})
        response = connection.getresponse()
        reply = response.read()
        if response.status != 200:
            raise OSError(f"{HOST} answered {response.status}: {reply[:200]!r}")
        data = json.loads(reply)
        if "error" in data:  # with status 200 all the same
            raise Busy(f"Wikipedia sent an error: {str(data['error'].get('code'))[:80]}")
        return data
    finally:
        connection.close()


def reach() -> None:
    """Raises OSError or ValueError if Wikipedia can't be used now."""
    fetch(action="query", format="json", meta="siteinfo")


def key(name: str) -> str:
    """A name without case, accents, punctuation or "the", for comparing."""
    name = name.replace("+", " plus ").replace("#", " sharp ")
    name = unicodedata.normalize("NFKD", name.lower()).encode("ascii", "ignore").decode().replace("'", "")
    return re.sub(r"^(?:the|an?) (?=.)", "", " ".join(re.findall(r"[a-z0-9]+", name)))


def read(query: dict) -> list[dict]:
    """The articles in a reply, the best first."""
    others = {hit["title"]: hit.get("redirecttitle", "") for hit in query.get("search", [])}
    return [{"title": page["title"], "other": others.get(page["title"], ""), "text": page.get("extract", ""),
             "meanings": "disambiguation" in page.get("pageprops", {})}  # it only lists what the name can mean
            for page in sorted(query.get("pages", []), key=lambda page: page.get("index", 0)) if "missing" not in page]


def search(topic: str) -> list[dict]:
    """Articles about a topic. Wikipedia leaves out the text of some."""
    return read(fetch(**TEXT, exlimit=RESULTS, generator="search", gsrsearch=topic, gsrlimit=RESULTS,
                      list="search", srsearch=topic, srlimit=RESULTS, srprop="redirecttitle").get("query", {}))


def named(title: str) -> dict | None:
    """The article with exactly this title, or that it redirects to."""
    return next(iter(read(fetch(**TEXT, titles=title, redirects=1).get("query", {}))), None)


def choose(topic: str, pages: list[dict]) -> dict | None:
    """The article with this name, or else the first that is close to it."""
    wanted = key(topic)
    for page in pages:
        if wanted in (key(page["title"]), key(page["other"])):
            return page
    if page := named(topic):
        return page
    for page in pages:
        names = [key(name) for name in (page["title"], page["other"]) if name]
        if not page["meanings"] and any(set(wanted.split()) <= set(name.split())
                                        or difflib.SequenceMatcher(None, wanted, name).ratio() >= ALIKE for name in names):
            return page
    return None


def meanings(topic: str, pages: list[dict]) -> list[str]:
    """The names of up to three articles that the topic can mean."""
    words = set(key(topic).split())
    return [" ".join(re.sub(r"[(),]", " ", p["title"]).split()) for p in pages
            if not p["meanings"] and words <= set(key(p["title"]).split())][:3]


def opening(text: str) -> str:
    """The first sentence or two, without the parts in brackets, such as how to pronounce a name."""
    text = " ".join(text.split())
    while (fewer := re.sub(r"\s*(?:\([^()]*\)|\[[^\[\]]*\])", "", text)) != text:
        text = fewer
    text = re.sub(r"\s+([,.;:])", r"\1", text)
    sentences = [""]
    for part in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", text):
        sentences[-1] = f"{sentences[-1]} {part}".strip()
        if not ABBREVIATION.search(part):
            sentences.append("")
    first, second = (sentences + ["", ""])[:2]
    return f"{first} {second}".strip() if len(first) + len(second) <= MAX_CHARS else first


def look_up(topic: str, details: bool = False) -> str | dict:
    """A sentence or two, or with details, more to answer a question from.

    Raises ValueError if there is no article with a name like this.
    """
    topic = " ".join(re.sub(r"[^\w\s'.&+-]", " ", str(topic)).split()).strip("-. ")[:100]
    if not key(topic):
        raise ValueError("topic must be the name of something")
    try:
        busy = None
        try:
            pages = search(topic)
        except Busy as error:
            pages, busy = [], error  # an article with exactly this name can still be found
        page = choose(topic, pages)
        if page and not page["text"]:
            page = named(page["title"]) or page
        names = meanings(topic, pages) if page and page["meanings"] else []
        if busy and not names and (not page or page["meanings"]):
            raise busy  # so that nobody hears that there is no such article
    except (OSError, http.client.HTTPException, ValueError, LookupError, TypeError, AttributeError) as error:
        print(f"Wikipedia failed: {error!r}", file=sys.stderr, flush=True)
        return UNREACHABLE
    if names:
        return WhichOne(topic, names)
    if not page or page["meanings"] or not opening(page["text"]):
        raise ValueError(NOT_FOUND.format(topic) if details else f"I couldn't find {topic} on Wikipedia")
    print(f"Wikipedia: https://{HOST}/wiki/{quote(page['title'].replace(' ', '_'))}", flush=True)
    if details:
        return {"article": page["title"], "text": " ".join(page["text"].split())[:MAX_DETAILS]}
    return f"From Wikipedia: {opening(page['text'])}"
