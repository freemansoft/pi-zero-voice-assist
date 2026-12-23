# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The requests that are handled on the Pi, without asking Google.

Each entry is a tool from tools.py, its arguments, and the ways to ask for it. Add as
many ways as you like, in lower case and without punctuation:

    turn the light on       these words exactly
    (turn|switch)           any one of these
    [please]                may be left out
    {percent}               a value, which becomes an argument; see SLOTS

You need not cover "please", "can you", "what's" or "ten" for 10: local.py deals with
those. The whole request has to match. Anything else goes to Gemini.
"""

SUMMARY = ("I handle simple requests for the light, volume, timers, time, date, my status and the weather by myself. "
           "For the weather, only the place is sent, to a service called Open Meteo. "
           "Everything else you ask goes to Google, as text.")

# Shorthand for wording that is used more than once.
WORDS = {
    "light": "[the|your|my] [button] (light|lights|led)",
    "volume": "[the|your] volume",
    "timer": "[all] [of] [the|my] (timer|timers)",
    "where": "(outside|here|at home|at my (home|house)|(in|for) {place})",
}

COMMANDS = [
    # The light
    ("set_led", {"on": True}, [
        "(turn|switch|put) {light} on",
        "(turn|switch|put) on {light}",
        "{light} on",
    ]),
    ("set_led", {"on": False}, [
        "(turn|switch|put) {light} off",
        "(turn|switch|put) off {light}",
        "{light} off",
        "stop (pulsing|flashing) [{light}]",
    ]),
    ("flash_led", {}, ["(flash|blink) {light} {times}"]),
    ("pulse_led", {}, ["pulse {light} [{times}]", "make {light} (pulse|breathe)"]),

    # The volume
    ("set_volume", {}, [
        "[set|turn|change|put] {volume} [up|down] [to|at] {percent}",
        "turn (up|down) {volume} to {percent}",
    ]),
    ("set_volume", {"change": "up"}, [
        "[turn] {volume} up",
        "turn up {volume}",
        "turn it up",
        "[speak|be] louder",
        "speak up",
        "(increase|raise) {volume}",
    ]),
    ("set_volume", {"change": "down"}, [
        "[turn] {volume} down",
        "turn down {volume}",
        "turn it down",
        "[speak|be] (quieter|softer)",
        "(decrease|lower|reduce) {volume}",
    ]),
    ("get_volume", {}, ["what is [the|your] [current] volume [level] [set to|at]", "how loud are you"]),

    # Timers
    ("set_timer", {}, [
        "[set|start|create] [a|an] [{label}] timer [for] {duration}",
        "[set|start|create] [a|an] {duration} [{label}] timer",
        "(set|start|create) (a|an) timer [for] {duration} (for [the]|called) {label}",
        "(set|start|create) (a|an) {duration} timer (for [the]|called) {label}",
    ]),
    ("cancel_timers", {}, ["(cancel|stop|clear|delete) {timer}"]),
    ("list_timers", {}, [
        "how (long|much time|much longer) (is|do i have) (left|remaining) [on {timer}]",
        "how (long|much time|much longer) [is] on {timer}",
        "(what|which) timers (are|do i have) (running|set)",
        "(list|check) {timer}",
    ]),

    # Date and time
    ("get_date_time", {"wanted": "time"}, [
        "what time is it [now|right now]",
        "what is the [current] time [now|right now]",
        "tell me the time",
    ]),
    ("get_date_time", {"wanted": "date"}, [
        "what (day|date) [of the week] is (it|today|it today)",
        "what is (the date|the day) [today]",
        "what is (today|today's date)",
        "tell me the date",
    ]),
    ("get_date_time", {"wanted": "both"}, [
        "what is the (date and time|time and date)",
        "what (day|date) and time is it",
    ]),

    # This device
    ("get_device_status", {"about": "temperature"}, [
        "how hot are you",
        "how hot is (the|your) (processor|cpu)",
        "what is (the|your) (processor|cpu) temperature",
        "what is your temperature",
    ]),
    ("get_device_status", {"about": "memory"}, [
        "how much [free] (memory|ram) is (free|left|available)",
        "how much [free] (memory|ram) do you have [free|left]",
    ]),
    ("get_device_status", {"about": "storage"}, [
        "how much [free] (disk space|storage|storage space|space) is (free|left|available|on this device)",
        "how much [free] (disk space|storage|storage space|space) do you have [free|left]",
    ]),
    ("get_device_status", {"about": "uptime"}, ["how long have you been (running|on|up)", "what is your uptime"]),
    ("get_device_status", {"about": "all"}, ["[what is] [the|your] [device] status [of (this|the|your) device]"]),

    # The weather
    ("get_weather", {"when": "now"}, [
        "[(what|how) is] [the] weather [like] [{when}] [{where}] [{when}]",
        "how (hot|cold|warm) is it [{when}] [{where}] [{when}]",
        "what is the temperature {where} [{when}]",
    ]),
    ("get_weather", {"when": "today"}, [
        "(what|how) (is|will) the weather [{when}] (going to be|be) [like] [{when}] [{where}] [{when}]",
        "[what is] [the] [weather] forecast [for] [{when}] [{where}] [{when}]",
        "(will it|is it going to) (rain|snow) [{when}] [{where}] [{when}]",
        "(do|will) i need an umbrella [{when}] [{where}] [{when}]",
    ]),
    ("set_home", {}, ["(set|change) [my] home [town|city] to {place}"]),

    # What is handled here. "say" is not a tool: the text is spoken as it is.
    ("say", {"text": SUMMARY}, [
        "(what|which) (commands|requests|questions|things) (stay|are|are kept) (local|private|on sparky|on the device|here)",
        "what stays (local|private|on sparky|on the device|here)",
        "(what|which) (commands|requests|questions|things) (do not|never) (go to|leave|use) (google|gemini|sparky|the device)",
        "what can you do without (google|gemini|the internet)",
        "(what|which) (commands|requests|questions|things) can you (do|handle) (locally|privately|yourself)",
    ]),
]
