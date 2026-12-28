# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Things the assistant can do on the Pi.

To add a tool, write a method on Tools and add an entry to DECLARATIONS with the
same name. Check every argument here: they come from a language model.

Raise ValueError with a plain message when an argument is unacceptable.
"""
import inspect
import shutil
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import about as setup_facts
import discord_reader
import discord_webhook
import ears
import outbox
import volume
import weather
import whoami
import wikipedia

MAX_FLASHES = 10
MAX_PULSES = 5
PULSE_FADE_S, BREATHE_FADE_S = 1.2, 2.5  # each way, so a whole pulse or breath takes twice this
# The signals. For blinks: the fade each way, and the time off after it. Quick ones stay under 3 a
# second, because faster flashing can be harmful to some people.
SLOW_BLINK, QUICK_BLINK = (0.3, 0.4), (0.1, 0.16)
FADE_STEP_S = 0.02
DIP_S = 0.15  # off for a moment before listening, if the light was on already
MAX_TIMER_S = 24 * 60 * 60
MAX_TIMERS = 10
MAX_READ, NORMAL_READ = 10, 3  # posts
THIS_DEVICE = {"you", "yourself", "here", "this device", "this one", "this pi"}


def soft_blink(fade_s: float, off_s: float) -> list[tuple[float, float]]:
    """A blink and the pause after it, as (brightness, seconds) steps."""
    steps = round(fade_s / FADE_STEP_S)
    # Squared, because eyes notice a change more when the light is dim.
    up = [(step / steps) ** 2 for step in range(1, steps + 1)]
    return [*((value, FADE_STEP_S) for value in up + up[-2::-1]), (0, off_s)]


class Light:
    """The button LED, shared by the voice loop's signals and the user.

    The loop's signals are temporary; idle() goes back to what the user asked for.
    """

    def __init__(self, led):
        """led is a gpiozero PWMLED, which can fade as well as switch."""
        self.led = led
        self.user_state = "off"  # or "on", "pulse" or "breathe"
        self.just_asked = False  # whether this request changed that
        self.signalling = None  # the thread for signal(), and what stops it

    def keep(self, state: str):
        """What the user asked for. It starts when the loop calls speaking() or idle()."""
        self.user_state = state
        self.just_asked = True

    def listening(self):
        self.just_asked = False
        self.signal([*([] if self.user_state == "off" else [(0, DIP_S)]), (1, None)])

    def working(self):
        self.signal(soft_blink(*SLOW_BLINK))

    def waiting(self):
        """For as long as a request to a service is out."""
        self.signal(soft_blink(*QUICK_BLINK))

    def speaking(self):
        """On, unless this is the reply to "Turn the light off" or such, which has to show at once.

        Not dim: that takes pulses of 1 ms, and making the voice delays them enough to flicker.
        """
        if self.just_asked:
            self.idle()
        else:
            self.signal([(1, None)])

    def signal(self, steps: list[tuple[float, float | None]]):
        """Repeat the steps until the next signal. One that lasts None seconds stays until then."""
        self.stop_signal()
        stop = threading.Event()

        def run():
            while True:
                for value, wait in steps:
                    self.led.value = value
                    if stop.wait(wait):
                        return
        thread = threading.Thread(target=run, daemon=True)
        self.signalling = thread, stop
        thread.start()

    def stop_signal(self):
        if self.signalling:
            thread, stop = self.signalling
            self.signalling = None
            stop.set()
            thread.join()

    def idle(self):
        self.stop_signal()
        if self.user_state == "on":
            self.led.on()
        elif self.user_state in ("pulse", "breathe"):
            fade = BREATHE_FADE_S if self.user_state == "breathe" else PULSE_FADE_S
            self.led.pulse(fade_in_time=fade, fade_out_time=fade)
        else:
            self.led.off()

    def flash(self, times: int):
        """Sharp on and off, with a pause first, to look different from the signals."""
        self.stop_signal()
        self.led.off()
        time.sleep(0.5)
        self.led.blink(on_time=0.35, off_time=0.35, n=times, background=False)

    def pulse(self, times: int, breathe=False):
        fade = BREATHE_FADE_S if breathe else PULSE_FADE_S
        self.stop_signal()
        self.led.off()
        time.sleep(0.3)
        self.led.pulse(fade_in_time=fade, fade_out_time=fade, n=times, background=False)


STATUS = ["temperature", "memory", "storage", "uptime", "all"]
MOMENTS = ["time", "date", "both", "other"]
THERMOMETER = "/sys/class/thermal/thermal_zone0/temp"

DECLARATIONS = [
    {"name": "set_led", "description": "Turn the light on this device on or off. It stays that way.",
     "parameters": {"type": "object", "required": ["on"],
                    "properties": {"on": {"type": "boolean"}}}},
    {"name": "flash_led", "description": "Flash the light on this device a number of times.",
     "parameters": {"type": "object", "required": ["times"],
                    "properties": {"times": {"type": "integer",
                                             "description": f"1 to {MAX_FLASHES}"}}}},
    {"name": "pulse_led",
     "description": "Make the light on this device pulse, or breathe, which is slower: fade smoothly up and down. "
                    "Leave out times to keep it going until the light is turned on or off.",
     "parameters": {"type": "object",
                    "properties": {"times": {"type": "integer",
                                             "description": f"1 to {MAX_PULSES}"},
                                   "breathe": {"type": "boolean", "description": "True to breathe, not pulse"}}}},
    {"name": "wiggle_ears", "description": "Wiggle this device's ears, after the reply has been spoken."},
    {"name": "set_volume",
     "description": "Change how loud this device speaks. Give either percent or change, not both.",
     "parameters": {"type": "object",
                    "properties": {"percent": {"type": "integer",
                                               "description": f"{volume.LOWEST} to 100; {volume.NORMAL} is normal"},
                                   "change": {"type": "string", "enum": ["up", "down"],
                                              "description": "One step louder or quieter"}}}},
    {"name": "set_timer", "description": "Start a timer. It is announced aloud when it ends.",
     "parameters": {"type": "object", "required": ["seconds"],
                    "properties": {"seconds": {"type": "integer",
                                               "description": f"1 to {MAX_TIMER_S}"},
                                   "label": {"type": "string",
                                             "description": "Short name, such as pasta"}}}},
    {"name": "get_volume", "description": "Find out how loud this device is set to speak, in percent."},
    {"name": "list_timers", "description": "List running timers and timed reminders, and the time left on each."},
    {"name": "get_device_status", "description": "Get facts about this device.",
     "parameters": {"type": "object", "required": ["about"],
                    "properties": {"about": {"type": "string", "enum": STATUS}}}},
    {"name": "get_setup",
     "description": "Get facts about how this assistant is set up: its speech to text model and window sizes, "
                    "voice, AI model, wake phrase, or how long the last request took. For what it is connected to, "
                    "such as Discord or Alexa, use all.",
     "parameters": {"type": "object", "required": ["about"],
                    "properties": {"about": {"type": "string", "enum": setup_facts.TOPICS}}}},
    {"name": "run_self_test",
     "description": "Check that the services this assistant is set up with, such as Discord, can be reached. "
                    "Use it only when the user asks for a test or whether they work."},
    {"name": "get_date_time", "description": "Get the date, time and weekday now, here or in another place. Use it for "
                                             "anything about times or dates, such as the days until an event, and work "
                                             "out the answer from it.",
     "parameters": {"type": "object",
                    "properties": {"zone": {"type": "string", "description": "Only for another place: its IANA time zone, "
                                                                             "such as Asia/Tokyo"}}}},
    {"name": "get_weather", "description": "Get the weather now, or the forecast for up to a week ahead.",
     "parameters": {"type": "object", "required": ["when"],
                    "properties": {"when": {"type": "string", "enum": weather.WHEN,
                                            "description": "Use week only for several days"},
                                   "place": {"type": "string",
                                             "description": "Town, with its state or country if the user said it. "
                                                            "Leave out for the user's home."}}}},
    {"name": "set_home", "description": "Remember where the user lives, for the weather.",
     "parameters": {"type": "object", "required": ["place"],
                    "properties": {"place": {"type": "string",
                                             "description": "Town, with its state or country if the user said it"}}}},
    {"name": "look_up_topic",
     "description": "Get the introduction of the Wikipedia article about one topic. Use it when the user asks to look "
                    "something up or mentions Wikipedia, not for what you already know. Look up one topic once. If "
                    "that doesn't hold the answer, answer the user's latest question from what you know.",
     "parameters": {"type": "object", "required": ["topic"],
                    "properties": {"topic": {"type": "string",
                                             "description": "The likely title of the article, such as Ada Lovelace, with "
                                                            "any mishearing corrected. Not a question."}}}},
    {"name": "post_item",
     "description": "Save something for the user by posting it to their Discord channel. Use it only when they ask "
                    "to add to a list, take a note, or post or send a message.",
     "parameters": {"type": "object", "required": ["kind", "text"],
                    "properties": {"kind": {"type": "string", "enum": outbox.KINDS},
                                   "text": {"type": "string", "description": "The item alone, in the user's words"}}}},
    {"name": "read_items",
     "description": "Read the latest posts in the user's Discord channel aloud to them, newest first. "
                    "You are not told what they say.",
     "parameters": {"type": "object",
                    "properties": {"count": {"type": "integer", "description": f"1 to {MAX_READ}"},
                                   "kind": {"type": "string", "enum": outbox.KINDS,
                                            "description": "Leave out for every kind"},
                                   "sender": {"type": "string",
                                              "description": "The device or person that posted them, such as kitchen, or "
                                                             "this device. Leave out unless the user named one; 'my' "
                                                             "means everyone's."}}}},
    {"name": "set_reminder",
     "description": "Remind the user of something. With seconds, it is said aloud then. With neither seconds nor "
                    "when, it goes on their to-do list. Work out seconds for a clock time in the next 24 hours, "
                    "using get_date_time. For a later or repeated time give when, and the user is told that this "
                    "is not possible yet.",
     "parameters": {"type": "object", "required": ["text"],
                    "properties": {"text": {"type": "string", "description": "What to do, without the time"},
                                   "seconds": {"type": "integer", "description": f"From now, 1 to {MAX_TIMER_S}"},
                                   "when": {"type": "string", "description": "Such as on April 10, or every Monday"}}}},
    {"name": "cancel_timers", "description": "Cancel every running timer and timed reminder."},
]

# What these say is spoken, but never sent to the AI service.
PRIVATE = {"read_items"}


def whole_number(value, name: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value):
        raise ValueError(f"{name} must be a whole number")
    if not low <= value <= high:
        raise ValueError(f"{name} must be from {low} to {high}")
    return int(value)


def duration_words(seconds: int) -> str:
    parts = []
    for size, unit in ((3600, "hour"), (60, "minute"), (1, "second")):
        count, seconds = divmod(seconds, size)
        if count:
            parts.append(f"{count} {unit}{'' if count == 1 else 's'}")
    return " and ".join(parts) or "0 seconds"


class Tools:
    def __init__(self, light: Light, announce, loudness: volume.Volume,
                 forecaster: weather.Weather | None = None, poster: outbox.Outbox | None = None,
                 reader: discord_reader.Reader | None = None, moving_ears: ears.Ears | None = None):
        """announce(text) speaks from another thread once the device is free."""
        self.light = light
        self.announce = announce
        self.loudness = loudness
        self.forecaster = forecaster or weather.Weather()
        self.poster = poster or outbox.Outbox(discord_webhook.Discord())
        self.reader = reader or discord_reader.Reader()
        self.ears = moving_ears or ears.Ears()
        self.service = None  # the AI service, if there is one
        self.look_for_alexa = lambda: None  # returns what checks Alexa, if she is set up by now
        self.timers = {}  # threading.Timer -> (what it is, end time, what to say then)
        self.lock = threading.Lock()

    def offered(self) -> list:
        """The tools to tell an AI service about: all that work on this Pi."""
        return [d for d in DECLARATIONS if d["name"] != "wiggle_ears" or self.ears.can_move()]

    def call(self, name: str, args: dict):
        """Run a declared tool. Unknown names and bad arguments raise ValueError."""
        if name not in {d["name"] for d in DECLARATIONS}:
            raise ValueError(f"There is no tool called {name}")
        method = getattr(self, name)
        try:
            inspect.signature(method).bind(**args)
        except TypeError as error:
            raise ValueError(f"Wrong arguments for {name}") from error
        return method(**args)

    def post_item(self, kind, text):
        return self.poster.post(kind, text)

    def discord_setup(self) -> str:
        """What Discord is set up for, in words. Looked up each time, as it can be added later."""
        try:
            self.poster.service.check()
        except OSError:
            return ""  # reading needs the webhook too
        return "Discord" if self.reader.token_file.exists() else "Discord for posting only"

    def read_items(self, count=NORMAL_READ, kind=None, sender=None):
        count = min(whole_number(count, "count", 1, 10**6), MAX_READ)
        if kind is not None and kind not in outbox.KINDS:
            raise ValueError(f"kind must be one of {', '.join(outbox.KINDS)}")
        if sender is not None:
            sender = " ".join(str(sender).split())
            if not discord_reader.name_key(sender):
                raise ValueError("sender must be a name")
            if sender.lower() in THIS_DEVICE:
                sender = whoami.device_name()
        try:
            posts = self.reader.latest(count, kind, sender)
        except discord_reader.Problem as problem:
            return str(problem)
        except OSError as error:
            print(f"Reading failed: {error}", file=sys.stderr, flush=True)
            return "I can't reach Discord right now."
        name = {"todo": "to-do", None: "post"}.get(kind, kind)
        whose, by = ("The", f" from {sender}") if sender else ("Your", "")
        if not posts:
            return f"I didn't find any {name}s{by}."
        intro = (f"{whose} latest {name}{by}:" if len(posts) == 1
                 else f"{whose} latest {len(posts)} {name}s{by}, newest first.")
        said = [("" if kind else {"todo": "To-do: "}.get(p.kind, f"{p.kind.capitalize()}: ")) + p.text for p in posts]
        return " ".join([intro, *(s if s[-1] in ".?!" else f"{s}." for s in said)])

    def set_led(self, on):
        if not isinstance(on, bool):
            raise ValueError("on must be true or false")
        self.light.keep("on" if on else "off")
        return f"The light is {'on' if on else 'off'}."

    def flash_led(self, times):
        times = whole_number(times, "times", 1, MAX_FLASHES)
        self.light.flash(times)
        return f"I flashed the light {times} time{'' if times == 1 else 's'}."

    def pulse_led(self, times=None, breathe=False):
        if not isinstance(breathe, bool):
            raise ValueError("breathe must be true or false")
        if times is None:
            self.light.keep("breathe" if breathe else "pulse")
            return f"The light is {'breathing' if breathe else 'pulsing'}."
        times = whole_number(times, "times", 1, MAX_PULSES)
        self.light.pulse(times, breathe)
        return f"I {'breathed' if breathe else 'pulsed'} the light {times} time{'' if times == 1 else 's'}."

    def wiggle_ears(self):
        return "Watch my ears." if self.ears.wiggle() else "My ears can't move."

    def set_volume(self, percent=None, change=None):
        if (percent is None) == (change is None):
            raise ValueError("Give either percent or change")
        before = self.loudness.percent
        if change is None:
            percent = whole_number(percent, "percent", 0, 100)
        elif change in ("up", "down"):
            percent = before + (volume.STEP if change == "up" else -volume.STEP)
        else:
            raise ValueError("change must be up or down")
        self.loudness.set(percent)
        now = self.loudness.percent
        if change and now == before:
            return f"The volume is already at its {'highest' if change == 'up' else 'lowest'}."
        return f"The volume is {now} percent."

    def get_volume(self):
        return f"The volume is {self.loudness.percent} percent."

    def set_timer(self, seconds, label=""):
        seconds = whole_number(seconds, "seconds", 1, MAX_TIMER_S)
        label = " ".join(str(label).split())[:40]
        what = f"{label} timer" if label else "timer"
        self._start(seconds, what, f"Your {what} is done.")
        return f"{label.capitalize() + ' timer' if label else 'Timer'} set for {duration_words(seconds)}."

    def set_reminder(self, text, seconds=None, when=None):
        text = " ".join(str(text).split())[:200].rstrip(".")
        if not text:
            raise ValueError("text must say what to do")
        if when or seconds is not None and whole_number(seconds, "seconds", 1, 10**9) > MAX_TIMER_S:
            return ("I can't set reminders for a date yet, so nothing is set. "
                    "Do you want it on your to-do list instead?")
        if seconds is None:
            return self.post_item("todo", text)
        self._start(whole_number(seconds, "seconds", 1, MAX_TIMER_S), f"reminder, {text},", f"Reminder: {text}.")
        return f"I'll remind you in {duration_words(int(seconds))}: {text}."

    def _start(self, seconds, what, say):
        with self.lock:
            if len(self.timers) >= MAX_TIMERS:
                raise ValueError(f"There are already {MAX_TIMERS} timers")
            timer = threading.Timer(seconds, lambda: self._finish(timer))
            timer.daemon = True
            self.timers[timer] = (what, time.monotonic() + seconds, say)
            timer.start()

    def _finish(self, timer):
        with self.lock:
            found = self.timers.pop(timer, None)
        if found:
            self.announce(found[2])

    def cancel_timers(self):
        with self.lock:
            reminders = sum(what.startswith("reminder, ") for what, _, _ in self.timers.values())
            counts = {"timer": len(self.timers) - reminders, "reminder": reminders}
            for timer in self.timers:
                timer.cancel()
            self.timers.clear()
        said = [f"{count} {name}{'' if count == 1 else 's'}" for name, count in counts.items() if count]
        return f"Cancelled {' and '.join(said)}." if said else "No timers are running."

    def list_timers(self):
        with self.lock:
            left = [(what, max(0, round(end - time.monotonic()))) for what, end, _ in self.timers.values()]
        return " ".join(f"Your {what} has {duration_words(seconds)} left." for what, seconds in left) or "No timers are running."

    def get_device_status(self, about="all"):
        memory = dict(line.split(":") for line in Path("/proc/meminfo").read_text().splitlines())
        facts = {
            "temperature": f"My processor is at {round(int(Path(THERMOMETER).read_text()) / 1000)} degrees Celsius.",
            "memory": f"I have {int(memory['MemAvailable'].split()[0]) // 1024} megabytes of memory free.",
            "storage": f"I have {shutil.disk_usage('/').free // 10**9} gigabytes of storage free.",
            "uptime": "I have been running for "
                      f"{duration_words(int(float(Path('/proc/uptime').read_text().split()[0])) // 60 * 60)}.",
        }
        if about == "all":
            return " ".join(facts.values())
        if about not in facts:
            raise ValueError(f"about must be one of {', '.join(STATUS)}")
        return facts[about]

    def get_setup(self, about="all"):
        setup_facts.setup.discord = self.discord_setup()
        self.look_for_alexa()  # which updates setup.alexa
        return setup_facts.setup.describe(about)

    def run_self_test(self):
        import self_test  # here, because it needs assistant.py, which needs this file
        self.light.waiting()
        try:
            return self_test.run(self)
        finally:
            self.light.working()

    def get_date_time(self, wanted="other", zone=""):
        """wanted is for commands.py. Models aren't told of it: they chose the time here when asked about elsewhere."""
        try:
            now = datetime.now(ZoneInfo(zone)) if zone else datetime.now().astimezone()
        except (ValueError, OSError, TypeError, AttributeError, KeyError) as error:
            raise ValueError("zone must be an IANA time zone, such as Asia/Tokyo") from error
        clock, day = f"{now:%I:%M %p}".lstrip("0"), f"{now:%A, %B} {now.day}"
        if wanted == "time":
            return f"It is {clock}."
        if wanted == "date":
            return f"Today is {day}."
        if wanted == "both":
            return f"It is {clock} on {day}."
        if wanted != "other":
            raise ValueError(f"wanted must be one of {', '.join(MOMENTS)}")
        return {"now": now.strftime("%A %d %B %Y, %H:%M %Z (UTC%z)")}

    def get_weather(self, when="today", place=""):
        return self.forecaster.report(place, when)

    def look_up_topic(self, topic, brief=False):
        """brief is for commands.py. A model isn't told of it, and gets more, to answer questions from."""
        return wikipedia.look_up(topic, details=not brief)

    def set_home(self, place):
        if not isinstance(place, str) or not place.strip():
            raise ValueError("place must be the name of a town")
        return self.forecaster.set_home(place)
