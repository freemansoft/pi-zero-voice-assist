# Use something other than Gemini

[Back to the README](../README.md)

Your words go to a **destination** once Whisper has turned them into text. It sends back the
reply to speak. The rest stays the same.

| Destination | Does |
|---|---|
| `gemini` (normal) | Handles [simple requests](../README.md#what-stays-on-the-pi) on the Pi. Sends the rest to Gemini, which can use the [tools](../README.md#tools). Without a key, it works like `local` |
| `gemini-only` | Sends everything to Gemini, which can use the tools |
| `openai` | Handles simple requests on the Pi. Sends the rest to an [OpenAI-style service](openai.md), which can use the tools |
| `local` | Handles simple requests on the Pi, and [nothing else](../README.md#local-only-mode) |
| `echo` | Says "You said: ..." back to you, for testing without a network or a key |

For another AI service, or a model on your Mac, try [the OpenAI-style one](openai.md) first. A
destination is a function that takes your text and returns the reply. For example, to write
down what you say:

1. **Write it,** in `voice/destinations.py`. The import goes at the top, and the function
   above `DESTINATIONS`. The outer function runs once. The inner one runs for each request:

   ```python
   from pathlib import Path

   def make_notes(_tools):
       """Save what the user says to notes.txt in the home folder."""
       def save(text):
           with open(Path.home() / "notes.txt", "a", encoding="utf-8") as notes:
               notes.write(text + "\n")
           return "I wrote that down."
       return save
   ```

2. **Give it a name.** Add it to `DESTINATIONS`:

   ```python
   DESTINATIONS = {"gemini": make_gemini, "gemini-only": lambda tools: ask(tools, Gemini()), "openai": make_openai, "local": make_local, "echo": make_echo, "notes": make_notes}
   ```

3. **Try it with typed text.** Copy it to the Pi and stop the service first. To talk to it
   instead, leave out `--text 'Buy some milk'`:

   ```bash
   scripts/deploy.sh zap@sparky
   ssh -t zap@sparky "sudo systemctl stop voice"
   ssh -t zap@sparky "voice/venv/bin/python voice/voice_loop.py --destination notes --text 'Buy some milk'"
   ```

4. **Use it from now on:**

   ```bash
   ssh -t zap@sparky "sudo bash voice/install-service.sh --destination notes"
   ```

   Or go back to what you had with `sudo systemctl start voice`, on the Pi.

Only the Gemini and OpenAI-style destinations use the tools. A new one is given them, as `_tools` above.
To use them with another kind of AI service, copy how `voice/gemini.py` works with
`voice/assistant.py`. The top of `assistant.py` says what a service needs.
