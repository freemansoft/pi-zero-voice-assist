# Weather

[Back to the README](../README.md#tools)

The assistant gets the weather from [Open-Meteo](https://open-meteo.com). It needs no key and no
set-up, apart from [telling the assistant where you live](#set-your-home).

**Most weather requests need no AI service.** The Pi asks Open-Meteo itself and words the answer. The
AI service only gets questions about a whole week, or in unfamiliar words.

## What you can ask

| Say | You hear |
|---|---|
| "What's the weather?" | The temperature and sky now. Strong wind too, or a different "feels like" |
| "Will it rain tomorrow?" | The sky, high, low, and chance of rain or snow |
| "What's the forecast for Friday?" | The same for that day, up to a week ahead |
| "What's the weather in Paris?" | The weather now, in another place |
| "Ask the weather for tomorrow" | The same as "What's the weather tomorrow?" |
| "And tomorrow?" | A follow-up, straight after another weather request |
| "What's the nicest day this week?" | The AI service's answer, from the forecast for the week |

The Pi handles all but the last by itself.
[This page has every wording](local-requests.md#weather-and-home).

**"Ask the weather" only knows some wordings.** The AI service gets others, such as "Ask the weather if I need a coat".

## What is sent

- **To Open-Meteo:** the name of a place, then its position on the map.
- **To the AI service:** nothing, if the Pi handles the request. Otherwise, your words and perhaps the
  forecast.

## How it works

```mermaid
sequenceDiagram
    actor You
    participant Tools as tools.py
    participant Weather as weather.py
    participant Meteo as Open-Meteo
    participant Gem as AI service
    alt A simple request
        You->>Tools: "Will it rain tomorrow in Paris?"
    else Any other
        You->>Gem: "What's the nicest day this week in Paris?"
        Gem->>Tools: get_weather, with a place and when
    end
    Tools->>Weather: report("paris", "tomorrow" or "week")
    opt A place that is new since the start
        Weather->>Meteo: the name
        Meteo-->>Weather: its position
    end
    Weather->>Meteo: the position
    Meteo-->>Weather: the weather now, and for 7 days
    Weather-->>Tools: a sentence, or data for a whole week
    alt A sentence
        Tools->>You: The Pi speaks it
    else Data for a week
        Tools->>Gem: the data
        Gem->>You: an answer in words
    end
```

Only the AI service asks for a whole week. It gets the data and words the answer. The diagram leaves out
`local.py`, which spots the simple requests.

## Where the code is

| File | Does |
|---|---|
| `voice/weather.py` | Looks up places, gets the forecast and words it |
| `voice/commands.py` | Has the wordings |
| `~/.config/voice/home` on the Pi | Holds your home |

**For Celsius** and kilometers an hour, set `FAHRENHEIT` to `False` in `voice/weather.py`.

## If something goes wrong

| Problem | Do this |
|---|---|
| "I don't know where you live yet" | [Set your home](#set-your-home) |
| "I can't reach the weather service right now" | Check the Pi's network. The [log](../README.md#now-that-it-is-a-service) has the reason |
| It uses the wrong town | Add the state or country |

## Terms

Open-Meteo is free for non-commercial use. Its data has a CC BY 4.0 license.

## Set your home

Say "Hey Jarvis", then "Set my home to Portland, Maine". The state or country helps to find
the right place. The assistant keeps it in `~/.config/voice/home` on the Pi.
