# OpenAI-style services

[Back to the README](../README.md)

Many AI services, also called large language model (LLM) services, support the OpenAI API. A
variety of vendors accept requests in that format. They include OpenAI itself, Groq and OpenRouter.
Programs such as Ollama and LM Studio accept them too, on your own computer.

LLM services are fallbacks for requests that the Pi can't handle. The Pi first compares your words
with [patterns that it knows](local-requests.md). If none match, it sends the text to the service.
The service works out what you meant, and replies.

**Tool integration** lets the service act, not just reply. It can have the Pi use a
[tool](../README.md#tools), such as a timer or the weather. Not every model supports this, so
[choose one that does](#choose-a-model).

The assistant uses one service at a time, so this takes the place of [Gemini](gemini.md).
[Setting it up](#set-it-up) is at the end.

## What to say

Ask as usual. The Pi also answers questions about its setup by itself, and
sends nothing:

| Say | You hear |
|---|---|
| "What AI model are you using?" | The models it asks, in order |
| "What is your setup?" | The speech model, the speaking program, the AI service, and what else is set up, such as Discord |
| "What did you hear?" | Your last request, and whether the Pi or the service handled it |

[This page has every wording](local-requests.md#its-setup).

## What is sent

This all goes to the service that you choose:

- **The text** of your request. The last few go too, with their answers, if within 5 minutes.
- **Instructions,** and a description of each tool.
- **What a tool says,** if the model has to use it.
- **The key,** if you gave one.
- **Never** the audio, or [your Discord posts](setup-discord.md#reading).

An address that starts with `http` only works on your own network. Others could read what it
carries, so the assistant refuses to use one on the internet.

## Model failure and fallback

If you gave several models, the assistant asks the next one when a model:

- **Refuses,** such as when it is over its limit, too busy, or missing.
- **Takes over 3 s,** for a service in the cloud. The slow model carries on, and the assistant uses the first answer.
- **Takes over 60 s,** for a server at home. It may have to load the model first.

What to know:

- **A slow answer can use two requests** of your limits, or more. Each model in the cloud gets 20 s at most.
- **At home, the assistant asks one model at a time,** so that the server never has to load two.
- **It skips a model over its limit** until the service says it is ready. That is a minute if it doesn't say.
- **A bad key,** or no connection, stops the search. No other model could help.
- **Tools don't run twice.** Only the answer that the assistant uses can run them.
- **If a model sends an answer twice,** the assistant only says it once. `gpt-oss-120b` on Groq has done this. The [log](../README.md#now-that-it-is-a-service) says "The answer came twice".
- **It never asks another service,** only the other models on this one.

## How it works

```mermaid
sequenceDiagram
    participant Local as local.py
    participant Main as assistant.py
    participant Open as openai_style.py
    participant AI as The service
    participant Tools as tools.py
    Local->>Main: a request that isn't simple
    Main->>Open: history, instructions, tools
    Open->>AI: the same, in OpenAI's format
    Note over Open,AI: If a model refuses or is too slow,<br/>ask the next one
    AI-->>Open: an answer, or a tool to use
    Open-->>Main: the same, in the program's own format
    opt A tool to use
        Main->>Tools: run it
        Tools-->>Main: result
        Note over Main,AI: Ask again, unless the Pi can<br/>speak the result as it is
    end
    Main-->>Local: words to speak
```

## Where the code is

| File | Does |
|---|---|
| `voice/openai_style.py` | All that is particular to this style: its format, settings and errors |
| `voice/ai_setup.py` | Asks for a key, saves it and tries it, for any service |
| `voice/fallback.py` | Asks the next model, for any service |
| `voice/assistant.py` | Keeps the history, runs the tools and tidies the answer, for any service |
| `voice/destinations.py` | Chooses it, for `--destination openai` |
| `scripts/setup-openai.sh` | Asks for the settings |
| `~/.config/voice/openai.json` on the Pi | Holds the address, models and key |

## Manage a Groq account

| In Groq's console | For |
|---|---|
| [API keys](https://console.groq.com/keys) | Creating and deleting keys |
| [Limits](https://console.groq.com/settings/limits) | How much each model allows |
| [Usage](https://console.groq.com/dashboard/usage) | What you have used |
| [Models](https://console.groq.com/docs/models) | The exact names to give in [the set-up](#set-it-up) |

## If something goes wrong

Run the check on its own to see more:

```bash
ssh -t zap@sparky "python3 voice/openai_style.py --check"
```

| The assistant says | Do this |
|---|---|
| "I can't do that until you set up an AI service" | Do step 2 of [the set-up](#set-it-up), then restart the service |
| "I can't reach the AI server on your network" | Check that the Mac is awake, and allows network access |
| "I can't reach …", and the name of a cloud service | Check the Pi's network. An address on the internet has to start with `https` |
| "… didn't accept my key" | Do step 2 of [the set-up](#set-it-up) again |
| "I've reached the usage limit" | Wait, or [add another model](#use-more-than-one-model) |
| "I can't find that AI model" | Check its name, such as with `ollama list` |
| "That AI model can't use my tools" | Choose another model |
| Slow answers | Choose a smaller model, or one that doesn't think first |

## Set it up

You need an address, the name of one or more models, and perhaps a key:

| Service | Address | Key |
|---|---|---|
| Ollama on your Mac | `http://your-mac.local:11434/v1` | None |
| LM Studio on your Mac | `http://your-mac.local:1234/v1` | None |
| OpenAI | `https://api.openai.com/v1` | Yes |
| Groq | `https://api.groq.com/openai/v1` | Yes, [from here](https://console.groq.com/keys) |
| OpenRouter | `https://openrouter.ai/api/v1` | Yes |
| Gemini, in this style | `https://generativelanguage.googleapis.com/v1beta/openai` | Your Gemini key |

We have only tried Ollama, Groq and Gemini. Check a cloud service's prices and limits first.

1. Copy the program to the Pi:

   ```bash
   scripts/deploy-program.sh zap@sparky
   ```

2. Save the address, models and key. This also checks each model:

   ```bash
   scripts/setup-openai.sh zap@sparky
   ```

3. Use it from now on. **Add any other options you use,** because the script doesn't keep them:

   ```bash
   ssh -t zap@sparky "sudo bash voice/install-service.sh --destination openai"
   ```

To go back to Gemini, run step 3 with `--destination gemini`. Without `--destination`, it asks you
which to use.

### Use more than one model

Give several models in step 2, best first, with commas between them. For Groq, that could be:

```text
openai/gpt-oss-120b,openai/gpt-oss-20b
```

Use each name exactly as the service lists it, including the part before the `/`. They all have to be on the same service. See [model failure and fallback](#model-failure-and-fallback).

### A model on your Mac

Ollama and LM Studio only answer the Mac itself at first. Turn on network access in their
settings. **Anyone on your network can then use them.** The Mac has to be awake too.

### Choose a model

The model has to be able to use tools. We tried these in Ollama on one Mac, on 24 December
2026:

| Model | Time for each answer | First answer | Notes |
|---|---|---|---|
| `granite4.1:3b` | 1.1 to 2.2 s | 6.8 s | Used the right tools. We asked it to tell a joke, and it also tried to post it |
| `qwen3.5:9b` | 4.5 to 11.6 s | 21.5 s | It thinks first. It also changed the home town, though nobody asked it to |
| `llama3-chatqa:8b` | | | Can't use tools, so it doesn't work |

On Groq, `openai/gpt-oss-120b` took 0.4 to 2.8 s for each answer. Half took 0.6 s or less. That was 38
answers, on 24 and 25 December 2026. We only asked `openai/gpt-oss-20b` a few questions. It took at most 1.4 s.

**Small models make more mistakes with tools.** They can do things that you didn't ask for.
