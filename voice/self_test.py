# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Check that each service the assistant is set up with can be reached: "Run a self-test."

Each service has its own check, which logs in or fetches something small. None of them asks a
question, posts anything, or sends what the user said. So this can't tell whether an AI model answers well.
"""
import sys
import threading
import time

import wikipedia
from assistant import SpokenError
from discord_reader import Problem

WITHIN_S = 12  # for all of them, which run at the same time


def checks(tools) -> list[tuple]:
    """A name to say, and what to run, for everything that is set up."""
    found = [(tools.service.name, tools.service.check)] if tools.service else []
    if alexa := tools.look_for_alexa():
        found.append(("Alexa", alexa))
    if discord := tools.discord_setup():
        found.append((discord, tools.reader.reach))
    return [*found, ("the weather", tools.forecaster.reach), ("Wikipedia", wikipedia.reach)]


def problem_with(name: str, check) -> tuple[str, bool]:
    """What to say, or "" if it works, and whether the cause may be the network."""
    try:
        check()
        return "", False
    except (SpokenError, Problem) as error:
        return str(error), getattr(error, "kind", "") == "network"
    except Exception as error:
        print(f"Self-test: {name}: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
        return f"I can't reach {name} right now.", isinstance(error, OSError)


def listed(names: list[str]) -> str:
    return " and ".join(filter(None, (", ".join(names[:-1]), names[-1])))


def run(tools) -> str:
    found, results = checks(tools), {}

    def one(name, check):
        results[name] = problem_with(name, check)
    # Daemons, so that one that hangs can't stop the program from ending.
    threads = [threading.Thread(target=one, args=each, daemon=True) for each in found]
    for thread in threads:
        thread.start()
    end = time.monotonic() + WITHIN_S
    for thread in threads:
        thread.join(max(0, end - time.monotonic()))
    results = {name: results.get(name, (f"I got no answer from {name} in time.", True)) for name, _ in found}
    works = [name for name, (problem, _) in results.items() if not problem]
    problems = [problem for problem, _ in results.values() if problem]
    if not problems:
        return f"I can reach everything I'm set up with: {listed(works)}."
    if not works and all(network for _, network in results.values()):
        return "I can't reach any of my services, so check the internet connection."
    return " ".join([*([f"I can reach {listed(works)}."] if works else []), *problems])
