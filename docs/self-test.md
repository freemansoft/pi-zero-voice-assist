# Self-test

[Back to the README](../README.md#tools)

The assistant can check that it reaches each service that you set up. It says which ones it can reach,
and what is wrong with the others.

## What to say

| Say | You hear |
|---|---|
| "Run a self-test" | The services that it can reach, and any problems |
| "Test your connections" | The same |
| "What is your setup?" | What is set up. This doesn't contact anything |

[This page has every wording](local-requests.md#self-test).

A good answer sounds like this: "I can reach everything I'm set up with: Groq, Discord, the weather and Wikipedia."

## What is sent

**Nothing you say goes to any service,** if the Pi understands the request itself. The self-test posts
nothing, and asks no questions. It only checks services that are set up:

| Service | What the Pi does | What that shows |
|---|---|---|
| The AI service | Gets its list of models, with your key | It accepts the key, and lists a model that you use |
| [Alexa](alexa.md) | Logs in and connects | Amazon accepts the login |
| [Discord](setup-discord.md) | Gets the webhook's details | It can find the webhook |
| Discord, with a bot | Gets the channel's details too | The bot can see the channel |
| [Weather](weather.md) | Gets the temperature at a fixed place, not your home | Open-Meteo answers |
| [Wikipedia](wikipedia.md) | Gets some facts about the site | Wikipedia answers |

**It can't tell everything:**

- An AI model can be on the list, but be busy or over its limit.
- Some services list their models without checking the key, or have no list.
- The bot may see the channel, but lack permission to read its history.
- The self-test only checks the AI service in use, not another that you set up earlier.

To ask a model a real question, use [`--check`](openai.md#if-something-goes-wrong).

## How it works

```mermaid
sequenceDiagram
    actor You
    participant Tools as tools.py
    participant Test as self_test.py
    participant Services as Each service
    You->>Tools: "Run a self-test"
    Tools->>Test: run()
    par All at the same time
        Test->>Services: log in, or get something small
        Services-->>Test: an answer, or an error
    end
    Test-->>Tools: a sentence about each problem
    Tools->>You: The Pi speaks it
```

It waits up to 12 seconds. After that, it says which services didn't answer in time.

## Where the code is

| File | Does |
|---|---|
| `voice/self_test.py` | Runs the checks and words the answer |
| `voice/openai_style.py`, `voice/gemini.py` | Have `check()`, for the AI service |
| `voice/alexa.py`, `voice/discord_reader.py`, `voice/weather.py`, `voice/wikipedia.py` | Have `reach()`, for the others |

For a new service, write a function that raises an error if it can't be used. Then add it to `checks()`.

## If something goes wrong

| Problem | Do this |
|---|---|
| "I can't reach any of my services" | Check the Pi's network |
| "I can't reach" one of them | Try again later. The [log](../README.md#now-that-it-is-a-service) has the reason |
| It "didn't accept my key" | Set up the [AI service](openai.md#set-it-up) again |
| It "doesn't list the models that I use" | Choose [another model](openai.md#set-it-up) |
| "Discord can't find that webhook or channel" | Set up [Discord](setup-discord.md) again |
| It leaves out a service | That one isn't set up on this Pi |
