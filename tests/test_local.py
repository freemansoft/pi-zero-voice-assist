# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Which requests are handled on the Pi, and which go to Gemini."""
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import commands  # noqa: E402
import local  # noqa: E402
import whoami  # noqa: E402
import tools  # noqa: E402
from wikipedia import WhichOne  # noqa: E402

ON, OFF = ("set_led", {"on": True}), ("set_led", {"on": False})


def SETUP(about):
    return "get_setup", {"about": about}


HEARD, ANSWER = ("recall", {"what": "request"}), ("recall", {"what": "answer"})
SAY = "say", {"text": commands.SUMMARY}


HOW = "say", {"text": commands.HOW_TO_LOOK_UP}


def look_up(topic):
    return "look_up_topic", {"brief": True, "topic": topic}


def post(kind, text):
    return "post_item", {"kind": kind, "text": text}


def read(kind=None, count=None, sender=None):
    return "read_items", {**({"kind": kind} if kind else {}), **({"count": count} if count else {}),
                          **({"sender": sender} if sender else {})}


def remind(text, **when):
    return "set_reminder", {"text": text, **when}


def timer(seconds, label=None):
    return "set_timer", {"seconds": seconds, **({"label": label} if label else {})}


def forecast(when, place=None):
    return "get_weather", {"when": when, **({"place": place} if place else {})}


LOCAL = {
    "What are my last three to-dos?": read("todo", 3), "What are my last two to-dos?": read("todo", 2),
    "Read my last five notes.": read("note", 5), "Read my 5 latest notes": read("note", 5),
    "What did I last post?": read(None, 1), "Read the last 10 posts on Discord.": read(None, 10),
    "What's on my list?": read("todo", 10), "Read me my shopping list.": read("todo", 10), "Read my to-do list": read("todo", 10),
    "Read my notes.": read("note"), "What are my to-dos?": read("todo"), "Read my todas": read("todo"),
    "What was my last note?": read("note", 1), "Read my last to-do.": read("todo", 1), "Read my last message": read("message", 1),
    "What are the last two items on my list?": read("todo", 2), "Do I have any to-dos?": read("todo"),
    "What notes do I have?": read("note"), "Read back my notes.": read("note"), "What did I just post?": read(None, 1),
    "Any messages?": read("message"), "Do I have any new messages?": read("message"), "Read recent posts.": read(),
    "Read the latest messages from Discord": read("message"), "Read my last todos": read("todo"),
    "What are the last three to-dos from sparky2?": read("todo", 3, "sparky2"),
    "What are the last three to-dos from Sparky two?": read("todo", 3, "sparky 2"),
    "Read my notes from sparky-2.": read("note", None, "sparky 2"), "What's on my list from Sparky?": read("todo", 10, "sparky"),
    "What was the last note from kitchen-pi?": read("note", 1, "kitchen pi"), "Any messages from Sam?": read("message", None, "sam"),
    "Read the last five posts by Sparky 2.": read(None, 5, "sparky 2"), "Read the latest posts from Discord from sparky2": read(None, None, "sparky2"),
    "Do I have any to-dos from sparky2?": read("todo", None, "sparky2"), "What notes are there from Sam?": read("note", None, "sam"),
    "What did sparky2 last post?": read(None, 1, "sparky2"), "What did you last post?": read(None, 1, "you"),
    "Read the last three notes from this device.": read("note", 3, "this device"),
    "Turn the light on.": ON, "Turn on the light": ON, "Can you turn the lights off, please?": OFF, "Lights off.": OFF,
    "Turn on the button's light.": ON, "Turn the button’s light off.": OFF, "Turn on the buttons light.": ON, "Turn on the button light.": ON,
    "Okay Nabu, turn the light on.": ON, "Okay, Naboo. Please turn the light off.": OFF, "Alexa, turn the light on.": ON,
    "Hey Jarvis, switch the light on.": ON, "Could you please turn off the LED?": OFF, "Stop pulsing.": OFF,
    "Wiggle your ears.": ("wiggle_ears", {}), "Can you wiggle your ears?": ("wiggle_ears", {}), "Wiggle your years.": ("wiggle_ears", {}),
    "Flash the light three times.": ("flash_led", {"times": 3}), "Blink the light twice": ("flash_led", {"times": 2}),
    "Pulse the light.": ("pulse_led", {}), "Make the light pulse.": ("pulse_led", {}), "Stop breathing.": OFF,
    "Make the light breathe.": ("pulse_led", {"breathe": True}), "Breathe the light twice.": ("pulse_led", {"breathe": True, "times": 2}), "Pulse the light 2 times.": ("pulse_led", {"times": 2}),
    "Turn the volume up.": ("set_volume", {"change": "up"}), "Turn down the volume": ("set_volume", {"change": "down"}),
    "Louder.": ("set_volume", {"change": "up"}), "Set the volume to 70%.": ("set_volume", {"percent": 70}),
    "Turn the volume up to twenty-five percent": ("set_volume", {"percent": 25}),
    "Volume 50": ("set_volume", {"percent": 50}), "What's the volume?": ("get_volume", {}),
    "Set a timer for ten minutes.": timer(600), "Set a 10-minute timer.": timer(600), "Ten minute timer": timer(600),
    "Set a pasta timer for 10 minutes.": timer(600, "pasta"), "Set a 10 minute pasta timer": timer(600, "pasta"),
    "Set the pasta timer for 10 minutes.": timer(600, "pasta"), "Set my 10 minute pasta timer": timer(600, "pasta"),
    "Set the timer for 10 minutes.": timer(600), "Start the 5 minute timer for the eggs": timer(300, "eggs"),
    "Set a timer for 5 minutes for the eggs.": timer(300, "eggs"),
    "Start a timer for 1 hour and 30 minutes": timer(5400), "Set a timer for an hour and a half": timer(5400),
    "Set a timer for half an hour.": timer(1800), "Set a timer for 2 and a half minutes": timer(150),
    "Set a timer for one minute and thirty seconds.": timer(90), "Set a timer for a minute": timer(60),
    "Cancel my timers.": ("cancel_timers", {}), "Stop the timer": ("cancel_timers", {}),
    "How long is left on the timer?": ("list_timers", {}), "How much time is left?": ("list_timers", {}),
    "What timers are running?": ("list_timers", {}),
    "What time is it?": ("get_date_time", {"wanted": "time"}),
    "What's the time right now?": ("get_date_time", {"wanted": "time"}),
    "What day is today?": ("get_date_time", {"wanted": "date"}),
    "What day is today? What day is today?": ("get_date_time", {"wanted": "date"}),
    "What's today's date?": ("get_date_time", {"wanted": "date"}),
    "What is the date and time?": ("get_date_time", {"wanted": "both"}),
    "How hot are you?": ("get_device_status", {"about": "temperature"}),
    "How much disk space is on this device?": ("get_device_status", {"about": "storage"}),
    "How much memory is free?": ("get_device_status", {"about": "memory"}),
    "How long have you been running?": ("get_device_status", {"about": "uptime"}),
    "What is the status of this device?": ("get_device_status", {"about": "all"}),
    "What's the weather?": forecast("now"), "How's the weather today?": forecast("today"),
    "what's the weather today going to be at home?": forecast("today"),
    "What will the weather be like tomorrow?": forecast("tomorrow"),
    "What's the weather in Paris?": forecast("now", "paris"),
    "What's the weather tomorrow in Portland, Maine?": forecast("tomorrow", "portland, maine"),
    "What is the weather in Washington, D.C. on Friday?": forecast("friday", "washington, d.c."),
    "Will it rain on Saturday?": forecast("saturday"), "Is it going to snow in Boston tomorrow?": forecast("tomorrow", "boston"),
    "How cold is it outside?": forecast("now"), "How warm is it in Paris right now?": forecast("now", "paris"),
    "What's the forecast for tomorrow?": forecast("tomorrow"), "Do I need an umbrella today?": forecast("today"),
    "What Whisper model are you using?": SETUP("speech_to_text"), "How big is your Moonshine model?": SETUP("speech_to_text"), "What Parakeet model do you use?": SETUP("speech_to_text"),
    f"He {whoami.SPOKEN}, what is your current configuration?": SETUP("all"), "What's the current setup?": SETUP("all"),
    "Tell me about your configuration.": SETUP("all"), "What are your current settings?": SETUP("all"),
    "Tell me about your Whisper model.": SETUP("speech_to_text"), "Tell me about your voice.": SETUP("voice"),
    "Tell me about your Gemini model.": SETUP("ai_model"), "Tell me about your wake word.": SETUP("wake_phrase"),
    "Tell me about your timing.": SETUP("timing"), "Which speech-to-text model do you use?": SETUP("speech_to_text"),
    "How big is your window?": SETUP("speech_to_text"), "How long can I talk?": SETUP("speech_to_text"),
    "What voice are you using?": SETUP("voice"), "What's your voice?": SETUP("voice"),
    "What Groq model are you using?": SETUP("ai_model"), "Tell me about your Grok model.": SETUP("ai_model"),
    "Which Gemini model are you using?": SETUP("ai_model"), "What's your wake word?": SETUP("wake_phrase"),
    "How long did that take?": SETUP("timing"), "What was the response time?": SETUP("timing"),
    "How are you set up?": SETUP("all"), "Tell me about your setup.": SETUP("all"), "What models are you running?": SETUP("all"),
    "What commands stay local?": SAY, "What commands stay private?": SAY, "Which commands stay private": SAY,
    "What did you hear?": HEARD, "What did you just hear?": HEARD, "What was my last request?": HEARD,
    "Repeat the previous request.": HEARD, "What did I say?": HEARD, "Hey Jarvis, can you repeat my last request, please?": HEARD,
    "What did I last say?": HEARD, "What did I just ask you?": HEARD, "What was the last thing I said?": HEARD,
    "What was the last thing you heard?": HEARD, "What do you think I said?": HEARD, "Repeat what I just said.": HEARD,
    "Can you play back my previous question?": HEARD, "Tell me my last request.": HEARD, "Did you hear me correctly?": HEARD,
    "What was the last thing you said?": ANSWER, "What did you last say?": ANSWER, "Repeat what you just said.": ANSWER,
    "What was your answer?": ANSWER,
    "Say that again.": ANSWER, "Repeat that.": ANSWER, "What did you say?": ANSWER, "Could you say that again, please?": ANSWER,
    "What can you do locally?": SAY, "What can you do without Google?": SAY, "What can you do without Groq?": SAY, "What commands never go to Grock?": SAY, f"What stays on {whoami.SPOKEN}?": SAY, f"What Whisper model is {whoami.SPOKEN} using?": SETUP("speech_to_text"),
    "What's the weather for tomorrow?": forecast("tomorrow"), "How's the weather for Saturday?": forecast("saturday"),
    "What's the weather in Paris for tomorrow?": forecast("tomorrow", "paris"), "What's the weather for Boston?": forecast("now", "boston"),
    "Turn up the volume to 20": ("set_volume", {"percent": 20}),
    "Add milk to my list.": post("todo", "milk"), "Add milk and eggs to my shopping list, please.": post("todo", "milk and eggs"),
    "Can you put 2 AA batteries on the to-do list?": post("todo", "2 AA batteries"), "Add a to-do: call Dr. O'Neil.": post("todo", "call Dr. O'Neil"),
    "Add milk to my todos.": post("todo", "milk"), "Add milk to my to-do's.": post("todo", "milk"), "Add milk to my to-do": post("todo", "milk"),
    "Add milk to my todas.": post("todo", "milk"), "add milk to my to-doss": post("todo", "milk"), "Add milk to my to-dose": post("todo", "milk"),
    "and call the plumber to my to-dos.": post("todo", "call the plumber"), "Add call the plumber to my two-doors.": post("todo", "call the plumber"),
    "Add milk to my two dos.": post("todo", "milk"), "Add milk to todos": post("todo", "milk"),
    "Add what I have to do to my to-dos.": post("todo", "what I have to do"),
    "Remind me to file my taxes.": remind("file my taxes"), "Can you remind me to buy milk and eggs, please?": remind("buy milk and eggs"),
    "Set a reminder to call Dr. O'Neil.": remind("call Dr. O'Neil"), "Remind me about the car.": remind("the car"),
    "Remind me in 20 minutes to check the oven.": remind("check the oven", seconds=1200),
    "Remind me to check the oven in twenty-five minutes.": remind("check the oven", seconds=1500),
    "In an hour and a half, remind me to call Mom.": remind("call Mom", seconds=5400),
    "Remind me in half an hour to stretch": remind("stretch", seconds=1800),
    "Remind me on April 10th to file my taxes.": remind("file my taxes", when="on April 10th"),
    "Remind me to file my taxes by April 10.": remind("file my taxes", when="by April 10"),
    "Remind me tomorrow to call Sam.": remind("call Sam", when="tomorrow"), "Remind me to call Sam on Friday": remind("call Sam", when="on Friday"),
    "Remind me to call Sam next week.": remind("call Sam", when="next week"), "Remind me in 3 days to call Sam.": remind("call Sam", when="in 3 days"),
    "Remind me to put the bins out every Monday night.": remind("put the bins out", when="every Monday night"),
    "Post a to-do that says I need to pick up a card.": post("todo", "I need to pick up a card"),
    "Post a to-do: call Sam.": post("todo", "call Sam"), "Write a to-do saying buy milk": post("todo", "buy milk"),
    "Post a to-do to Discord that says buy milk.": post("todo", "buy milk"), "Post a to-do that says buy milk to Discord.": post("todo", "buy milk"),
    "Post a note that says the plumber comes Tuesday.": post("note", "the plumber comes Tuesday"),
    "Send a message to Discord that says I'm home.": post("message", "I'm home"),
    # Heard on a Pi, or by a model in a test:
    "us to discard that I need to pick up a card.": post("message", "I need to pick up a card"),
    "Posted to do, it says I need to pick up a card.": post("todo", "I need to pick up a card"),
    "Post it to do that says I need a card.": post("todo", "I need a card"), "Poster to do that says buy milk.": post("todo", "buy milk"),
    "Add a two due to pick up a card.": post("todo", "pick up a card"), "Add it to do to pick up a card.": post("todo", "pick up a card"),
    "At birthday card to my to-do list.": post("todo", "birthday card"), "Post a Discord that I'm home.": post("message", "I'm home"),
    "sell discord I'm home": post("message", "I'm home"),
    "Take a note, the plumber comes Tuesday.": post("note", "the plumber comes Tuesday"), "Take note, call Sam.": post("note", "call Sam"),
    "Take a note. The plumber comes at 3:30 on Tuesday.": post("note", "The plumber comes at 3:30 on Tuesday"),
    "Hey Jarvis, make a note to call Mom.": post("note", "call Mom"), "Note to self, buy stamps.": post("note", "buy stamps"),
    "Note that the light is on and it's late.": post("note", "the light is on and it's late"),
    "Post dinner is ready to Discord.": post("message", "dinner is ready"), "Tell Discord that I'm home.": post("message", "I'm home"),
    "Send a message to Discord saying hello.": post("message", "hello"),
    "Hey Jarvis, ask Wikipedia for information about Tokyo.": look_up("Tokyo"), "Ask Wikipedia for some facts about the Moon.": look_up("the Moon"),
    "Ask Wikipedia for info on black holes": look_up("black holes"), "Ask Wikipedia for the article about Mars": look_up("Mars"),
    "Find information about Tokyo on Wikipedia.": look_up("Tokyo"),
    "Tell me about Tokyo from Wikipedia.": look_up("Tokyo"), "Ask Wikipedia about the Information Age": look_up("the Information Age"),
    "Ask Wikipedia about Mercury.": look_up("Mercury"), "Ask Wikipedia about rock and roll": look_up("rock and roll"),
    "Can you ask Wikipedia about the Eiffel Tower, please?": look_up("the Eiffel Tower"),
    "Search Wikipedia for Dr. King.": look_up("Dr. King"), "What does Wikipedia say about black holes?": look_up("black holes"),
    "Who was Ada Lovelace according to Wikipedia?": look_up("Ada Lovelace"),
    "Ask Wikipedia about Ada Lovelace.": look_up("Ada Lovelace"),
    "That's Wikipedia about Ada Lovelace.": look_up("Ada Lovelace"),  # heard on a Pi
    "Ask Wikipedia who Ada Lovelace was.": look_up("Ada Lovelace"), "Can you ask Wikipedia what is a quasar?": look_up("a quasar"),
    "How do I look something up on Wikipedia?": HOW, "How can I look up stuff in Wikipedia?": HOW, "How do I use Wikipedia?": HOW,
    "Set my home to Washington, D.C.": ("set_home", {"place": "washington, d.c."}),
    "Ask the weather.": forecast("now"), "Ask for the weather": forecast("now"), "Ask the weather for tomorrow.": forecast("tomorrow"),
    "Ask the weather about tomorrow.": forecast("tomorrow"), "Ask the weather in Paris.": forecast("now", "paris"),
    "Can you ask the weather for Portland, Maine on Friday?": forecast("friday", "portland, maine"),
    "Ask the weather if it will rain tomorrow.": forecast("tomorrow"), "Ask the weather for the forecast.": forecast("today"),
    "Ask the weather for Denver, Colorado.": forecast("now", "denver, colorado"),
    "That's the weather for Denver, Colorado.": forecast("now", "denver, colorado"),  # heard on a Pi
    "do ask discord for my last note.": read("note", 1),  # heard on a Pi
    "Do ask Wikipedia about Mars.": look_up("Mars"),
    "That's Discord for my last note.": read("note", 1), "Ask Discord for my last note.": read("note", 1), "Ask Discord what was my last note": read("note", 1),
    "Ask Discord what's on my list.": read("todo", 10), "Ask Discord for my shopping list.": read("todo", 10),
    "Ask Discord for the last three messages.": read("message", 3), "Ask Discord to read my last five notes.": read("note", 5),
    "Ask Discord for my to-dos.": read("todo"), "Ask Discord for messages": read("message"),
    "Ask Discord if I have any messages.": read("message"), "Ask Discord for new messages from Sam.": read("message", sender="sam"),
}
GEMINI = [
    "Can you tell me what time it is?", "What time is it in Tokyo?", "What day is it in Sydney?", "What day is Christmas?", "Why is the sky blue?",
    "Turn the light on and tell me a joke.", "Turn the light on and off.", "Don't turn the light on.", "Is the light on?",
    "Turn the light off in ten minutes.", "Turn the light off, and tell me the capital of France.", "Flash the light.",
    "What is the weather this week?", "What's the nicest day this week?", "What's the weather in Paris and London?",
    "What's the weather tonight?", "Will it rain next Saturday?", "What's the weather for the weekend?",
    "What's the weather in the morning?", "Turn the volume up by 5.", "Cancel the pasta timer.",
    "How much time is left in the game?", "How long is the Nile?", "How long?", "What is the temperature?",
    "How hot is the sun?", "How much storage does a phone need?", "What is the status of my order?", "Set a timer.", "Set the timer.", "Set the pasta timer.",
    "How long is a football game?", "What is the time difference with Paris?", "What about tomorrow?", "What is a language model?", "How long did the war take?", "How big is the window in my car?",
    "Set a timer for 1.5 minutes.", "Set a 1.5 hour timer.", "Set the volume to 7.5", "Turn the volume up 20 percent.", "Volume down 10",
    "Cancel timer for 5 minutes", "Reset timer for 5 minutes", "Set a timer for 5 minutes and 10 minutes.",
    "How hot is it in here?", "What's the temperature in Celsius?", "How hot is it in July?", "How cold is it in space?",
    "What is the temperature for baking bread?", "What's the weather for Christmas?",
    "What did you hear about the election?", "What did I say about the timer?", "Repeat after me.", "What did I last say about Google Docs?", "What was the last thing Einstein said?", "Did you hear the news?", "What did he say?",
    "Make two two minute timers", "Post it to Discord.", "Post a Discord message that says hi.", "At noon, remind me to eat.",
    "Post a to-do.", "Post a to-do that says.", "Post a note that says.", "Post a to-do to Discord.", "Post a to-do list to Discord.",
    "Take a note.", "Take note.", "Add milk to list", "Add it to my todos.", "Add a to-do.", "Add a to-do item.", "Make a note of that.", "Add it to my list.", "Note taking is hard.", "Read my last note about Paris.", "Read me a story.", "What are notes?", "What is a message?", "Read my email.",
    "Add 5 and 6.", "How do I post to Discord?", "Send an email to Sam.", "Remind me to call Mom at 5.", "Remind me to call Sam on Friday at noon.", "Remind me at 5 PM to call Mom.",
    "Read my notes from yesterday.", "Read my notes from last week.", "What was the last message from the Titanic?",
    "Read my to-dos from Friday.", "Read my last note from sparky2 about Paris.", "What did he just post?",
    "Remind me.", "Remind me to do that.", "Remind me what you said about Paris.", "Remind me to feed the cat before work.",
    "Remind me to stand up every 20 minutes.", "Remind me to call Sam later.",
    "Look up Ada Lovelace.", "Look up Mars on Wikipedia.", "Ask Wikipedia.", "Ask Wikipedia how tall the Eiffel Tower is.", "Ask Wikipedia about the weather in Paris.",
    "Ask Wikipedia who she is.", "Ask Wikipedia about me.", "Ask Wikipedia who they were.", "Ask Wikipedia about him.", "That's Wikipedia for you.", "That's Wikipedia.",
    "Look up information.", "Look up information about the weather in Tokyo.", "Tell me about Tokyo.", "Look up how tall the Eiffel Tower is.", "Look up the weather in Paris.", "Look it up.", "Look up.", "Look up at the sky.",
    "Look up something on Wikipedia.", "Who founded Wikipedia?", "How does Wikipedia work?", "What is Wikipedia?", "Who was Ada Lovelace?", "Look up my notes.",
    "Ask the weather if I need a coat.", "Ask the Weather Channel.", "Ask the weather for next week.", "Ask whether it will rain.",
    "Ask the weather in Paris and Rome.", "Ask Discord.", "That's Discord.", "That's the weather channel.", "That's the weather I like.", "Ask Discord for the news.",
    "Ask Discord to post hello.", "Ask Discord to tell Sam I'm home.", "Ask Discord to add milk to my list.",  # it only reads
    "What voice does Darth Vader have?", "Again.", "", "...",
]


class FakeTools:
    def __init__(self):
        self.calls = []

    def call(self, name, args):
        self.calls.append((name, args))
        if args.get("place") == "nowhere":
            raise ValueError("There is no place called nowhere")
        return f"Did {name.replace('_', ' ')}."


class LocalTest(unittest.TestCase):
    def setUp(self):
        self.tools = FakeTools()
        self.passed_on = []
        self.ask = local.LocalFirst(self.tools, lambda text: self.passed_on.append(text) or "From Gemini.")
        for quiet in (redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
            quiet.__enter__()
            self.addCleanup(quiet.__exit__, None, None, None)

    def ask_which(self):
        """Look up a name with several meanings."""
        which = WhichOne("Mercury", ["Mercury planet", "Freddie Mercury"])
        with mock.patch.object(self.tools, "call", return_value=which):
            self.assertEqual(self.ask("Ask Wikipedia about Mercury."), which)

    def test_choosing_an_article(self):
        self.ask_which()
        self.ask("The planet.")
        self.assertEqual((self.tools.calls, self.passed_on), ([look_up("Mercury planet")], []))
        self.ask("Freddie.")  # it is no longer asking
        self.assertEqual(self.passed_on, ["Freddie."])

    def test_another_answer_is_passed_on_with_the_question(self):
        self.ask_which()
        self.ask("The singer.")
        self.assertRegex(self.passed_on[0], r"^The singer\. \(You had just asked me: .*Which one: .*\?\"\)$")
        self.assertEqual(self.ask("What did you hear?"), "I heard: The singer. I sent it to Google.")
        self.ask("Why?")
        self.assertEqual(self.passed_on[1:], ["Why?"])

    def test_no_ends_the_question(self):
        for answer in ("No.", "Neither", "None of them.", "Never mind."):
            self.ask_which()
            self.assertEqual(self.ask(answer), "")
        self.assertEqual((self.tools.calls, self.passed_on), ([], []))
        self.ask("No.")  # not an answer
        self.assertEqual(self.passed_on, ["No."])

    def test_a_late_answer_is_a_new_request(self):
        self.ask_which()
        with mock.patch("local.time.monotonic", return_value=local.time.monotonic() + local.ANSWER_WITHIN_S + 1):
            self.ask("The planet.")
        self.assertEqual(self.passed_on, ["The planet."])

    def test_another_request_can_follow_the_question(self):
        self.ask_which()
        self.ask("What time is it?")
        self.assertEqual((len(self.tools.calls), self.passed_on), (1, []))

    def test_discord_posts_are_never_passed_on_as_a_question(self):
        with mock.patch.object(self.tools, "call", return_value="Your latest note: Buy milk?"):
            self.ask("What was my last note?")
        self.ask("Tell me a joke")
        self.assertEqual(self.passed_on, ["Tell me a joke"])

    def test_simple_requests_stay_here(self):
        for text, expected in LOCAL.items():
            with self.subTest(text):
                self.assertEqual(local.understand(text), [expected])

    def test_everything_else_goes_to_gemini(self):
        for text in GEMINI:
            with self.subTest(text):
                self.assertIsNone(local.understand(text))

    def test_several_simple_requests(self):
        self.assertEqual(local.understand("Turn the light on and set the volume to 50."), [ON, ("set_volume", {"percent": 50})])
        self.assertEqual(self.ask("Turn the light on. What time is it?"), "Did set led. Did get date time.")
        self.assertEqual(self.passed_on, [])
        self.assertEqual(local.understand("Turn the light on and add tea to my list."), [ON, post("todo", "tea")])

    def test_a_topic_is_not_the_next_request(self):
        self.assertEqual(local.understand("Ask Wikipedia about Mars and turn the light on."), [look_up("Mars"), ON])
        self.assertEqual(local.understand("Ask Wikipedia about Mars and ask Wikipedia about Venus."), [look_up("Mars"), look_up("Venus")])
        self.assertIsNone(local.understand("Ask Wikipedia about Mars and ask Alexa to turn off the lights."))
        for text in ("Ask Wikipedia about Ada Lovelace and tell me when she died.", "Ask Wikipedia about cats, then what is a dog?"):
            self.assertIsNone(local.understand(text), text)
        for topic in ("salt and pepper", "Dr. King", "show and tell", "Stop and Shop", "Romeo and Juliet"):
            self.assertEqual(local.understand(f"Ask Wikipedia about {topic}."), [look_up(topic)])

    def test_private_commands_are_explained_here(self):
        self.assertIn("goes to Google", self.ask("What commands stay private?"))
        self.assertEqual((self.tools.calls, self.passed_on), ([], []))

    def test_commands_only_use_real_tools(self):
        declared = {d["name"]: d.get("parameters", {}).get("properties", {}) for d in tools.DECLARATIONS}
        for name, args, pattern in local.PATTERNS:
            if name not in ("say", "recall", "dismiss"):
                used = {local.SLOTS[group.rsplit("_", 1)[0]][1] for group in pattern.groupindex}
                untold = {"look_up_topic": {"brief"}, "get_date_time": {"wanted"}}  # which models aren't told of
                known = set(declared[name]) | untold.get(name, set())
                self.assertLessEqual(used | set(args), known, pattern.pattern)

    def test_weather_follow_ups(self):
        self.ask("What's the weather in Paris?")
        self.ask("And tomorrow?")
        self.ask("What about in Rome?")
        self.assertEqual(self.tools.calls[1:], [forecast("tomorrow", "paris"), forecast("tomorrow", "rome")])

    def test_other_short_questions_are_not_about_the_weather(self):
        for text in ("For real?", "In English?", "For how long?", "In total?"):
            self.ask("What's the weather in Paris?")
            self.ask(text)
        self.assertEqual(self.passed_on, ["For real?", "In English?", "For how long?", "In total?"])

    def test_dated_reminder_can_go_on_the_list(self):
        self.ask("Remind me on April 10 to file my taxes.")
        self.ask("Yes, please.")
        self.assertEqual(self.tools.calls[1:], [post("todo", "file my taxes (on April 10)")])
        self.ask("Yes.")  # only once
        self.ask("Remind me to file my taxes.")
        self.ask("Yes.")
        self.assertEqual(self.passed_on, ["Yes.", "Yes."])

    def test_never_mind_says_and_does_nothing(self):
        tools = FakeTools()
        ask = local.LocalFirst(tools, self.fail)
        ask("Turn the light on.")
        for text in ("Never mind.", "Nevermind", "Cancel that.", "Hey Jarvis, never mind.", "Oh, never mind.", "Forget it.", "Stop.", "Stop. Stop.", "Stop and cancel.", "Stop stop. Stop stop.", "Stop, cancel that!", "Never mind, stop.",
                     "Set a timer for ten minutes. Never mind.", "Set a timer for, never mind.", "Take a note, never mind.",
                     "What's the weather in, uh, no, cancel that."):
            self.assertEqual(ask(text), "", text)
        self.assertEqual(tools.calls, [ON])
        self.assertIn("I heard: Turn the light on.", ask("What did you hear?"))
        ask("Never mind. Turn the light off.")
        self.assertEqual(tools.calls, [ON, OFF])
        for text in ("Who sang Nevermind?", "Never mind the gap, what is a gap year?", "Cancel my timers.", "Stop pulsing.", "Stop the timer.", "Stop and cancel my timers.", "", "Add never mind to my list."):
            self.assertFalse(local.dismissed(text), text)

    def test_what_was_heard(self):
        self.assertIn("haven't heard", self.ask("What did you hear?"))
        self.ask("Turn the light on.")
        for _ in range(2):  # asking is not itself a request
            self.assertEqual(self.ask("What did you hear?"), "I heard: Turn the light on. I handled it myself.")
        self.ask("Why is this guy blue")
        self.assertEqual(self.ask("What was my last request?"), "I heard: Why is this guy blue. I sent it to Google.")
        self.assertEqual(self.ask("What's the weather in Nowhere?"), "From Gemini.")  # which fails here first
        self.assertIn("I sent it to Google.", self.ask("What did you hear?"))
        self.assertEqual(len(self.passed_on), 2)

    def test_another_service_is_named(self):
        with mock.patch.object(local.setup, "service", "OpenAI"):
            self.assertIn("goes to OpenAI, as text", self.ask("What can you do locally?"))
            self.ask("Tell me a joke.")
            self.assertIn("I sent it to OpenAI.", self.ask("What did you hear?"))

    def test_last_answer_is_said_without_doing_it_again(self):
        self.ask("Flash the light twice.")
        self.assertEqual(self.ask("Say that again."), "Did flash led.")
        self.assertEqual(len(self.tools.calls), 1)
        self.ask("Do it again.")
        self.assertEqual(len(self.tools.calls), 2)
        self.ask("Tell me a joke.")
        self.assertEqual((self.ask("Repeat that."), self.passed_on), ("From Gemini.", ["Tell me a joke."]))

    def test_last_answer_can_be_an_error(self):
        def fail(_):
            raise local.SpokenError("Google is busy.")
        self.ask.other = fail
        with self.assertRaises(local.SpokenError):
            self.ask("Tell me a joke.")
        self.assertEqual(self.ask("What did you say?"), "Google is busy.")
        self.assertIn("I sent it to Google.", self.ask("What did you hear?"))

    def test_without_another_to_ask(self):
        ask = local.LocalFirst(self.tools, None, "No key.")
        self.assertEqual(ask("Turn the light on."), "Did set led.")
        self.assertEqual(ask("Why is the sky blue?"), "No key.")
        self.assertEqual(ask("What did you hear?"), "I heard: Why is the sky blue? I couldn't handle it myself.")
        self.assertEqual(ask("What's the weather in Nowhere?"), "There is no place called nowhere.")
        with mock.patch.object(self.tools, "call", side_effect=OSError("disk")):
            self.assertEqual(ask("Turn the light on."), "Sorry, that didn't work.")
        self.assertIn("Nothing goes to an A I service", ask("What can you do locally?"))
        self.assertNotIn("as text", ask("What can you do locally?"))

    def test_again(self):
        self.ask("Flash the light twice.")
        self.ask("Do it again.")
        self.assertEqual(self.tools.calls, [("flash_led", {"times": 2})] * 2)
        self.ask("Tell me a joke.")
        self.ask("Again.")  # the joke, so not for here
        self.assertEqual((len(self.tools.calls), self.passed_on), (2, ["Tell me a joke.", "Again."]))

    def test_a_later_failure_is_explained(self):
        self.assertEqual(self.ask("Turn the light on. What's the weather in Nowhere?"),
                         "Did set led. There is no place called nowhere.")
        self.assertEqual(self.passed_on, [])


if __name__ == "__main__":
    unittest.main()
