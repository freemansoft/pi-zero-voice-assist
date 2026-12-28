# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The wake phrases to choose from. The detector comes with a model for each."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Phrase:
    words: str
    model: str  # in pymicro_wakeword
    spelling: str  # a pattern for the many ways that Whisper writes it, in lower case
    cutoff: float = 0.5  # from 0 to 1; raise it if the assistant wakes by mistake

    def remove_from(self, text: str) -> str:
        """Remove the phrase from the start of a request."""
        return re.sub(rf"^\W*(?:{self.spelling})\b\W*", "", text, flags=re.IGNORECASE)


HEY = r"(?:(?:hey|hay|he|hi|they|a|okay)\W+)?"

# In a live trial of "Hey Jarvis", a cutoff of 0.5 heard 14 of 15 tries at up to across
# the room, and 0.97 (the model's default) heard 12. The others were only tried with
# computer voices: of 56 quiet clips, 0.5 heard 51 for jarvis, 54 for nabu, 56 for
# mycroft and 42 for alexa. At 0.5, nabu also woke for "OK Jarvis", both live and in 6 of 44
# clips. At 0.7 it woke for none, and still heard as many of "Okay Nabu" (41 of 44).
# At 0.5, mycroft woke by mistake 18 times in 62 minutes of quiet talk by computer voices, and at 0.95
# (the model's default) 3 times. Both heard all 63 of its clips. jarvis made no mistakes at 0.5.
PHRASES = {
    "jarvis": Phrase("Hey Jarvis", "hey_jarvis", HEY + r"j[aeiou]+r?[vb][aeiou]+r?[sc]e?"),
    "nabu": Phrase("Okay Nabu", "okay_nabu",
                   # Without "okay", only close spellings: "Nova Scotia" is a place.
                   r"o\W?k(?:ay)?\W*n[aeiou]+h?[bv]h?[aeiou]+h?|n[ae]+h?b(?:u|oo|ou)h?|o\W?k(?:ay)?\W*now(?:\W+uh)?",
                   cutoff=0.7),
    "mycroft": Phrase("Hey Mycroft", "hey_mycroft", HEY + r"m[iy]\W?[ck]r[aeo]+(?:ff?|s|pp?)(?:t|ed)", cutoff=0.95),
    "alexa": Phrase("Alexa", "alexa", r"(?:hey\W+)?[aei]l[ae]x(?:a|er|uh)"),
}
DEFAULT = "jarvis"
