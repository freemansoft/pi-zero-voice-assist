# How requests are answered

[Back to the README](../README.md)

These four requests show what costs time. Each was timed once, so expect small differences from
[the README's timings](../README.md#how-long-answers-take). The examples use Gemini. An [OpenAI-style service](openai.md) takes
the same steps, in its own format.

## A simple request: "What day is today?"

There are no round trips to an AI service. The Pi recognizes it and words the answer.

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Whisper as whisper-server
    participant Local as local.py
    participant Tools as tools.py
    participant Speech as speech.py
    You->>Voice: "What day is today?"
    Note over Voice: 0.7 s of quiet: you may have finished
    Voice->>Whisper: WAV
    Note over Voice: 2 s of quiet: you have finished
    Whisper-->>Voice: text (about 3.7 s after the WAV)
    Voice->>Local: text
    Note over Local: Matches a phrase in commands.py:<br/>Gemini is not asked
    Local->>Tools: call("get_date_time", {"wanted": "date"})
    Tools-->>Local: "Today is Wednesday, December 23."
    Local-->>Voice: the sentence
    Voice->>Speech: speak()
    Speech->>You: "Today is Wednesday," (after 1.0 s)
    Speech->>You: "December 23."
```

## When Gemini is needed: "Give me three flashes"

This takes one round trip. The Pi knows "Flash the light three times", but not this wording.

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Whisper as whisper-server
    participant Gem as assistant.py, gemini.py
    participant API as Gemini API
    participant Tools as tools.py
    participant LED as LED (GPIO 25)
    You->>Voice: "Hey Jarvis", or press the button
    Voice->>LED: on (listening)
    You->>Voice: Speak, then stop or release
    Voice->>LED: slow blinks (working)
    Voice->>Voice: boost() the quiet recording
    Voice->>Whisper: POST /inference (WAV)
    Whisper-->>Voice: "Give me three flashes."
    Note over Voice: local.py: not a simple request
    Voice->>Gem: destination(text)
    Gem->>LED: quick blinks (waiting)
    Gem->>API: POST generateContent: text, history,<br/>instructions, tool descriptions
    API-->>Gem: functionCall flash_led, times = 3
    Gem->>LED: slow blinks (working)
    Gem->>Tools: call("flash_led", {"times": 3})
    Tools->>Tools: whole_number(3, 1 to 10)
    Tools->>LED: Light.flash(3): off, then blink 3 times
    Tools-->>Gem: "I flashed the light 3 times."
    Note over Gem,API: This sentence can be spoken as it is,<br/>so no second request is needed
    Gem-->>Voice: "I flashed the light 3 times."
    Voice->>LED: on (speaking)
    Voice->>You: speech.py speaks the reply
    Voice->>LED: back to how you left it
```

This is sent to Gemini, shortened. The key travels in the `x-goog-api-key` header:

```json
{"systemInstruction": {"parts": [{"text": "You are Sparky, a voice assistant..."}]},
 "contents": [{"role": "user", "parts": [{"text": "Give me three flashes."}]}],
 "tools": [{"functionDeclarations": [
   {"name": "flash_led", "description": "Flash the light on this device a number of times.",
    "parameters": {"type": "object", "required": ["times"],
                   "properties": {"times": {"type": "integer", "description": "1 to 10"}}}}]}],
 "generationConfig": {"maxOutputTokens": 1024}}
```

Gemini returns this, shortened:

```json
{"candidates": [{"content": {"role": "model", "parts": [{
    "functionCall": {"name": "flash_led", "args": {"times": 3}, "id": "call_1675..."},
    "thoughtSignature": "..."}]},
  "finishReason": "STOP"}],
 "usageMetadata": {"promptTokenCount": 438, "candidatesTokenCount": 15}}
```

Gemini only asks. `tools.py` checks the name and arguments, then does the work. The result
stays in the history, so that "do it again" works.

A second request follows straight away in three cases:

- The tool returned data for Gemini to put into words.
- The tool failed.
- You asked for more than one thing.

Reading your Discord posts never causes a second request. The Pi speaks them, and
[Gemini is not told what they say](setup-discord.md#reading).

### How Gemini chooses a tool and its values

Every request carries the whole `DECLARATIONS` list from `voice/tools.py`. Each tool has a
name, a description, and the values it takes. Gemini matches your words to the descriptions.

It gets the values from your words too. These are real examples:

| You say | Gemini asks for | How it got the values |
|---|---|---|
| "Give me three flashes" | `flash_led`, `times: 3` | Turned a word into a number |
| "Is it warm enough for shorts in Paris tomorrow?" | `get_weather`, `place: "Paris"`, `when: "tomorrow"` | Took the place from your words, and the day from a fixed list |
| "Wake me in an hour and a quarter" | `set_reminder`, `text: "Wake up"`, `seconds: 4500` | Worked it out, because the tool wants seconds |
| "Give me fifty flashes" | `flash_led`, `times: 10` | Kept to the limit in the description |

- **It can choose badly.** "How is your processor holding up?" got the free memory. A clearer
  description helps.
- **The Pi checks every value.** If one is wrong, the error goes back to Gemini. It can then
  correct the value, or explain the problem to you.

## A question that needs working out: "What time is it in Tokyo?"

This takes two round trips. Gemini gives the time zone, and the Pi works out the time there. The Pi
only speaks the time by itself for [simple requests](local-requests.md).

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Gem as assistant.py, gemini.py
    participant API as Gemini API
    participant Tools as tools.py
    You->>Voice: "What time is it in Tokyo?"
    Note over Voice: 2 s of quiet. Whisper starts during it (2.6 s)
    Voice->>Gem: text
    Gem->>API: 1st trip: text, history, tool descriptions
    API-->>Gem: functionCall get_date_time, zone = Asia/Tokyo
    Gem->>Tools: call("get_date_time", {"zone": "Asia/Tokyo"})
    Tools-->>Gem: {"now": "Wednesday 23 December 2026, 23:32 JST (UTC+0900)"}
    Note over Gem: Data, not a sentence: ask again
    Gem->>API: 2nd trip: the same, plus the call and its result
    API-->>Gem: "It's 11:32 PM in Tokyo." (2.0 s for both trips)
    Gem-->>Voice: the sentence
    Voice->>You: The reply is spoken (after 1.3 s)
```

## Two requests in one: "Turn the light off, and tell me the capital of France"

This takes two round trips. The "and" shows that you wanted more.

```mermaid
sequenceDiagram
    actor You
    participant Gem as assistant.py, gemini.py
    participant API as Gemini API
    participant Tools as tools.py
    participant LED as LED (GPIO 25)
    You->>Gem: the text, by way of Whisper (3.0 s)
    Gem->>API: 1st trip: text, history, tool descriptions
    API-->>Gem: functionCall set_led, on = false
    Gem->>Tools: call("set_led", {"on": false})
    Note over Tools: Only remembers "off" for now
    Tools-->>Gem: "The light is off."
    Note over Gem: needs_more() finds "and" and "tell": ask again
    Gem->>API: 2nd trip: the same, plus the call and its result
    API-->>Gem: "The capital of France is Paris." (2.7 s for both trips)
    Gem->>You: The reply is spoken (after 1.2 s)
    Gem->>LED: off, as the reply starts
```

[Gemini](gemini.md#model-failure-and-fallback) shows what happens when Google is slow.

## When it asks a question: "Set a timer"

The program listens again if a reply ends with a question mark. `MAX_ANSWERS` in `voice/voice_loop.py`
limits how many times in a row.

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Gem as assistant.py, gemini.py
    You->>Voice: "Hey Jarvis", then "Set a timer"
    Voice->>Gem: destination(text)
    Gem-->>Voice: "How long should the timer be?"
    Voice->>You: speaks the question
    Note over Voice: Ends with "?":<br/>the light is on, listening again
    You->>Voice: "Ten minutes"
    Voice->>Gem: destination(text), which has the question in its history
    Gem-->>Voice: "Timer set for 10 minutes."
    Voice->>You: speaks the reply
```
