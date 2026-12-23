# pi-zero-voice-assist

Voice assistant for a Raspberry Pi Zero 2 W with a Google AIY Voice HAT v1.

Say **"Hey Jarvis"** (or [another phrase](#wake-phrase)) or **tap the button**, wait for the light, and ask. It notices when
you stop. Or **hold the button** for as long as you speak, which suits a noisy room; a
press of less than a second counts as a tap. The Pi transcribes your speech with
Whisper, answers [simple requests](#what-stays-on-the-pi) itself, sends the text of
anything else to Google's Gemini, and speaks the reply. Both can use the
[tools](#tools) in `voice/tools.py`: the button LED, volume, timers, weather, device
status and the clock.

The light shows what it is doing:

| Light | Means |
|---|---|
| On | Listening to your request |
| Breathing | Working, on the Pi |
| Quick double blinks | **Waiting for Google**, so the text of your request has been sent |
| On, off or slowly pulsing | Idle, as you last asked |

## Tools

What it can do on the Pi. You don't need exact words: if the Pi doesn't recognize a
request itself, Gemini picks the tool from what you ask, and can use several at once.

| Tool | Does | Arguments | Say, for example |
|---|---|---|---|
| `set_led` | Turns the light on or off, and leaves it that way | `on`: true or false | "Turn the light on" |
| `flash_led` | Flashes the light sharply | `times`: 1 to 10 | "Flash the light three times" |
| `pulse_led` | Fades the light up and down | `times`: 1 to 5, or none to keep going until you turn the light on or off | "Pulse the light" |
| `set_volume` | Changes how loud it speaks, and remembers it | `percent`: 10 to 100 (40 is normal), or `change`: up or down, by 15 | "Turn the volume up" |
| `get_volume` | Says how loud it is set to speak | None | "What's the volume?" |
| `set_timer` | Starts a timer, announced aloud when it ends | `seconds`: 1 to 86400 (a day); `label`: optional name | "Set a pasta timer for ten minutes" |
| `cancel_timers` | Cancels every running timer | None | "Cancel my timers" |
| `list_timers` | Says which timers are running and the time left | None | "How long is left on the timer?" |
| `get_device_status` | Gets the processor temperature, free memory, free storage and uptime | `about`: temperature, memory, storage, uptime or all | "How hot are you?" |
| `get_setup` | Says which Whisper model, window sizes, voice, Gemini models and wake phrase it uses, or how long your last request took | `about`: speech_to_text, voice, ai_model, wake_phrase, timing or all | "What voice are you using?" |
| `get_weather` | Gets the weather now, or the forecast up to a week ahead | `when`: now, today, tomorrow, a weekday or week; `place`: a town, or none for your home | "Will it rain tomorrow?", "What's the weather in Paris?" |
| `set_home` | Remembers where you live, for the weather | `place`: a town, with its state or country | "Set my home to Portland, Maine" |
| `get_date_time` | Gets the local date, time and weekday | `wanted`: time, date, both, or other to work something out | "What time is it?", "What time is it in Tokyo?" |

Up to 10 timers can run at once. They are lost if the program restarts.

**Weather** comes from [Open-Meteo](https://open-meteo.com) (CC BY 4.0), which is free
for non-commercial use and needs no key or account. The Pi sends it the place, but not
what you said. Your home is kept in `~/.config/voice/home` on the Pi. Temperatures are
in Fahrenheit; set `FAHRENHEIT` to `False` in `voice/weather.py` for Celsius.

## What stays on the Pi

Simple requests are handled on the Pi, so your words are not sent to Google. They are
also quicker, and work when Google is busy. To hear a summary, ask "What commands stay
private?"

| Request | For example | What is sent |
|---|---|---|
| Light | "Turn the light on", "Flash the light twice" | Nothing |
| Volume | "Louder", "Set the volume to 50" | Nothing |
| Timers | "Set a pasta timer for ten minutes", "How much time is left?" | Nothing |
| Time and date | "What time is it?", "What day is today?" | Nothing |
| Device status | "How hot are you?", "What is your status?" | Nothing |
| Its own setup | "What Whisper model are you using?", "How long did that take?" | Nothing |
| Weather and home | "Will it rain tomorrow?", "Set my home to Portland, Maine" | The place, to Open-Meteo |
| **Anything else** | "What time is it in Tokyo?", "Why is the sky blue?" | **The text, to Google** |

- **Two at once** work if both are simple: "Turn the light on and set the volume to 50".
- **Follow-ups** such as "And tomorrow?" after the weather, or "Do it again", work too.
- **Gemini doesn't know about them.** If you ask it about something the Pi handled, it
  has not heard of it.
- **If the Pi fails at one**, such as a place it can't find, it asks Gemini after all.
- **The light** blinks twice, quickly and repeatedly, whenever Google is being asked.
- **Your voice** is never sent, only text.

### Ask about its setup

| Ask | It says |
|---|---|
| "How are you set up?" | A summary, and what else you can ask |
| "What Whisper model are you using?" or "How big is your window?" | The speech to text model, its size, the [window](#from-recording-to-window) for each length of recording, and the longest request |
| "What voice are you using?" | The speaking program and voice |
| "What Gemini model are you using?" | The models it asks, in order |
| "What is your wake word?" | The phrase to say |
| "How long did that take?" | For the request before: its length and window, and the time to transcribe it, find the answer and start speaking |

The answers come from the running program, so they follow the options you chose.

### Add a way of asking

The wording is in `voice/commands.py`, with as many ways as you like for each request:

```python
("set_led", {"on": True}, [
    "(turn|switch|put) {light} on",
    "(turn|switch|put) on {light}",
    "{light} on",
]),
```

1. Find the request, and add a line in lower case, such as `"light it up",`. The top of
   the file explains the brackets.
2. Add an example to `LOCAL` in `tests/test_local.py`, and run
   `python3 -m unittest discover tests`.
3. Run `scripts/deploy.sh` and restart the service.

To send everything to Gemini instead, use `--destination gemini-only`.

## How it fits together

### Answering a request

Everything is on the Pi except the shaded box. The Mac is not needed.

```mermaid
flowchart TB
    you(["You: button and microphones"])
    ears["Listen<br/>listening.py, wake.py"]
    whisper["Speech to text<br/>whisper-server"]
    local{"Simple request?<br/>local.py, commands.py"}
    gem["Ask Google<br/>gemini.py"]
    api["Gemini API"]
    tools["Do it<br/>tools.py, weather.py"]
    speech["Text to speech<br/>speech.py"]
    out(["Speaker"])

    you -->|"a press or the wake phrase, then your voice"| ears
    ears -->|"recording"| whisper
    whisper -->|"text"| local
    local -->|"no: text"| gem
    gem -->|"text, never audio"| api
    api -->|"answer or tool to use"| gem
    local -->|"yes: tool to use"| tools
    gem -->|"tool to use"| tools
    gem -->|"answer"| speech
    tools -->|"result in words"| speech
    speech -->|"sparky's voice"| out

    classDef cloud fill:#fde7c8,stroke:#b86e00,color:#000
    class api cloud
```

Left out to keep it readable:

- **`voice_loop.py`** runs all of these steps except Whisper, which is a separate program.
  `systemd` starts it at boot.
- **The light** is on while listening, breathes while working, and double-blinks while
  Google is asked. Tools can change it too.
- **Some results go back to Gemini** to be put into words, such as the time in Tokyo.
- **The weather tool** sends the place to Open-Meteo, and gets the forecast back.

### Building and deploying

The Mac is only needed to edit, build and deploy. The [set-up steps](#set-up) run these
scripts.

```mermaid
flowchart TB
    subgraph web["Downloads"]
        github["GitHub<br/>whisper.cpp source"]
        files["PyPI and Hugging Face<br/>Python packages, Whisper models,<br/>Piper voice"]
    end

    subgraph mac["Mac"]
        repo["This repository"]
        subgraph colima["Colima: arm64 Linux VM with Docker"]
            container["debian:trixie container<br/>git, cmake, g++"]
        end
        build["build/pi<br/>whisper-server, whisper-cli,<br/>whisper-bench"]
        deploy["scripts/deploy.sh"]
        packages["scripts/install-packages.sh"]
    end

    subgraph pi["sparky: Raspberry Pi Zero 2 W"]
        folder["~/voice<br/>programs, binaries, models<br/>and Python environment"]
        systemd["systemd<br/>voice.service"]
        running["voice_loop.py"]
    end

    repo -->|"scripts/build-whisper.sh:<br/>build steps and patch"| container
    github -->|"source code"| container
    container -->|"programs for the Pi"| build
    build -->|"binaries"| deploy
    repo -->|"voice/*.py and scripts"| deploy
    deploy -->|"rsync over SSH, after each change"| folder
    files -->|"downloads"| packages
    packages -->|"rsync over SSH, once"| folder
    folder -->|"code to run"| systemd
    systemd -->|"starts at boot, and after a crash"| running
```

### When Gemini is needed: "Give me three flashes"

The Pi would handle "Flash the light three times" itself, but doesn't know this wording.

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Whisper as whisper-server
    participant Gem as gemini.py
    participant API as Gemini API
    participant Tools as tools.py
    participant LED as LED (GPIO 25)

    You->>Voice: "Hey Jarvis", or press the button
    Voice->>LED: on (listening)
    You->>Voice: Speak, then stop or release
    Voice->>LED: quick breathing (working)
    Voice->>Voice: boost() the quiet recording
    Voice->>Whisper: POST /inference (WAV)
    Whisper-->>Voice: "Give me three flashes."
    Note over Voice: local.py: not a simple request
    Voice->>Gem: destination(text)
    Gem->>API: POST generateContent: text, history,<br/>instructions, 13 tool descriptions
    API-->>Gem: functionCall flash_led, times = 3
    Gem->>Tools: call("flash_led", {"times": 3})
    Tools->>Tools: whole_number(3, 1 to 10)
    Tools->>LED: Light.flash(3): off, then blink 3 times
    Tools-->>Gem: "I flashed the light 3 times."
    Note over Gem,API: This sentence can be spoken as it is,<br/>so no second request is needed
    Gem-->>Voice: "I flashed the light 3 times."
    Voice->>LED: back to how you left it
    Voice->>You: RHVoice and aplay speak the reply
```

Sent to Gemini, shortened. The key travels in the `x-goog-api-key` header:

```json
{
  "systemInstruction": {"parts": [{"text": "You are Sparky, a voice assistant..."}]},
  "contents": [{"role": "user", "parts": [{"text": "Give me three flashes."}]}],
  "tools": [{"functionDeclarations": [
    {"name": "flash_led",
     "description": "Flash the light on this device a number of times.",
     "parameters": {"type": "object", "required": ["times"],
                    "properties": {"times": {"type": "integer", "description": "1 to 10"}}}}
  ]}],
  "generationConfig": {"maxOutputTokens": 1024}
}
```

Returned by Gemini, shortened:

```json
{
  "candidates": [{
    "content": {"role": "model", "parts": [{
      "functionCall": {"name": "flash_led", "args": {"times": 3}, "id": "call_1675..."},
      "thoughtSignature": "..."
    }]},
    "finishReason": "STOP"
  }],
  "usageMetadata": {"promptTokenCount": 438, "candidatesTokenCount": 15}
}
```

Gemini only asks. `tools.py` checks the name and arguments, then does the work.

The result is kept in the history as a `functionResponse`, so that "do it again"
works. A second request is made straight away when the tool returned data for
Gemini to work with ("What time is it in Tokyo?"), when a tool failed, or when you
asked for more than one thing ("Turn the light on, and what is the capital of
France?").

## How long answers take

Measured on the Pi on 23 December 2026, from the end of the recording to the first
sound of the reply. Noticing that you have stopped talking adds about 1 second.

**Whisper now uses a bigger model,** which adds about 1 second to the Whisper column for
most requests; see [Speech to text](#speech-to-text). These times are from before that,
with Gemini answering everything. The light, time, date, volume, storage and
status questions are now [handled on the Pi](#what-stays-on-the-pi), which saves the time
in the Gemini column.

The voice columns are the time until speech starts. RHVoice is the voice in use.

| Question | Whisper | Gemini | RHVoice | Total | Piper instead | Total with Piper | Round trips to Gemini | Tool calls | Backups |
|---|---|---|---|---|---|---|---|---|---|
| Turn the light on. | 2.8 s | 0.8 s | 0.9 s | **4.6 s** | 0.9 s | 4.6 s | 1 | `set_led` | 0 |
| What time is it? | 2.6 s | 0.9 s | 1.1 s | **4.5 s** | 1.3 s | 4.7 s | 1 | `get_date_time` | 0 |
| What day is today? | 4.0 s | 1.0 s | 1.1 s | **6.1 s** | 0.9 s | 5.9 s | 1 | `get_date_time` | 0 |
| How many states are there in the US? | 2.8 s | 1.9 s | 1.3 s | **5.9 s** | 1.5 s | 6.1 s | 1 | None | 1 |
| What is the volume? | 2.6 s | 2.2 s | 1.1 s | **6.0 s** | 1.3 s | 6.2 s | 1 | `get_volume` | 2 |
| What time is it in Tokyo? | 2.6 s | 2.0 s | 1.3 s | **5.9 s** | 2.0 s | 6.6 s | 2 | `get_date_time` | 1 |
| How much disk space is on this device? | 2.8 s | 1.8 s | 1.3 s | **5.8 s** | 2.3 s | 6.8 s | 1 | `get_device_status` | 1 |
| Turn the light off, and tell me the capital of France. | 3.0 s | 2.7 s | 1.2 s | **6.9 s** | 1.3 s | 7.0 s | 2 | `set_led` | 2 |
| What is the status of this device? | 2.8 s | 1.9 s | 1.5 s | **6.3 s** | 3.6 s | 8.4 s | 1 | `get_device_status` | 1 |

Each question was timed once, with `gemini-3.5-flash-lite`, a computer voice and Piper replying, so expect a
second or two either way. RHVoice was timed later on the same kind of replies, straight
after running Whisper, and its totals are worked out from that.
Backups are not extra round trips; see [below](#when-google-is-slow-or-busy).

What keeps it down:

- **No round trip for simple requests.**
- **One round trip otherwise, where possible.** `tools.py` words the time, date, device status,
  volume and timers itself. These took two trips before.
- **Asking another model** when Google is slow or busy.
- **Speaking early.** The first sentence is split at a comma if it is long. Piper, if
  used, is warmed up while waiting for Gemini, because Whisper pushes it out of memory.

### A simple request: "What day is today?"

No round trips. The Pi recognizes it and words the answer.

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Whisper as whisper-server
    participant Local as local.py
    participant Tools as tools.py
    participant Speech as speech.py

    You->>Voice: "What day is today?"
    Note over Voice: 1 s of quiet: you have finished
    Voice->>Whisper: WAV
    Whisper-->>Voice: text (about 3.7 s)
    Voice->>Local: text
    Note over Local: Matches a phrase in commands.py:<br/>Gemini is not asked
    Local->>Tools: call("get_date_time", {"wanted": "date"})
    Tools-->>Local: "Today is Wednesday, December 23."
    Local-->>Voice: the sentence
    Voice->>Speech: speak()
    Speech->>You: "Today is Wednesday," (after 1.0 s)
    Speech->>You: "December 23."
```

### A question that needs working out: "What time is it in Tokyo?"

Two round trips. The tool gives the Pi's own time as data, and Gemini converts it.

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Gem as gemini.py
    participant API as Gemini API
    participant Tools as tools.py

    You->>Voice: "What time is it in Tokyo?"
    Note over Voice: 1 s of quiet, then Whisper (2.6 s)
    Voice->>Gem: text
    Gem->>API: 1st trip: text, history, tool descriptions
    API-->>Gem: functionCall get_date_time, wanted = other
    Gem->>Tools: call("get_date_time", {"wanted": "other"})
    Tools-->>Gem: {"now": "Wednesday 23 December 2026, 09:32 EST (UTC-0500)"}
    Note over Gem: Data, not a sentence: ask again
    Gem->>API: 2nd trip: the same, plus the call and its result
    API-->>Gem: "It's 11:32 PM in Tokyo." (2.0 s for both trips)
    Gem-->>Voice: the sentence
    Voice->>You: The reply is spoken (after 1.3 s)
```

### Two requests in one: "Turn the light off, and tell me the capital of France"

Two round trips. The tool did its part, but the "and" shows that you wanted more.

```mermaid
sequenceDiagram
    actor You
    participant Gem as gemini.py
    participant API as Gemini API
    participant Tools as tools.py
    participant LED as LED (GPIO 25)

    You->>Gem: the text, by way of Whisper (3.0 s)
    Gem->>API: 1st trip: text, history, tool descriptions
    API-->>Gem: functionCall set_led, on = false
    Gem->>Tools: call("set_led", {"on": false})
    Tools->>LED: off, once the reply is ready
    Tools-->>Gem: "The light is off."
    Note over Gem: needs_more() finds "and" and "tell": ask again
    Gem->>API: 2nd trip: the same, plus the call and its result
    API-->>Gem: "The capital of France is Paris." (2.7 s for both trips)
    Gem->>You: The reply is spoken (after 1.2 s)
```

### When Google is slow or busy

Google took from 0.5 to 6.6 s for similar short questions, at random, and sometimes
refuses because a model is busy or over its free limit. So `voice/gemini.py` has a list
of models, `MODELS`, and asks them in this order:

| | Model | Why |
|---|---|---|
| 1 | `gemini-3-flash-preview` | Better answers, but only 20 requests a day are free |
| 2 | `gemini-3.5-flash-lite` | Quick and dependable. Handles everything once the first is used up |
| 3 | `gemini-3.5-flash-lite` again | A second try is often quicker than waiting |
| 4 | `gemini-helium` | Clever, but often too busy |

It asks the next one when there has been no answer for 1 second, or at once if one is
refused. The first good answer is used, whichever model it comes from.

```mermaid
sequenceDiagram
    participant Gem as gemini.py
    participant A as gemini-3-flash-preview
    participant B as gemini-3.5-flash-lite

    Gem->>A: request
    Note over Gem,B: 1 s, no answer
    Gem->>B: the same request
    B-->>Gem: answer (0.6 s later)
    Note over Gem: Used after 1.6 s in all
    A-->>Gem: answer (after 6 s): ignored
```

- **Tools only run for the answer that is used,** so nothing happens twice.
- **A model over its limit is skipped** until the time Google gives, so it costs nothing.
- **A bad key stops the search,** because no other model would accept it.
- **The cost** is up to four requests per round trip, which count towards the free limits.

To change the order, edit `MODELS`. `NEXT_AFTER_S` is the wait. The log shows which
model answered each time.

## Set up

Start from 64-bit Raspberry Pi OS Lite (trixie). Commands run on the Mac, from
this folder, and assume the Pi is `zap@sparky`.

1. Turn on the HAT, turn off the default audio, and install packages:

   ```bash
   scp scripts/setup-pi.sh zap@sparky: && ssh -t zap@sparky "sudo bash setup-pi.sh && sudo reboot"
   ```

2. Build whisper.cpp for the Pi. This needs a running arm64 Docker engine:

   ```bash
   scripts/build-whisper.sh
   ```

3. Copy the program and binaries to the Pi. Repeat this after each change:

   ```bash
   scripts/deploy.sh
   ```

4. Install the Whisper models, the wake word detector and the Piper voice on the Pi. This
   downloads them to the Mac first, and only needs doing once:

   ```bash
   scripts/install-packages.sh
   ```

5. Create a Gemini key in [AI Studio](https://aistudio.google.com/apikey) and
   save it on the Pi. Leave billing off to stay on the free tier:

   ```bash
   ssh -t zap@sparky 'read -rsp "Gemini key: " k && mkdir -p ~/.config/voice && (umask 077; printf %s "$k" > ~/.config/voice/gemini.key) && echo " saved"'
   ```

On the free tier, Google may use what you say to improve its products, and people
may review it. Audio never leaves the Pi, and nor does the text of
[simple requests](#what-stays-on-the-pi).

## Run

```bash
ssh -t zap@sparky "voice/venv/bin/python voice/voice_loop.py"
```

Add `--wake-phrase NAME` to use another [wake phrase](#wake-phrase), `--no-wake-word` to
listen only when you press the button, or `--piper`, `--rhvoice` or
`--flite` to choose the [voice](#voices).

Requests are limited to 10 seconds. The microphone is on all the time for the wake
phrase, but that audio is only checked in memory on the Pi and is never saved.

## Wake phrase

| Name | Say | Heard, of 56 quiet clips |
|---|---|---|
| `jarvis` (normal) | "Hey Jarvis" | 51 |
| `nabu` | "Okay Nabu" | 54 |
| `mycroft` | "Hey Mycroft" | 56 |
| `alexa` | "Alexa" | 42; Amazon devices nearby will answer too |

The clips are computer voices, made as quiet as the HAT's microphones hear people. Only
"Hey Jarvis" has been tried by a person: 14 of 15 tries, up to across the room.

To change it, set up the service again with the name:

```bash
ssh -t zap@sparky "sudo bash voice/install-service.sh --wake-phrase nabu"
```

Add any other [options](#start-at-boot) you use, because they are not kept. Leave this
one out to go back to "Hey Jarvis". Any other phrase needs a new microWakeWord model,
trained on a computer.

### Tune it

| Problem | Change |
|---|---|
| Wakes up by mistake | Raise `cutoff` in `voice/phrases.py`, for example to 0.8 |
| Doesn't hear you | Lower `cutoff`; test distances with `voice/venv/bin/python voice/wake_trial.py --wake-phrase NAME` (on the Pi, with the service stopped) |
| Cuts you off when you pause | Raise `END_SILENCE` in `voice/listening.py` |

It ignores the wake phrase while it is thinking or speaking.

## Start at boot

Install it as a service, once:

```bash
ssh -t zap@sparky "sudo bash voice/install-service.sh"
```

It says "Ready." when it can listen, and restarts itself after a crash.

To change how the service runs, install it again with the options you want:

| Option | Does |
|---|---|
| None | Chooses the [voice](#voices) by memory, and uses Gemini |
| `--piper`, `--rhvoice` or `--flite` | Uses that voice |
| `--whisper base` or `tiny` | Turns [speech into text](#speech-to-text) accurately (normal), or quickly |
| `--wake-phrase NAME` | Listens for [another phrase](#wake-phrase) |
| `--no-wake-word` | Listens only when you press the button |
| `--destination NAME` | Uses [something other than Gemini](#use-something-other-than-gemini), such as `echo` |

You can combine these. Options from last time are not kept, so
give all the ones you want.

### Now that it is a service

**Don't also start it by hand.** Only one copy can use the microphone and button.
To run the program or one of the checks yourself, stop the service first:

```bash
ssh -t zap@sparky "sudo systemctl stop voice"
```

Start it again afterwards:

```bash
ssh -t zap@sparky "sudo systemctl start voice"
```

**To follow what it hears and says**, run this, and press Ctrl+C to stop watching.
The log stays on the Pi and includes the text of what you ask:

```bash
ssh -t zap@sparky "journalctl -u voice -f"
```

**After each `scripts/deploy.sh`**, restart it to use the new code:

```bash
ssh -t zap@sparky "sudo systemctl restart voice"
```

Other commands, on the Pi:

| Command | Does |
|---|---|
| `systemctl status voice` | Shows whether it is running |
| `sudo systemctl disable --now voice` | Stops it, and no longer starts it at boot |

## Settings

The models are listed [above](#when-google-is-slow-or-busy). Set `GEMINI_MODEL` to use
others, separated by commas. Use
`--destination echo` to run without a network, or
[add your own](#use-something-other-than-gemini).

## Speech to text

Whisper runs on the Pi. Two of its models are installed, and `--whisper NAME` chooses:

| Name | Whisper model | Fully right, near | Fully right, far | Time for 2 to 4 s of speech |
|---|---|---|---|---|
| `base` (normal) | `ggml-base.en-q5_1` | 79% | 70% | 3.7 s |
| `tiny` | `ggml-tiny.en-q5_1` | 62% | 58% | 2.5 s |

This was measured on 23 December 2026 with 25 requests in 8 computer voices, made as quiet
as the HAT's microphones hear people. One wrong word counts as a miss, so many of the
rest are still understood. `base` needs about 40 MB more memory. `tiny` sometimes gets
stuck and repeats itself.

### From recording to window

```mermaid
flowchart TB
    start{"How did you start?"}
    quiet["Record until<br/>1 s of quiet"]
    held["Record until<br/>you let go"]
    none(["Stop: nothing<br/>to transcribe"])
    trim["Trim the quiet,<br/>leaving about 0.3 s"]
    length{"How long is<br/>the recording?"}
    small["6.4 s window"]
    middle["7.7 s window"]
    full["10.2 s window"]
    whisper(["Whisper"])

    start -->|"wake phrase, or a tap under 1 s"| quiet
    start -->|"button held for 1 s or more"| held
    quiet -->|"nobody spoke for 4 s"| none
    quiet -->|"speech"| trim
    trim --> length
    held --> length
    length -->|"up to 4 s"| small
    length -->|"4 to 6 s"| middle
    length -->|"6 to 10 s"| full
    small --> whisper
    middle --> whisper
    full --> whisper
```

**The recording.** `voice/listening.py` decides when it starts and ends:

| You | Starts | Ends |
|---|---|---|
| Say the wake phrase, pause, then ask | About 0.3 s before your request | After 1 s of quiet |
| Say the wake phrase and ask in one breath | With the phrase, which is then removed from the text | After 1 s of quiet |
| Tap the button (under 1 s) | About 0.3 s before you speak, or at the press if you speak straight away | After 1 s of quiet |
| Hold the button (1 s or more) | When you press | About 0.2 s after you let go |
| Say nothing after the phrase or a tap | | After 4 s, and Whisper is not used |

Every recording stops at 10 seconds, even if you are still talking or holding the button.

**The window.** Whisper takes as long over silence as over speech, so the program chooses
how much sound it looks at from the length of the recording. `WINDOWS` in
`voice/voice_loop.py` has the sizes:

| Recording | Window | Time with `base` |
|---|---|---|
| Up to 4 s | 6.4 s | 3.7 to 4.0 s |
| 4 to 6 s | 7.7 s | 4.4 to 4.9 s |
| 6 to 10 s | 10.2 s | 5.9 s |

It needs room to spare. With recordings of 5 to 6 s in the 6.4 s window, 42% of the words
were wrong, against 1% in the next size up. `tiny` always uses the largest, because it
repeats itself more in a smaller one.

A hint, which lists words to expect, made `tiny` worse and `base` only slightly better,
so none is used.

## Voices

RHVoice, Flite and Piper are all installed. Which one speaks depends on the Pi's
memory, unless you [choose one](#change-the-voice):

| Memory | Voice | Why |
|---|---|---|
| 512 MB or less, like the Pi Zero 2 W | RHVoice `slt` | Needs only about 20 MB |
| More than 512 MB | Piper `en_US-lessac-low` | Sounds more natural, but needs about 200 MB |

It speaks one phrase at a time, and falls back to Flite if the voice fails.

These voices were tried on the Pi Zero 2 W, on 23 December 2026. All of them run on
the Pi, without the cloud.

| Voice | Sounds like | File | Peak memory | Load | Short reply | Long reply |
|---|---|---|---|---|---|---|
| Flite `slt` (fallback) | US woman, mechanical | Built in | 15 MB | None | 0.7 to 1.0 s | 0.7 s |
| Flite `eey` | US woman | 12 MB | 34 MB | None | 0.7 to 1.3 s | 1.2 s |
| Flite `ljm` | US woman | 12 MB | 32 MB | None | 0.6 to 1.1 s | 1.1 s |
| Flite `clb` | US woman | 27 MB | 54 MB | None | 2.0 to 2.1 s | 2.6 s |
| Flite `bdl` | US man | 22 MB | 46 MB | None | 0.9 to 1.7 s | 1.3 s |
| Flite `aew` | US man | 27 MB | 54 MB | None | 1.0 to 2.1 s | 1.7 s |
| RHVoice `slt` (in use) | US woman | 8 MB | 20 MB | None | 1.1 to 1.5 s | 1.7 s |
| RHVoice `clb` | US woman | 10 MB | 21 MB | None | 1.2 to 1.3 s | 1.8 s |
| RHVoice `bdl` | US man | 9 MB | 20 MB | None | 1.1 to 1.2 s | 1.7 s |
| RHVoice `alan` | Scottish man | 9 MB | 20 MB | None | 1.1 to 1.2 s | 1.7 s |
| Piper `en_US-lessac-low` (with `--piper`) | US woman | 63 MB | 194 MB | 7.1 s | 0.9 s | 2.8 s |
| Piper `en_US-ryan-low` | US man | 63 MB | 184 MB | 6.8 s | 0.9 s | 2.4 s |
| Piper `en_US-amy-low` | US woman | 63 MB | 202 MB | 12.3 s | 1.3 s | 3.3 s |
| Piper `en_GB-alan-low` | British man | 63 MB | 202 MB | 6.8 s | 1.2 s | 3.3 s |
| Piper `en_US-lessac-medium` | US woman, higher quality | 63 MB | 207 MB | 6.8 s | 1.3 s | 3.4 s |
| Kitten TTS 2 Pico, `eleanor` | Woman | 8 MB | 111 MB | 5.5 s | 2.0 s | 3.8 s |
| Kitten TTS 2 Pico int4, `eleanor` | Woman | 4 MB | 96 MB | 3.7 s | 1.9 s | 3.7 s |
| Kitten TTS 2 Nano, `grace` | Woman | 17 MB | 197 MB | 4.9 s | 5.0 s | 8.6 s |
| Silero | Not tried | 57 MB | | | | |

The reply times are how long the Pi takes to make all the speech, for "Timer set for
ten minutes." and "The processor is at forty five degrees, and I have been running
for two hours." Peak memory is for the voice running alone, on the long reply.

- **Flite** and **RHVoice** start afresh for each reply, so nothing stays in memory
  in between, and the times include loading. RHVoice makes two phrases at once while
  speaking, so that the next is ready in time; that takes about 20 MB each. The first run is the slower one. Flite's
  extra voices are files from <http://www.festvox.org/flite/packed/flite-2.0/voices/>.
  RHVoice is `rhvoice` and `rhvoice-english` in Debian's packages.
- **Kitten** normally needs PyTorch and spaCy to work out pronunciation, which are
  far too big here. These figures use Piper's eSpeak instead, so its pronunciation
  may be worse than it should be.
- **Silero** has no English voice that runs without PyTorch, a 468 MB download.

### Change the voice

For another RHVoice voice, set `RHVOICE_VOICE` in `voice/speech.py` to `clb`, `bdl` or
`alan`, run `scripts/deploy.sh` and restart the service. `RHVOICE_LOUDNESS` evens out
how loud they are.

To choose between Piper, RHVoice and Flite yourself, set up the service again with
`--piper`, `--rhvoice` or `--flite`:

```bash
ssh -t zap@sparky "sudo bash voice/install-service.sh --piper"
```

Leave the option out to go back to choosing by memory. Add any other
[options](#start-at-boot) you use, because they are not kept.

### Fitting Piper into memory

This only matters if Piper is the voice. It was worked out on a Pi Zero 2 W, with 512 MB.

About 195 MB is free before a voice is loaded, and a Piper voice needs nearly all of
it at its peak. `voice/speech.py` does two things about that.

**1. It uses the voice straight from its file.** This is in `load_piper()`, and
changes how the 60 MB of weights (the numbers that make up the model) are held.

- *Before:* Piper's own loader copied the weights into memory. When the Pi ran short,
  Linux had to write that copy out to swap and read it back later.
- *Now:* Linux maps the file into memory. When memory is short, it can drop those
  parts and read them from the card again, with nothing to write out first.

Mapping needs ONNX Runtime's own format, so the first start converts the `.onnx` file
to `.ort`. That takes about 20 seconds, once, and another 60 MB on the card. The
voice is then loaded with these settings:

| Setting | Does |
|---|---|
| `use_memory_mapped_ort_model` | Maps the file instead of reading it all in |
| `use_ort_model_bytes_for_initializers` | Uses the weights where they are, without copying them |
| `disable_prepacking` | Stops ONNX Runtime making a second copy, rearranged for speed |

Measured on the Pi, with Piper alone:

| | Copied | Mapped |
|---|---|---|
| Memory that can only be freed by swapping | 123 MB | 65 MB |
| Memory that can simply be dropped | 34 MB | 95 MB |
| Peak | 197 MB | 199 MB |
| Short reply, long reply | 1.3 s, 3.4 s | 1.4 s, 3.6 s |

So the peak is the same, but about 60 MB of it can be given up at once when Whisper
needs the room.

**2. It makes long sentences in pieces,** split at commas. Speech starts sooner, and
less memory is needed at once.

With both, and everything loaded, free memory went from 99 MB to between 178 and
201 MB. A long reply used to swap 251 MB and start after 8.1 s. A similar one then
swapped 4 MB and started after 2.9 s.

To change the Piper voice, set `VOICE` and `VOICE_URL` in
`scripts/install-packages.sh` and `PIPER_VOICE` in `voice/speech.py`.

## Add a tool

A tool is something Gemini can ask the Pi to do. Each one has two parts, both in
`voice/tools.py`:

- **A description**, in the `DECLARATIONS` list. Gemini reads it to decide when to use
  the tool.
- **A method**, in the `Tools` class. It does the work on the Pi.

The two must have the same name. For example, to add a tool that rolls dice:

1. **Describe it.** Add this inside the `DECLARATIONS` list, before the closing `]`.
   `parameters` lists what Gemini has to fill in. Leave it out if there is nothing:

   ```python
   {"name": "roll_dice", "description": "Roll some dice.",
    "parameters": {"type": "object", "required": ["count"],
                   "properties": {"count": {"type": "integer", "description": "1 to 5"}}}},
   ```

2. **Write the method.** Add this at the end of the `Tools` class, indented like the
   methods above it:

   ```python
   def roll_dice(self, count):
       count = whole_number(count, "count", 1, 5)
       rolls = [random.randint(1, 6) for _ in range(count)]
       return f"You rolled {' and '.join(str(roll) for roll in rolls)}."
   ```

3. **Import what it uses.** At the top of the file, with the other imports:

   ```python
   import random
   ```

4. **Copy it to the Pi:**

   ```bash
   scripts/deploy.sh
   ```

5. **Restart the service**, so that it uses the new code:

   ```bash
   ssh -t zap@sparky "sudo systemctl restart voice"
   ```

6. **Try it.** Say "Hey Jarvis", then "Roll two dice".

Gemini will use it straight away. To have the Pi recognize it without Gemini,
[add ways of asking](#add-a-way-of-asking) too.

Two things to know when you write the method:

- **Check the values you are given.** Gemini chooses them and can get them wrong.
  `whole_number()` above refuses anything but 1 to 5.
- **What you return decides who words the reply:**

  | Return | What happens | Good for |
  |---|---|---|
  | A sentence, like `"You rolled 4 and 2."` | The Pi speaks it as it is, which is faster | Most tools |
  | Data, like `{"celsius": 21.5}` | It goes back to Gemini, which words the answer | Facts you might ask about in different ways |

## Example tools for hardware you add

**These five tools are not in the program.** They need parts that you connect yourself,
so they are not in `voice/tools.py`, and `scripts/deploy.sh` does not install them. The
tools that are already there are listed under [Tools](#tools).

| Example | Part to connect | Say, for example |
|---|---|---|
| [`set_relay`](#digital-output-a-relay) | A relay that switches a fan | "Turn the fan on" |
| [`set_lamp`](#pwm-a-dimmable-led) | An LED | "Set the lamp to 30 percent" |
| [`get_door`](#digital-input-a-door-switch) | A door switch | "Is the door open?" |
| [`get_room_temperature`](#i2c-a-temperature-sensor) | A TMP102 or LM75 sensor | "How warm is it in here?" |
| [`get_knob`](#spi-an-analogue-knob) | A knob, on an MCP3008 chip | "Where is the knob set?" |

To add one:

1. Connect the part, using the [free pins](#pins).
2. For I2C or SPI, [turn it on](#what-to-turn-on-in-the-pis-settings) and reboot.
3. Copy the example's import, set-up line, description and method into
   `voice/tools.py`. Each example says where they go.
4. Run `scripts/deploy.sh` and restart the service, as in steps 4 and 5 of
   [Add a tool](#add-a-tool).

Only copy the examples you have parts for. The code is a starting point: it has not
been tried with real parts.

### Pins

The Voice HAT already uses some pins and brings others out on its headers:

| GPIO | Use |
|---|---|
| 16, 18, 19, 20, 21 | **Taken:** sound (amplifier switch and I2S) |
| 23, 25 | **Taken:** button and its LED |
| 0, 1 | **Taken:** the HAT's ID chip |
| 26, 6, 13, 5, 12, 24 | Free: "servo" headers 0 to 5 |
| 4, 17, 27, 22 | Free: "driver" headers 0 to 3 |
| 2, 3 | Free: I2C |
| 7, 8, 9, 10, 11 | Free: SPI |
| 14, 15 | Free: serial port |

GPIO pins are 3.3 V. **Never connect 5 V to one**; the servo headers also carry a
5 V supply pin. Give each LED a resistor (330 ohms is typical), and drive motors
and relays through a transistor or a relay module, not straight from a pin.

### What to turn on in the Pi's settings

| For | Setting | `/boot/firmware/config.txt` |
|---|---|---|
| Digital input and output | None | |
| PWM with gpiozero | None: it is done in software | |
| I2C | `sudo raspi-config nonint do_i2c 0` | `dtparam=i2c_arm=on` |
| SPI | `sudo raspi-config nonint do_spi 0` | `dtparam=spi=on` |

I2C and SPI are off by default. The commands make the `config.txt` change for
you; reboot afterwards. The `zap` account is already allowed to use all of them.
For I2C, `sudo apt install i2c-tools`, then `i2cdetect -y 1` lists what is
connected.

Do not add `dtoverlay=pwm-2chan` without choosing pins. Its default pins, 18 and
19, carry the HAT's sound.

### Digital output: a relay

At the top of the file:

```python
from gpiozero import OutputDevice
```

At the end of `Tools.__init__`:

```python
self.relay = OutputDevice(17)  # driver header 1
```

In `DECLARATIONS`:

```python
{"name": "set_relay", "description": "Turn the fan on or off.",
 "parameters": {"type": "object", "required": ["on"],
                "properties": {"on": {"type": "boolean"}}}},
```

At the end of the `Tools` class:

```python
def set_relay(self, on):
    if not isinstance(on, bool):
        raise ValueError("on must be true or false")
    self.relay.value = on
    return f"The fan is {'on' if on else 'off'}."
```

### PWM: a dimmable LED

At the top of the file:

```python
from gpiozero import PWMLED
```

At the end of `Tools.__init__`:

```python
self.lamp = PWMLED(12)  # servo header 4
```

In `DECLARATIONS`:

```python
{"name": "set_lamp", "description": "Set the lamp's brightness.",
 "parameters": {"type": "object", "required": ["percent"],
                "properties": {"percent": {"type": "integer",
                                           "description": "0 is off, 100 is full"}}}},
```

At the end of the `Tools` class:

```python
def set_lamp(self, percent):
    percent = whole_number(percent, "percent", 0, 100)
    self.lamp.value = percent / 100
    return f"The lamp is at {percent} percent." if percent else "The lamp is off."
```

### Digital input: a door switch

At the top of the file:

```python
from gpiozero import Button
```

At the end of `Tools.__init__`:

```python
self.door = Button(24, pull_up=True)  # servo header 5: switch between pin and ground
```

In `DECLARATIONS`:

```python
{"name": "get_door", "description": "Find out if the door is open or closed."},
```

At the end of the `Tools` class:

```python
def get_door(self):
    return f"The door is {'closed' if self.door.is_pressed else 'open'}."
```

### I2C: a temperature sensor

For a TMP102 or LM75 at its usual address, 0x48. Needs I2C turned on.
There is nothing to add to `Tools.__init__`.

At the top of the file:

```python
from smbus2 import SMBus
```

In `DECLARATIONS`:

```python
{"name": "get_room_temperature", "description": "Get the room temperature from the sensor."},
```

At the end of the `Tools` class:

```python
def get_room_temperature(self):
    with SMBus(1) as bus:
        high, low = bus.read_i2c_block_data(0x48, 0x00, 2)
    value = (high << 8 | low) >> 4
    if value & 0x800:  # negative temperatures
        value -= 0x1000
    return {"celsius": round(value * 0.0625, 1)}
```

If the sensor is missing, the error goes to Gemini, which tells you that it
couldn't read it. For most other sensors, use a ready-made driver, such as the
CircuitPython ones that run on the Pi through Adafruit Blinka. Install those in
the program's own environment, `voice/venv`.

### SPI: an analogue knob

For a potentiometer on channel 0 of an MCP3008. Needs SPI turned on.

At the top of the file:

```python
from gpiozero import MCP3008
```

At the end of `Tools.__init__`:

```python
self.knob = MCP3008(channel=0)
```

In `DECLARATIONS`:

```python
{"name": "get_knob", "description": "Get the position of the knob, in percent."},
```

At the end of the `Tools` class:

```python
def get_knob(self):
    return f"The knob is at {round(self.knob.value * 100)} percent."
```

## Use something other than Gemini

Your words go to a **destination** once Whisper has turned them into text. It sends
back the reply to speak. Listening, transcribing and speaking stay the same whichever
one you use:

| Destination | Does |
|---|---|
| `gemini` (normal) | Handles [simple requests](#what-stays-on-the-pi) on the Pi, and sends the rest to Gemini, which can use the [tools](#tools) |
| `gemini-only` | Sends everything to Gemini |
| `echo` | Says "You said: ..." back to you, for testing without a network |

You could add one for another AI service, a model on your Mac or a home automation
system. In the code, it is a function that takes your text and returns the text to
speak. For example, to add one that writes down what you say:

1. **Write it.** In `voice/destinations.py`, add this above the `DESTINATIONS` line.
   The outer function runs once, at the start. The inner one runs for each request:

   ```python
   def make_notes(_tools):
       """Save what the user says to notes.txt in the home folder."""
       def save(text):
           with open(Path.home() / "notes.txt", "a", encoding="utf-8") as notes:
               notes.write(text + "\n")
           return "I wrote that down."
       return save
   ```

2. **Import what it uses.** At the top of the file, with the other import:

   ```python
   from pathlib import Path
   ```

3. **Give it a name.** Add it to `DESTINATIONS`:

   ```python
   DESTINATIONS = {"gemini": make_gemini, "gemini-only": Gemini, "echo": make_echo, "notes": make_notes}
   ```

4. **Copy it to the Pi, and stop the service** so that you can try it by hand:

   ```bash
   scripts/deploy.sh
   ```

   ```bash
   ssh -t zap@sparky "sudo systemctl stop voice"
   ```

5. **Try it with typed text**, without the microphone or speaker:

   ```bash
   ssh -t zap@sparky "voice/venv/bin/python voice/voice_loop.py --destination notes --text 'Buy some milk'"
   ```

   Leave out `--text 'Buy some milk'` to talk to it instead.

6. **Start the service again.** To go on using Gemini:

   ```bash
   ssh -t zap@sparky "sudo systemctl start voice"
   ```

   Or to use yours from now on:

   ```bash
   ssh -t zap@sparky "sudo bash voice/install-service.sh --destination notes"
   ```

Only `gemini` can use the tools. A new destination is given them (`_tools` above), but
needs its own code to choose and run them, as `voice/gemini.py` does.

## Check things

| Command | Checks |
|---|---|
| `python3 -m unittest discover tests` | Program logic, on the Mac |
| `voice/venv/bin/python voice/voice_loop.py --text "Flash the light twice"` (on the Pi) | Requests and tools, without audio |
| `python3 voice/check_button.py` (on the Pi) | Button and LED |
| `voice/venv/bin/python voice/voice_loop.py --wav FILE` (on the Pi) | Transcribing a file, without the button |
| `python3 voice/bench_whisper.py FILE` (on the Pi) | Speed of three Whisper setups; also needs `ggml-tiny.en.bin` |

## Voice HAT notes

- The microphones are very quiet (speech averages about -51 dB), so recordings
  are boosted in software. Do not compare them with a fixed volume: the end of a
  request is judged between the room's level and that of your "Hey Jarvis" or, after a
  tap, of your request itself.
- The HAT has no hardware volume control and only runs at 48 kHz, 32-bit stereo.
  The `plughw` device converts for us.
- Button: GPIO 23. LED: GPIO 25.

## Network note

Connections try IPv4 first with a 3 second limit. On this network IPv6 is
advertised but does not work, and Python would otherwise stall for minutes.

## License

[MIT](LICENSE). The packages that the set-up scripts install have their
own licenses. RHVoice comes from the "non-free" part of Debian, and its voices have
differing terms. Piper (`piper-tts`) is GPL-3.0-or-later, which matters if you pass on a
copy of this program together with it. Each Piper voice also has its own terms.
