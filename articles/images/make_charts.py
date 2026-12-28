#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Draw the articles' charts and diagrams as PNG files, next to this script.

It writes SVG, and Google Chrome turns that into a PNG. Set CHROME if yours is somewhere else.

    python3 articles/images/make_charts.py
"""
import os
import subprocess
import tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
WIDTH = 800
BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#b4b4b4"
INK, SOFT, GRID = "#191919", "#666666", "#e4e4e4"


def text(x, y, words, size=15, color=INK, anchor="start", weight="normal", halo=False):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-weight="{weight}" stroke="#ffffff" stroke-width="{4 if halo else 0}" paint-order="stroke">{escape(words)}</text>')


def bar(x, y, width, color, height=22, rounded=True):
    """A bar with a square start and a rounded end."""
    r = min(4, width / 2) if rounded else 0
    return (f'<path d="M{x:.1f},{y} h{width - r:.1f} q{r},0 {r},{r} v{height - 2 * r} q0,{r} -{r},{r} '
            f'h-{width - r:.1f} z" fill="{color}"/>')


def line(x1, y1, x2, y2, color=GRID, width=1, extra=""):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}" {extra}/>'


def heading(title, subtitle):
    return [text(30, 38, title, 21, weight="bold"), text(30, 62, subtitle, 14, SOFT)]


def legend(entries, y, x=30):
    parts = []
    for color, name in entries:
        parts += [f'<rect x="{x}" y="{y - 11}" width="12" height="12" rx="3" fill="{color}"/>', text(x + 18, y, name, 14, SOFT)]
        x += 18 + 7.4 * len(name) + 24
    return parts


def save(name, height, parts):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" '
           f'font-family="Helvetica Neue, Helvetica, Arial, sans-serif"><defs>'
           f'<marker id="arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" markerHeight="8" '
           f'markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0,0 L8,4 L0,8 z" fill="{SOFT}"/></marker></defs>'
           f'<rect width="100%" height="100%" fill="#ffffff"/>{"".join(parts)}</svg>')
    with tempfile.TemporaryDirectory() as folder:
        page = Path(folder) / "chart.html"
        page.write_text(f'<!doctype html><meta charset="utf-8"><style>body{{margin:0}}svg{{display:block}}</style>{svg}')
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                        f"--user-data-dir={folder}/profile", f"--window-size={WIDTH},{height}",
                        f"--screenshot={HERE / name}", page.as_uri()], check=True, capture_output=True, timeout=60)
    print(name)


def memory_budget():
    """Peaks from docs/speech-to-text.md, docs/text-to-speech.md and Memory in the README."""
    base = 156  # Linux about 100, the program and wake word detector about 56
    rows = [("Whisper base and RHVoice", 140, 40, 340), ("Whisper tiny and Piper", 104, 194, 455), ("Whisper base and Piper", 140, 194, 490)]
    left, scale, top = 30, 730 / 950, 150
    parts = heading("What fits in memory", "Every part at its peak at the same moment, in MB. Totals are estimates")
    parts += legend([(GRAY, "Linux and my program"), (BLUE, "Speech-to-text"), (ORANGE, "Text-to-speech")], 92)
    bottom = top + 66 * len(rows)
    for tick in range(0, 1000, 200):
        parts += [line(left + tick * scale, top - 6, left + tick * scale, bottom), text(left + tick * scale, bottom + 20, str(tick), 13, SOFT, "middle")]
    for index, (name, hearing, speaking, total) in enumerate(rows):
        y, x = top + 66 * index + 26, left
        parts.append(text(left, y - 8, name, 15, halo=True))
        for part, (size, color) in enumerate([(base, GRAY), (hearing, BLUE), (speaking, ORANGE)]):
            parts.append(bar(x, y, size * scale - (2 if part < 2 else 0), color, rounded=part == 2))
            x += size * scale
        parts.append(text(x + 8, y + 16, str(total), 15, weight="bold"))
    for limit, name in [(415, "512 MB Pi: 415 usable"), (904, "1 GB Pi: 904 usable")]:
        x = left + limit * scale
        parts += [line(x, top - 14, x, bottom, SOFT, 1.5, 'stroke-dasharray="6 4"'), text(x, top - 20, name, 13, SOFT, "middle")]
    save("memory-budget.png", bottom + 40, parts)


def compare(file, title, subtitle, names, panels):
    """A bar for each name in each panel, which has a title, the values, the longest bar's value and a format."""
    parts = heading(title, subtitle)
    top = 116
    for row, name in enumerate(names):
        parts.append(text(30, top + 40 * row + 16, name))
    for column, (title, values, most, form) in enumerate(panels):
        x = 160 + 212 * column
        parts += [text(x, top - 16, title, 14, SOFT), line(x - 0.5, top - 6, x - 0.5, top + 112)]
        for row, value in enumerate(values):
            width = value / most * 135
            parts += [bar(x, top + 40 * row, width, BLUE), text(x + width + 7, top + 40 * row + 16, form.format(value))]
    save(file, top + 130, parts)


def speech_to_text():
    compare("speech-to-text.png", "Three speech-to-text models on a Pi Zero 2 W", "25 requests in computer voices. The times are for up to 4 seconds of speech",
            ["Whisper base", "Whisper tiny", "Moonshine base"],
            [("Fully right, near", [79, 62, 73], 100, "{}%"), ("Longest time", [3.8, 2.5, 2.0], 3.8, "{} s"), ("Peak memory", [140, 104, 285], 285, "{} MB")])


def bigger_models():
    """27 and 28 December 2026, from docs/speech-to-text.md."""
    compare("bigger-models.png", "Bigger speech-to-text models on a Pi 400", "100 recordings of requests in computer voices, half near and half far",
            ["Whisper base", "Whisper small", "Parakeet"],
            [("Fully right, of 100", [73, 83, 85], 100, "{}"), ("Usual time", [1.3, 4.9, 1.6], 4.9, "{} s"), ("Peak memory", [149, 336, 823], 823, "{} MB")])


def real_voice():
    groups = [("Whisper base", 79, 90), ("Moonshine base", 73, 40)]
    left, scale, top = 160, 5.6, 122
    parts = heading("With a real person, Moonshine fell behind", "Requests that came out fully right")
    parts += legend([(BLUE, "Computer voices, near"), (ORANGE, "A real person")], 92)
    bottom = top + 76 * len(groups)
    for tick in (0, 25, 50, 75, 100):
        parts += [line(left + tick * scale, top - 6, left + tick * scale, bottom), text(left + tick * scale, bottom + 20, f"{tick}%", 13, SOFT, "middle")]
    for index, (name, computer, person) in enumerate(groups):
        y = top + 76 * index + 8
        parts.append(text(30, y + 28, name))
        for value, color, down in [(computer, BLUE, 0), (person, ORANGE, 24)]:
            parts += [bar(left, y + down, value * scale, color), text(left + value * scale + 7, y + down + 16, f"{value}%")]
    parts.append(text(30, bottom + 50, "Real person: Whisper got 36 of 40 requests right, and Moonshine 4 of 10. They were different requests.", 13, SOFT))
    save("real-voice.png", bottom + 68, parts)


def voice_memory():
    groups = [("Flite slt", None, 15), ("RHVoice slt", 8, 20), ("Kitten TTS 2 Pico", 8, 111), ("Piper lessac-low", 63, 194)]
    left, scale, top = 170, 2.7, 122
    parts = heading("A small download can need a lot of memory", "Text-to-speech on a Pi Zero 2 W, in MB")
    parts += legend([(BLUE, "Voice file"), (ORANGE, "Peak memory")], 92)
    bottom = top + 68 * len(groups)
    for tick in range(0, 201, 50):
        parts += [line(left + tick * scale, top - 6, left + tick * scale, bottom), text(left + tick * scale, bottom + 20, str(tick), 13, SOFT, "middle")]
    for index, (name, size, peak) in enumerate(groups):
        y = top + 68 * index + 6
        parts.append(text(30, y + 28, name))
        if size is None:
            parts.append(text(left + 7, y + 16, "Built in", 14, SOFT))
        else:
            parts += [bar(left, y, size * scale, BLUE), text(left + size * scale + 7, y + 16, str(size))]
        parts += [bar(left, y + 24, peak * scale, ORANGE), text(left + peak * scale + 7, y + 40, str(peak))]
    save("voice-memory.png", bottom + 40, parts)


def box(x, y, width, height, title, note="", fill="#ffffff", stroke=SOFT, color=INK, extra=""):
    middle = y + height / 2
    parts = [f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.5" {extra}/>']
    parts.append(text(x + width / 2, middle + (-3 if note else 5), title, 15, color, "middle", "bold"))
    if note:
        parts.append(text(x + width / 2, middle + 16, note, 13, SOFT, "middle"))
    return parts


def sound_and_pwm():
    parts = heading("I2S carries the sound, so PWM is free for servos", "How the Raspberry Pi connects to the Voice HAT v1")
    for x, name in [(30, "Raspberry Pi"), (500, "Voice HAT v1")]:
        parts += [f'<rect x="{x}" y="86" width="270" height="404" rx="12" fill="#f6f6f6"/>', text(x + 135, 112, name, 16, anchor="middle", weight="bold")]
    parts += box(50, 128, 230, 138, "I2S", "sound as digital data", "#e6f1fe", BLUE)
    parts += box(520, 128, 230, 56, "Two microphones", "turn analog sound into data", "#e6f1fe", BLUE)
    parts += box(520, 210, 230, 56, "Amplifier", "turns data into analog sound", "#e6f1fe", BLUE)
    parts += box(50, 294, 230, 104, "Hardware PWM", "two channels", "#fdebe2", ORANGE)
    parts += box(520, 294, 230, 44, "Servo header 4", "", "#fdebe2", ORANGE)
    parts += box(520, 354, 230, 44, "Servo header 2", "", "#fdebe2", ORANGE)
    parts += box(50, 418, 230, 56, "The Pi's own analog sound", "turned off: it used both channels", "#ffffff", GRAY, SOFT, 'stroke-dasharray="6 4"')
    arrow = 'marker-end="url(#arrow)"'
    for y1, x1, x2, label in [(144, 516, 284, "GPIO 20: sound in"), (250, 284, 516, "GPIO 21: sound out"),
                              (316, 284, 516, "GPIO 12: PWM0"), (376, 284, 516, "GPIO 13: PWM1")]:
        parts += [line(x1, y1, x2, y1, SOFT, 1.5, arrow), text(390, y1 - 7, label, 13, anchor="middle")]
    parts += [line(284, 197, 484, 197, SOFT, 1.5), line(484, 172, 484, 222, SOFT, 1.5), line(484, 172, 516, 172, SOFT, 1.5, arrow),
              line(484, 222, 516, 222, SOFT, 1.5, arrow), text(384, 190, "GPIO 18 and 19: clocks", 13, anchor="middle")]
    save("sound-and-pwm.png", 510, parts)


def servo_pulses():
    rows = [("One end: 0.6 ms", 0.6, "duty_cycle 600000"), ("Middle: 1.5 ms", 1.5, "duty_cycle 1500000"), ("The other end: 2.4 ms", 2.4, "duty_cycle 2400000")]
    left, scale, top = 30, 730 / 24, 92
    parts = heading("The length of the pulse sets the servo's angle", "One pulse every 20 ms. The two ends are the ones I used for my servos")
    bottom = top + 84 * len(rows)
    for tick in range(0, 21, 5):
        parts += [line(left + tick * scale, top, left + tick * scale, bottom), text(left + tick * scale, bottom + 20, f"{tick} ms", 13, SOFT, "middle" if tick else "start")]
    for index, (name, pulse, setting) in enumerate(rows):
        high, low = top + 84 * index + 32, top + 84 * index + 66
        on, again, off = left + pulse * scale, left + 20 * scale, left + (20 + pulse) * scale
        path = f"M{left},{low} V{high} H{on:.1f} V{low} H{again:.1f} V{high} H{off:.1f} V{low} H{left + 24 * scale:.1f}"
        parts += [f'<rect x="{x:.1f}" y="{high}" width="{pulse * scale:.1f}" height="{low - high}" fill="{BLUE}" fill-opacity="0.12"/>' for x in (left, again)]
        parts += [f'<path d="{path}" fill="none" stroke="{BLUE}" stroke-width="2" stroke-linejoin="round"/>',
                  text(left + 5.4 * scale, high + 6, name, 15, halo=True), text(left + 5.4 * scale, high + 23, setting, 13, SOFT, halo=True)]
    save("servo-pulses.png", bottom + 38, parts)


STEPS = [(GRAY, "Waiting for you to finish"), (BLUE, "Speech-to-text"), (ORANGE, "AI service"), (AQUA, "Starting to speak")]


def seconds_axis(left, scale, top, bottom, last, step):
    parts = []
    for tick in range(0, last + 1, step):
        x = left + tick * scale
        parts += [line(x, top, x, bottom), text(x, bottom + 20, f"{tick} s", 13, SOFT, "middle" if tick else "start")]
    return parts


def first_morning():
    """23 December 2026, from the log. Now is worked out from docs/speech-to-text.md and docs/how-requests-are-answered.md."""
    rows = [("The first version", [1.0, 5.1, 5.8, 3.4], "15.3 s"), ("Now", [2.0, 2.5, 0, 1.0], "about 5.5 s")]
    left, scale, top = 30, 660 / 15.3, 112
    bottom = top + 72 * len(rows)
    parts = heading('"What day is today?"', "From when you stop talking to the first sound of the reply, on a Pi Zero 2 W") + legend(STEPS, 92)
    parts += seconds_axis(left, scale, top, bottom, 15, 5)
    for index, (name, sizes, total) in enumerate(rows):
        y, x = top + 72 * index + 34, left
        parts.append(text(left, y - 8, name, 15, halo=True))
        for step, size in enumerate(sizes):
            if size:
                width = size * scale
                parts += [bar(x, y, width - (0 if step == 3 else 2), STEPS[step][0], rounded=step == 3),
                          text(x + width / 2 - 1, y + 16, str(size), 13, "#ffffff" if step == 1 else INK, "middle")]
                x += width
        parts.append(text(x + 8, y + 16, total, 15, weight="bold", halo=True))
    parts.append(text(30, bottom + 50, "Now adds up typical times. Speech-to-text starts during the wait, so its 2.5 s is what is left after that.", 13, SOFT))
    save("first-morning.png", bottom + 68, parts)


def early_start():
    """Typical times on a Pi 3. Speech-to-text from docs/speech-to-text.md, the rest from its log, 25 to 27 December 2026.

    Whisper starts after 0.4 seconds, as it has since 28 December.
    """
    left, scale, top = 30, 690 / 8, 112
    groups = [("Without the early start", 2.0), ("With the early start", 0.4)]
    bottom = top + 100 * len(groups)
    parts = heading("Speech-to-text starts before the wait is over", "A short question for an AI service, on a Pi 3. Zero is when you stop talking") + legend(STEPS, 92)
    parts += seconds_axis(left, scale, top, bottom, 8, 1)
    for index, (name, begin) in enumerate(groups):
        y = top + 100 * index + 34
        parts += [text(left, y - 8, name, 15, halo=True), bar(left, y, 2 * scale, GRAY)]
        at = begin
        for step, size in [(1, 3.1), (2, 1.0), (3, 1.4)]:
            parts.append(bar(left + at * scale, y + 26, size * scale - (0 if step == 3 else 2), STEPS[step][0], rounded=step == 3))
            at += size
        parts.append(text(left + at * scale + 7, y + 42, f"{at:.1f} s", 15, weight="bold", halo=True))
    save("early-start.png", bottom + 38, parts)


def first_sound():
    """From docs/text-to-speech.md."""
    groups = [("40 GPIO pins", 2.3, 0.9), ("50 states", 2.0, 0.9), ("The Eiffel Tower", 2.5, 1.2), ("Old and new models", 3.8, 1.2)]
    left, scale, top = 180, 140, 122
    bottom = top + 68 * len(groups)
    parts = heading("A shorter first phrase is heard sooner", "Time until the first sound of four replies, with Piper on a Pi 3")
    parts += legend([(GRAY, "Before"), (BLUE, "With the first phrase split")], 92) + seconds_axis(left, scale, top - 6, bottom, 4, 1)
    for index, (name, before, after) in enumerate(groups):
        y = top + 68 * index + 6
        parts.append(text(30, y + 28, name))
        for value, color, down in [(before, GRAY, 0), (after, BLUE, 24)]:
            parts += [bar(left, y + down, value * scale, color), text(left + value * scale + 7, y + down + 16, f"{value} s", halo=True)]
    save("first-sound.png", bottom + 38, parts)


ARROW = 'marker-end="url(#arrow)"'
PALE_BLUE, PALE_ORANGE = "#e6f1fe", "#fdebe2"


def arrow(*points):
    """A line through the points, with a head at the end."""
    path = " ".join(f"{x},{y}" for x, y in points)
    return f'<polyline points="{path}" fill="none" stroke="{SOFT}" stroke-width="1.5" {ARROW}/>'


def architecture():
    parts = heading("Inside the assistant", "From your voice to the reply")
    for x, width, name in [(30, 510, "On the Raspberry Pi"), (610, 160, "On the internet")]:
        parts += [f'<rect x="{x}" y="86" width="{width}" height="376" rx="12" fill="#f6f6f6"/>', text(x + width / 2, 112, name, 16, anchor="middle", weight="bold")]
    for x, y, width, title, note, home in [
            (50, 132, 190, "Listen", "wake phrase or button", True), (330, 132, 190, "Speech-to-text", "Whisper or Parakeet", True),
            (330, 256, 190, "Request routing", "who responds?", True), (330, 380, 190, "Tools", "timers, light, look-ups", True),
            (50, 380, 190, "Text-to-speech", "and the speaker", True), (625, 256, 130, "LLM", "Gemini or Groq", False),
            (625, 380, 130, "Services", "such as weather", False)]:
        parts += box(x, y, width, 62, title, note, PALE_BLUE if home else PALE_ORANGE, BLUE if home else ORANGE)
    parts += [arrow((244, 163), (326, 163)), text(284, 155, "recording", 13, anchor="middle"),
              arrow((425, 198), (425, 252)), text(433, 230, "text", 13),
              arrow((425, 322), (425, 376)), text(433, 354, "tool to use", 13),
              arrow((326, 411), (244, 411)), text(286, 403, "result", 13, anchor="middle"),
              arrow((326, 287), (145, 287), (145, 376)), text(236, 279, "the LLM's answer", 13, anchor="middle"),
              arrow((524, 274), (621, 274)), text(574, 266, "text", 13, anchor="middle"),
              arrow((621, 302), (524, 302)), text(574, 320, "answer or tool", 13, anchor="middle"),
              arrow((524, 398), (621, 398)), text(574, 390, "request", 13, anchor="middle"),
              arrow((621, 426), (524, 426)), text(574, 444, "result", 13, anchor="middle")]
    save("architecture.png", 482, parts)


def routes():
    rows = [("Set a timer for ten minutes", [("Pi knows it", 1), ("Timer tool", 1), ("Pi speaks", 1)]),
            ("Ask Wikipedia about Ada Lovelace", [("Pi knows it", 1), ("Look-up tool", 1), ("Wikipedia", 0), ("Pi speaks", 1)]),
            ("Give me three flashes", [("Pi doesn't know it", 1), ("LLM picks a tool", 0), ("Light tool", 1), ("Pi speaks", 1)]),
            ("How many states are there in the US?", [("Pi doesn't know it", 1), ("LLM answers", 0), ("Pi speaks", 1)])]
    parts = heading("Four requests, and who handles them", "After speech-to-text")
    parts += legend([(BLUE, "On the Pi"), (ORANGE, "On the internet")], 92)
    for index, (words, steps) in enumerate(rows):
        y = 134 + 92 * index
        parts.append(text(30, y, f"\u201c{words}\u201d", 15))
        for step, (name, home) in enumerate(steps):
            x = 30 + 190 * step
            parts += box(x, y + 12, 158, 42, name, "", PALE_BLUE if home else PALE_ORANGE, BLUE if home else ORANGE)
            if step:
                parts.append(arrow((x - 29, y + 33), (x - 4, y + 33)))
    save("routes.png", 134 + 92 * len(rows) - 18, parts)


if __name__ == "__main__":
    for draw in (memory_budget, speech_to_text, bigger_models, real_voice, voice_memory, sound_and_pwm, servo_pulses, first_morning, early_start, first_sound,
                 architecture, routes):
        draw()
