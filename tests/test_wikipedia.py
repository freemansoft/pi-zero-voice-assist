# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Choosing a Wikipedia article, and making its start fit to say. Nothing is sent."""
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import wikipedia  # noqa: E402

FETCH = wikipedia.fetch
LIST = {"pageprops": {"disambiguation": ""}}


def page(title, text="It is a thing.", **more):
    return {"title": title, "extract": text, **more}


class WikipediaTest(unittest.TestCase):
    def setUp(self):
        self.found, self.others, self.titles, self.sent = [], {}, {}, []
        for quiet in (redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()),
                      mock.patch.object(wikipedia, "fetch", self.fetch)):
            quiet.__enter__()
            self.addCleanup(quiet.__exit__, None, None, None)

    def fetch(self, **query):
        self.sent.append(query.get("gsrsearch") or query["titles"])
        if "titles" in query:
            return {"query": {"pages": [self.titles.get(query["titles"], {"title": "?", "missing": True})]}}
        return {"query": {"pages": [{**p, "index": i} for i, p in enumerate(self.found)][::-1],
                          "search": [{"title": t, "redirecttitle": o} for t, o in self.others.items()]}}

    def test_same_name_wins(self):
        self.found = [page("Eiffel Tower replicas"), page("Eiffel Tower", "The tower is in Paris.")]
        self.assertEqual(wikipedia.look_up("the eiffel tower"), "From Wikipedia: The tower is in Paris.")
        self.assertEqual(self.sent, ["the eiffel tower"])

    def test_other_names(self):
        self.found, self.others = [page("John F. Kennedy", "He was a president.")], {"John F. Kennedy": "JFK"}
        self.assertIn("president", wikipedia.look_up("JFK"))
        self.found, self.titles = [page("Careless Whisper")], {"Whisper": page("Whispering", "It is quiet speech.")}
        self.assertIn("quiet speech", wikipedia.look_up("Whisper"))

    def test_close_names(self):
        self.found = [page("Eiffel Tower")]
        self.assertIn("thing", wikipedia.look_up("eifel tower"))
        self.found = [page("Ada Lovelace")]
        self.assertIn("thing", wikipedia.look_up("Lovelace"))

    def test_something_else_is_refused(self):
        self.found = [page("Gustave Eiffel"), page("Lauren Tewes")]
        for topic in ("how tall is the Eiffel Tower", "ada love lace", "C++", "...", ""):
            with self.subTest(topic), self.assertRaises(ValueError):
                wikipedia.look_up(topic)

    def test_a_model_is_told_to_say_that_nothing_was_found(self):
        for details in (False, True):
            with self.subTest(details), mock.patch.object(wikipedia, "search", return_value=[]), \
                    mock.patch.object(wikipedia, "named", return_value=None), self.assertRaises(ValueError) as caught:
                wikipedia.look_up("Zed", details=details)
            self.assertTrue(str(caught.exception).startswith("I couldn't find Zed on Wikipedia"))
            self.assertEqual(str(caught.exception).count("I couldn't find Zed on Wikipedia"), 3 if details else 1)
            self.assertEqual("from memory" in str(caught.exception), details)  # the Pi speaks the other as it is

    def test_several_meanings(self):
        self.found = [page("Mercury", **LIST), page("Freddie Mercury"), page("Mercury (planet)"), page("Venus")]
        self.assertTrue(wikipedia.look_up("Mercury").endswith("Which one: Freddie Mercury, or Mercury planet?"))
        self.assertIn("thing", wikipedia.look_up("mercury planet"))
        self.found = [page("Zed", **LIST)]
        with self.assertRaises(ValueError):
            wikipedia.look_up("Zed")

    def test_a_busy_search(self):
        """Wikipedia said this to a Pi, and "New York" then had nothing to choose from."""
        busy = {"error": {"code": "cirrussearch-too-busy-error"}}
        choices = {"query": {"pages": [page("New York City", index=1), page("New York (state)", index=2)]}}
        listed = {"query": {"pages": [page("New York", **LIST)]}}
        article = {"query": {"pages": [page("New York", "It is a place.")]}}
        for replies, said in (([busy, choices, listed], "On Wikipedia, New York can mean several things. Which one: New York City, or New York state?"),
                              ([busy, busy, listed], wikipedia.UNREACHABLE),
                              ([busy, busy, article], "From Wikipedia: It is a place.")):
            made = mock.Mock()
            made.return_value.getresponse.side_effect = [mock.Mock(status=200, read=mock.Mock(return_value=json.dumps(r).encode())) for r in replies]
            with self.subTest(said), mock.patch.object(wikipedia, "fetch", FETCH), mock.patch.object(wikipedia, "Connection", made), \
                    mock.patch.object(wikipedia, "BUSY_WAIT_S", 0):
                self.assertEqual(wikipedia.look_up("New York"), said)
            self.assertEqual(made.call_count, len(replies))

    def test_which_one(self):
        asked = wikipedia.WhichOne("Mercury", ["Mercury planet", "Freddie Mercury", "Mercury element"])
        for answer, name in (("The planet.", "Mercury planet"), ("I meant the planet Mercury", "Mercury planet"), ("Freddy Mercury", "Freddie Mercury"),
                             ("The first one.", "Mercury planet"), ("number two", "Freddie Mercury"), ("the last one", "Mercury element"),
                             ("the elements", "Mercury element"), ("Mercury", None), ("the singer", None), ("", None),
                             ("What time is it in Tokyo?", None)):
            self.assertEqual(asked.chosen(answer), name, answer)
        self.assertEqual(wikipedia.WhichOne("Washington", ["Washington D.C.", "George Washington"]).chosen("DC."), "Washington D.C.")
        only = wikipedia.WhichOne("Zed", ["Zed film"])
        self.assertTrue(only.endswith("Do you mean Zed film?"))
        self.assertEqual((only.chosen("Yes."), only.chosen("second")), ("Zed film", None))

    def test_text_that_was_left_out(self):
        self.found, self.titles = [{"title": "Photosynthesis"}], {"Photosynthesis": page("Photosynthesis", "Plants do it.")}
        self.assertIn("Plants do it.", wikipedia.look_up("photosynthesis"))

    def test_details_are_for_gemini_to_answer_from(self):
        self.found = [page("Eiffel Tower", "It is a tower. It is named after Eiffel. It is 330 metres (1,083 ft) tall.")]
        self.assertEqual(wikipedia.look_up("Eiffel Tower", details=True), {
            "article": "Eiffel Tower", "text": "It is a tower. It is named after Eiffel. It is 330 metres (1,083 ft) tall."})

    def test_opening(self):
        for text, said in {
            "Ada (née Byron; (1815) – 1852), a writer, wrote. She was first. She was born.": "Ada, a writer, wrote. She was first.",
            "Dr. King Jr. was a minister. He led.\nMore.": "Dr. King Jr. was a minister. He led.",
            "It is in the U.S. Congress. It is big.": "It is in the U.S. Congress. It is big.",
            "It is short. It is " + "very " * 80 + "long.": "It is short.", "": "",
        }.items():
            with self.subTest(text[:30]):
                self.assertEqual(wikipedia.opening(text), said)

    def test_failures_are_explained(self):
        for problem in (OSError("down"), ValueError("not JSON")):
            with mock.patch.object(wikipedia, "fetch", side_effect=problem):
                self.assertEqual(wikipedia.look_up("Mars"), wikipedia.UNREACHABLE)


if __name__ == "__main__":
    unittest.main()
