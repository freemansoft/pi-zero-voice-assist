# Gemini

[Back to the README](../README.md)

Gemini is Google's large language model (LLM), which runs in the cloud. It is the fallback for
requests that the Pi can't handle.

The Pi first compares your words with [patterns that it knows](local-requests.md). If none match,
it sends the text to Gemini. Gemini works out what you meant. It then replies, or tells the Pi
which [tool](../README.md#tools) to use.

Gemini is optional. You can use [another AI service](openai.md) or [none](../README.md#local-only-mode).
[Setting it up](#set-it-up) is at the end.

## What is sent

- **The text** of your request. The last few go too, with their answers, if within 5 minutes.
- **Instructions,** and a description of each [tool](../README.md#tools).
- **What a tool says,** such as the time, if Gemini has to use it.
- **Never** the audio, or [your Discord posts](setup-discord.md#reading).

Google may use text from the free tier to improve its products. People may review it.

## Model failure and fallback

Google took 0.5 to 6.6 s for similar short questions. Sometimes it refuses. So the program
asks several models, in this order:

| | Model | Why |
|---|---|---|
| 1 | `gemini-3-flash-preview` | Better answers, but only 20 requests a day are free |
| 2 | `gemini-3.5-flash-lite` | Quick and dependable. Handles everything once the first runs out |
| 3 | `gemini-3.5-flash-lite` again | A second try is often quicker than waiting |
| 4 | `gemini-helium` | Clever, but often too busy |

It asks the next after 1 second, or at once if one refuses. It uses the first good answer:

```mermaid
sequenceDiagram
    participant Gem as gemini.py, fallback.py
    participant A as gemini-3-flash-preview
    participant B as gemini-3.5-flash-lite
    Gem->>A: request
    Note over Gem,B: 1 s, no answer
    Gem->>B: the same request
    B-->>Gem: answer (0.6 s later)
    Note over Gem: Used after 1.6 s in all
    A-->>Gem: answer (after 6 s): ignored
    Note over Gem,B: If the first had refused, the program<br/>would have asked the second at once
```

- **Nothing happens twice.** Tools only run for the answer that the program uses.
- **The program skips a model over its limit,** until Google says it is ready.
- **A bad key** stops the search, because no other model would accept it.
- **Each round trip** can use up to four requests of your free limits.

To change the order, edit `MODELS` in `voice/gemini.py`. `NEXT_AFTER_S` is the wait. The
`GEMINI_MODEL` environment variable replaces the list, with commas between names. It only
works when you start the program by hand.

## How it works

[How requests are answered](how-requests-are-answered.md) has diagrams of whole requests. It
also shows [how the AI service chooses a tool](how-requests-are-answered.md#how-the-ai-service-chooses-a-tool-and-its-values).

## Where the code is

| File | Does |
|---|---|
| `voice/gemini.py` | All that is particular to Google: its format, models, limits and errors |
| `voice/ai_setup.py` | Asks for a key, saves it and tries it, for any service |
| `scripts/setup-gemini.sh` | Asks for the key |
| `voice/fallback.py` | Asks the next model, for any service |
| `voice/assistant.py` | Keeps the history, runs the tools and tidies the answer, for any service |
| `voice/tools.py` | Describes the tools to Gemini, in `DECLARATIONS` |
| `voice/destinations.py` | Chooses it, for `--destination gemini` |
| `~/.config/voice/gemini.key` on the Pi | Holds the key |

To replace Gemini, see [OpenAI-style services](openai.md) or [the other destinations](destinations.md).

## Manage your account

| In AI Studio | For |
|---|---|
| [API keys](https://aistudio.google.com/apikey) | Creating and deleting keys |
| [Usage](https://aistudio.google.com/usage) | What you have used |
| [Rate limits](https://aistudio.google.com/rate-limit) | How much each model allows |

## If something goes wrong

Run the check on its own to see more:

```bash
ssh -t zap@sparky "python3 voice/gemini.py --check"
```

| The assistant says | Do this |
|---|---|
| "I can't do that without a Gemini key" | [Save a key](#set-it-up), and restart the service |
| "Google didn't accept my key" | Save it again, or create a new one |
| "I've reached Google's usage limit" | Wait. Some last a minute, and others a day. [See yours](https://aistudio.google.com/rate-limit) |
| "I can't reach Google right now" | Check the Pi's network. The [log](../README.md#now-that-it-is-a-service) has the reason |

## Set it up

1. Create a key in [AI Studio](https://aistudio.google.com/apikey). Leave billing off to stay
   on the free tier.
2. Copy the program to the Pi, if you haven't yet:

   ```bash
   scripts/deploy-program.sh zap@sparky
   ```

3. Save the key. This also checks it, and replaces an old one:

   ```bash
   scripts/setup-gemini.sh zap@sparky
   ```

If you use another AI service or none, [install the service again](../README.md#start-at-boot).
Choose Gemini. Otherwise, just restart it:

```bash
ssh -t zap@sparky "sudo systemctl restart voice"
```

**Keep the key secret,** like a password.
