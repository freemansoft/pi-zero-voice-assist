# How requests are answered

[Back to the README](../README.md)

These five requests show what costs time. We measured each time once, so expect small differences from
[the README's timings](../README.md#how-long-answers-take). We timed Tokyo and France with Whisper `tiny`.
`base` takes about 1 second longer, and is normal now on a Pi with less than 2 GB. On a bigger one,
[Parakeet](speech-to-text.md#parakeet) takes Whisper's place. We used Gemini. An [OpenAI-style service](openai.md),
such as Groq, takes the same steps in its own format. In the diagrams, "Agent API" is that service.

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
    Note over Voice: 0.4 or 0.7 s of quiet: you may have finished
    Voice->>Whisper: WAV
    Note over Voice: 2 s of quiet: you have finished
    Whisper-->>Voice: text (about 3.7 s after the WAV)
    Voice->>Local: text
    Note over Local: Matches a phrase in commands.py:<br/>no need to ask an AI service
    Local->>Tools: call("get_date_time", {"wanted": "date"})
    Tools-->>Local: "Today is Wednesday, December 23."
    Local-->>Voice: the sentence
    Voice->>Speech: speak()
    Speech->>You: "Today is Wednesday," (after 1.0 s)
    Speech->>You: "December 23."
```

## When an AI service is needed: "Give me three flashes"

This takes one round trip. The Pi knows "Flash the light three times", but not this wording.

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Whisper as whisper-server
    participant Gem as assistant.py, with<br/>gemini.py or openai_style.py
    participant API as Gemini API /<br/>Agent API
    participant Tools as tools.py
    participant LED as LED (GPIO 25)
    You->>Voice: "Hey Jarvis", or press the button
    Voice->>LED: on (listening)
    You->>Voice: Speak, then stop
    Note over Voice: 0.4 or 0.7 s of quiet: you may have finished
    Voice->>Voice: boost() the quiet recording
    Voice->>Whisper: POST /inference (WAV)
    Note over Voice: 2 s of quiet: you have finished
    Voice->>LED: slow blinks (working)
    Whisper-->>Voice: "Give me three flashes."
    Note over Voice: local.py: not a simple request
    Voice->>Gem: destination(text)
    Gem->>LED: quick blinks (waiting)
    Gem->>API: POST: text, history,<br/>instructions, tool descriptions
    API-->>Gem: use the tool flash_led, times = 3
    Gem->>LED: slow blinks (working)
    Gem->>Tools: call("flash_led", {"times": 3})
    Tools->>Tools: whole_number(3, 1 to 10)
    Tools->>LED: Light.flash(3): off, then blink 3 times
    Tools-->>Gem: "I flashed the light 3 times."
    Note over Gem,API: The Pi can speak this as it is,<br/>so it needs no second request
    Gem-->>Voice: "I flashed the light 3 times."
    Voice->>LED: on (speaking)
    Voice->>You: speech.py speaks the reply
    Voice->>LED: back to how you left it
```

If you hold the button instead, Whisper starts when you let go.

### What the Pi sends, and what comes back

This is the format for Gemini. The Pi sends this, shortened here. The key travels in the `x-goog-api-key` header:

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
  "finishReason": "STOP"}]}
```

The AI service only asks. `tools.py` checks the name and arguments, then does the work. The result
stays in the history, so that "do it again" works.

A second request follows straight away in three cases:

- The tool returned data for the AI service to put into words.
- The tool failed.
- You asked for more than one thing.

Reading your Discord posts never causes a second request. The Pi speaks them, and
[doesn't tell the AI service what they say](setup-discord.md#reading).

### How the AI service chooses a tool and its values

Every request carries the `DECLARATIONS` list from `voice/tools.py`. It leaves out the ears if they can't
move. Each tool has a name, a description, and the values it takes. The service matches your words to
the descriptions.

It gets the values from your words too. These are real examples, from Gemini:

| You say | Gemini asks for | How it got the values |
|---|---|---|
| "Give me three flashes" | `flash_led`, `times: 3` | Turned a word into a number |
| "Is it warm enough for shorts in Paris tomorrow?" | `get_weather`, `place: "Paris"`, `when: "tomorrow"` | Took the place from your words, and the day from a fixed list |
| "Wake me in an hour and a quarter" | `set_reminder`, `text: "Wake up"`, `seconds: 4500` | Worked it out, because the tool wants seconds |
| "Give me fifty flashes" | `flash_led`, `times: 10` | Kept to the limit in the description |

- **It can choose badly.** "How is your processor holding up?" got the free memory. A clearer
  description helps.
- **The Pi checks every value.** If one is wrong, the error goes back to the service. It can then
  correct the value, or explain the problem to you.

## A question that needs working out: "What time is it in Tokyo?"

This takes two round trips. The AI service gives the time zone, and the Pi works out the time there. The Pi
only speaks the time by itself for [simple requests](local-requests.md).

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Gem as assistant.py, with<br/>gemini.py or openai_style.py
    participant API as Gemini API /<br/>Agent API
    participant Tools as tools.py
    You->>Voice: "What time is it in Tokyo?"
    Note over Voice: 2 s of quiet. Whisper starts during it (2.6 s)
    Voice->>Gem: text
    Gem->>API: 1st trip: text, history, tool descriptions
    API-->>Gem: use the tool get_date_time, zone = Asia/Tokyo
    Gem->>Tools: call("get_date_time", {"zone": "Asia/Tokyo"})
    Tools-->>Gem: {"now": "Wednesday 23 December 2026, 23:32 JST (UTC+0900)"}
    Note over Gem: Data, not a sentence: ask again
    Gem->>API: 2nd trip: the same, plus the call and its result
    API-->>Gem: "It's 11:32 PM in Tokyo." (2.0 s for both trips)
    Gem-->>Voice: the sentence
    Voice->>You: Speaks the reply (after 1.3 s)
```

## Two requests in one: "Turn the light off, and tell me the capital of France"

This takes two round trips. The "and" shows that you wanted more.

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Gem as assistant.py, with<br/>gemini.py or openai_style.py
    participant API as Gemini API /<br/>Agent API
    participant Tools as tools.py
    participant LED as LED (GPIO 25)
    You->>Voice: "Turn the light off, and tell me..."
    Voice->>Gem: the text, from Whisper (3.0 s)
    Gem->>API: 1st trip: text, history, tool descriptions
    API-->>Gem: use the tool set_led, on = false
    Gem->>Tools: call("set_led", {"on": false})
    Note over Tools: Only remembers "off" for now
    Tools-->>Gem: "The light is off."
    Note over Gem: needs_more() finds "and" and "tell": ask again
    Gem->>API: 2nd trip: the same, plus the call and its result
    API-->>Gem: "The capital of France is Paris." (2.7 s for both trips)
    Gem-->>Voice: the sentence
    Voice->>LED: off, as the reply starts
    Voice->>You: Speaks the reply (after 1.2 s)
```

[Gemini](gemini.md#model-failure-and-fallback) shows what happens when Google is slow.

## When the assistant asks a question: "Set a timer"

If a reply ends with a question mark, the program listens again. You don't need the wake phrase.

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Whisper as whisper-server
    participant Gem as assistant.py, with<br/>gemini.py or openai_style.py
    participant LED as LED (GPIO 25)
    You->>Voice: "Hey Jarvis", then "Set a timer"
    Voice->>Gem: the text, from Whisper
    Gem-->>Voice: "How long should the timer be?"
    Voice->>You: speaks the question
    loop While the reply is a question, up to 2 times
        Note over Voice: is_question(): it ends with "?"
        Voice->>LED: on (listening)
        alt You answer
            You->>Voice: "Ten minutes"
            Voice->>Whisper: the recording, after 0.4 or 0.7 s of quiet
            Voice->>LED: slow blinks (working), after 2 s
            Whisper-->>Voice: "Ten minutes."
            Voice->>Gem: the text. The history has the question
            Gem-->>Voice: "Timer set for 10 minutes."
            Voice->>You: speaks the reply
        else You say nothing for 4 s, or tap the button
            Note over Voice: Stop, and say nothing
        end
    end
    Voice->>LED: back to how you left it
    Note over Voice: Wait for the wake phrase or a tap
```

- **The Pi tries first,** as with any request. So "Never mind" also ends it, and the Pi sends nothing.
- **[Alexa](alexa.md) differs.** Amazon says if it wants an answer, whatever the words are. Your answer
  goes to Alexa, not to the Pi or the AI service. "Never mind" still ends it.
- **After two answers in a row,** it can still ask something. But it waits for the wake phrase or a tap.
  `MAX_ANSWERS` in `voice/voice_loop.py` sets this.
- **Timers and reminders wait** until this is over, then speak.
- **[Speech to text](speech-to-text.md#from-recording-to-window)** shows when each recording starts and ends.
