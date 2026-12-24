# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""What setting up any AI service needs: asking for its key, saving that, and trying the service."""
import getpass
import os
import re
from pathlib import Path

from assistant import INSTRUCTIONS, SpokenError
from tools import DECLARATIONS


def ask_key(saved: str) -> str:
    """Ask without showing it. Return keeps the saved one, if any."""
    key = getpass.getpass(f"API key, or Return {'to keep the saved one' if saved else 'for none'}: ").strip() or saved
    if not re.fullmatch(r"[!-~]*", key):
        raise ValueError("A key can't have spaces or accents in it")
    return key


def save_privately(file: Path, text: str) -> None:
    """Replace the file in one step, so that only this user can ever read it."""
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_suffix(".part")
    part.unlink(missing_ok=True)
    with open(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as opened:
        opened.write(text)
    part.replace(file)
    print("Saved.")


def check(service, name: str) -> bool:
    """Ask a model to use a tool, without running it."""
    try:
        reply = service.ask(INSTRUCTIONS, [{"from": "user", "text": "Turn the light on."}], DECLARATIONS)
    except SpokenError as error:
        print(f"{name}: {error}")
        return False
    if [call["name"] for call in reply["calls"]] == ["set_led"]:
        print(f"{name} works, and it can use the tools.")
        return True
    print(f"{name} answered, but did not use the right tool. Another model may do better.")
    return False
