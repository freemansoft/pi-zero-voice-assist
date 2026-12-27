# Destinations

[Back to the README](../README.md)

A destination decides what answers your requests. It can be an AI service, such as Gemini or
Groq. It can also be the Pi alone, or code that you write.

You choose one destination for each Pi. Most of them work in two steps:

1. **The Pi tries first.** It handles [simple requests](../README.md#what-stays-on-the-pi) itself, such as
   "Set a timer for ten minutes".
2. **The AI service gets the rest.** It answers, or asks the Pi to use a [tool](../README.md#tools). A tool
   can turn on the light or get the weather. The Pi uses it, not the AI service.

[Alexa](alexa.md) is not a destination. If you set it up, requests that name Alexa skip both
steps. That is so with every destination.

```mermaid
flowchart TB
    you(["Your words, as text"])
    named{"Is it a request<br/>for Alexa?"}
    ready{"Is Alexa set up, with<br/>1 GB of memory or more?"}
    alexa["Ask Alexa"]
    cannot["The Pi says<br/>why it can't"]
    pi{"Can the Pi<br/>handle it?"}
    ai["Ask the AI service<br/>you chose"]
    needs{"Does it want<br/>a tool?"}
    tool["The Pi uses the tool,<br/>such as the light"]
    enough{"Can the Pi speak<br/>the result as it is?"}
    write["Ask the AI service again,<br/>with the result"]
    reply(["The Pi speaks or<br/>plays the reply"])
    you --> named
    named -->|"yes"| ready
    named -->|"no"| pi
    ready -->|"yes"| alexa
    ready -->|"no"| cannot
    alexa --> reply
    cannot --> reply
    pi -->|"yes"| reply
    pi -->|"no"| ai
    ai --> needs
    needs -->|"no"| reply
    needs -->|"yes"| tool
    tool --> enough
    enough -->|"yes"| reply
    enough -->|"no"| write
    write --> needs
```

The Pi can speak some results as they are, such as "The light is on". Others need a second
request. For example, you say "Ask Wikipedia how tall the Eiffel Tower is":

1. **First request:** the AI service asks for the Wikipedia article.
2. **The Pi gets the start of the article.** That is too long to read out.
3. **Second request:** the AI service gets that text, finds the height and writes the reply.

Sometimes it needs another tool before it can answer. That takes one more request.

Two AI services never work together. If Gemini fails, the request doesn't go to Groq. Each
service can have backup models of its own.

## Choose one

| Destination | Requests that the Pi can't handle go to |
|---|---|
| `gemini` (default) | [Google's Gemini](gemini.md) |
| `openai` | [An OpenAI-style service](openai.md), such as Groq, OpenAI, or Ollama on your Mac |
| `local` | Nowhere. The assistant says that it [can't do them](../README.md#local-only-mode) |
| `echo` | Nowhere. The assistant says all your words back, which is a test without a network |

Without a key, `gemini` works like `local`. So does `openai` before you set it up.

To change it, [set up the service again](../README.md#start-at-boot). It asks which to use, or you can name
one:

```bash
ssh -t zap@sparky "sudo bash voice/install-service.sh --destination openai"
```

**Add any other options you use,** because the script doesn't keep them.

## Skip the Pi

Add `--no-local` to send every request to the AI service, even "Turn the light on". This is
useful for testing how well a service uses the tools. It works with `gemini` and `openai`.

- **Simple requests take longer,** and no longer stay on the Pi.
- **Requests that name [Alexa](alexa.md)** still go to Amazon, if you set it up.
- **Some requests stop working,** such as "Never mind" and "Say that again". A tap still cancels.

## Write your own

For another AI service, try [the OpenAI-style one](openai.md) first. Many services work with it.

A destination is a function that takes your text and returns the reply. For example, to write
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
   DESTINATIONS = {"gemini": make_gemini, "openai": make_openai, "local": make_local, "echo": make_echo, "notes": make_notes}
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

Every destination but `echo` uses the tools. A new one gets them too, as `_tools` above.
To use them with another kind of AI service, copy how `voice/gemini.py` works with
`voice/assistant.py`. The top of `assistant.py` says what a service needs.
