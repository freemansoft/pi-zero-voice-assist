# pi-zero-voice-assist

A voice assistant for a Raspberry Pi Zero 2 W. It uses a Google AIY Voice HAT v1.

1. Say **"Hey Jarvis"**, or **tap the button**.
2. Wait for the button's light to blink, then ask. It notices when you stop.

You can also **hold the button** while you speak, which suits a noisy room.
A press of under a second counts as a tap.

**To stop the assistant,** tap the button while it is listening, thinking or speaking. Tap again to
ask something else.

The Pi turns your speech into text with Whisper. It answers
[simple requests](#what-stays-on-the-pi) itself. An AI service answers the rest, from the text
only. It is Google's [Gemini](docs/gemini.md), or an [OpenAI-style service](docs/openai.md).

| Button light | Means |
|---|---|
| Single blinks | Listening to your request |
| Double blinks | Working, on the Pi |
| Triple blinks | **Waiting for the AI service**, so the text of your request has been sent |
| On, off, pulsing or breathing | Idle, as you last asked |

You can [control this light too](docs/local-requests.md#button-light). The assistant takes it over during each request.

**Contents:** [Tools](#tools) · [What stays on the Pi](#what-stays-on-the-pi) ·
[How it fits together](#how-it-fits-together) · [Set up](#set-up) · [Run](#run) ·
[Start at boot](#start-at-boot) · [Wake phrase](#wake-phrase) ·
[Speech to text](#speech-to-text) · [Voices](#voices) ·
[Memory, and 1 GB boards](#memory) · [Speed](#how-long-answers-take) ·
[Post to Discord](#post-to-discord) · [Reminders](#reminders) · [Add a tool](#add-a-tool) · [Check things](#check-things)

**More detail:** [How requests are answered](docs/how-requests-are-answered.md) ·
[Fitting Piper into memory](docs/piper-memory.md) ·
[Example tools for hardware you add](docs/hardware-tools.md) ·
[Gemini](docs/gemini.md) · [OpenAI-style services](docs/openai.md) ·
[Destinations](docs/destinations.md) ·
[Weather](docs/weather.md) · [Wikipedia](docs/wikipedia.md) · [Discord](docs/setup-discord.md) ·
[What you can say without an AI service](docs/local-requests.md)

## Tools

A tool is one thing that the Pi can do. You don't need exact words. The AI service works out what you mean if the Pi can't.

| Tool | Does | Arguments | Say, for example |
|---|---|---|---|
| `set_led` | Turns the button light on or off, and leaves it that way | `on`: true or false | "Turn the light on" |
| `flash_led` | Flashes the button light sharply | `times`: 1 to 10 | "Flash the light three times" |
| `pulse_led` | Fades the button light up and down | `times`: 1 to 5, or none to keep going. Turning the light on or off stops it<br>`breathe`: true for a slower fade | "Pulse the light", "Make the light breathe" |
| `set_volume` | Changes how loud it speaks, and remembers it | `percent`: 10 to 100 (40 is normal)<br>or `change`: up or down, by 15 | "Turn the volume up" |
| `get_volume` | Says how loud it is set to speak | None | "What's the volume?" |
| `set_timer` | Starts a timer, announced aloud when it ends | `seconds`: 1 to 86400 (a day)<br>`label`: optional name | "Set a pasta timer for ten minutes" |
| `set_reminder` | [Reminds you](#reminders), or adds a to-do | `text`: what to do<br>`seconds`: from now, or `when`: a date | "Remind me in 20 minutes to check the oven" |
| `cancel_timers` | Cancels every running timer and timed reminder | None | "Cancel my timers" |
| `list_timers` | Says which timers and timed reminders are running, and the time left | None | "How long is left on the timer?" |
| `get_device_status` | Gets the processor temperature, free memory, free storage and uptime | `about`: temperature, memory, storage, uptime or all | "How hot are you?" |
| `get_setup` | Says which speech model, voice, AI models and wake phrase it uses. Also says how long your last request took | `about`: speech_to_text, voice, ai_model, wake_phrase, timing or all | "What voice are you using?" |
| `get_weather` | Gets the weather now, or the forecast up to a week ahead | `when`: now, today, tomorrow, a weekday or week<br>`place`: a town, or none for your home | "Will it rain tomorrow?", "What's the weather in Paris?" |
| `set_home` | Remembers where you live, for the weather | `place`: a town, with its state or country | "Set my home to Portland, Maine" |
| `look_up_topic` | Reads the start of a [Wikipedia](docs/wikipedia.md) article | `topic`: a person, place or thing | "Look up Ada Lovelace" |
| `get_date_time` | Gets the date, time and weekday, here or in another place | `zone`: the time zone of another place | "What time is it?", "What time is it in Tokyo?" |
| `post_item` | Posts a to-do, note or message to [Discord](#post-to-discord) | `kind`: todo, note or message<br>`text`: the item | "Add milk to my list" |
| `read_items` | Reads the latest posts in the [Discord](#post-to-discord) channel aloud | `count`: 1 to 10, or none for 3<br>`kind`: todo, note, message, or none for all<br>`sender`: a device or person, or none for all | "What are my last three to-dos?" |

- **Timers and timed reminders:** up to 10 can run at once. A restart loses them.
- **[Wikipedia](docs/wikipedia.md)** needs no key or set-up.
- **[Weather](docs/weather.md)** comes from Open-Meteo, and needs no key. Say where you live
  first: "Set my home to Portland, Maine".

## What stays on the Pi

The Pi handles simple requests without an AI service. That is quicker, and works when the
service is busy. Ask "What can you do locally?" for a summary. These are examples, and
[this page has every wording](docs/local-requests.md).

| Request | For example | What is sent |
|---|---|---|
| Button light | "Turn the light on", "Flash the light twice" | Nothing |
| Volume | "Louder", "Set the volume to 50" | Nothing |
| Timers | "Set a pasta timer for ten minutes", "How much time is left?" | Nothing |
| Time and date | "What time is it?", "What day is today?" | Nothing |
| Device status | "How hot are you?", "What is your status?" | Nothing |
| Its own setup | "What Whisper model are you using?", "How long did that take?" | Nothing |
| What it heard | "What did you hear?", "Say that again" | Nothing |
| [Changing your mind](#never-mind) | "Never mind", "Cancel that" | Nothing |
| Weather and home | "Will it rain tomorrow?", "Set my home to Portland, Maine" | The place, to Open-Meteo |
| Wikipedia | "Look up Ada Lovelace" | The topic, to Wikipedia |
| Timed reminders | "Remind me in 20 minutes to check the oven" | Nothing |
| Notes and to-dos | "Add milk to my list", "Take a note. The plumber comes Tuesday" | The item and the Pi's hostname, to Discord |
| Reading them back | "What's on my list?", "Read my last five notes" | A request, to Discord |
| **Anything else** | "What time is it in Tokyo?", "Why is the sky blue?" | **The text, to the AI service** |

- **Your voice** is never sent, only text.
- **The text goes to one AI service,** the one that you [chose](docs/destinations.md).
- **The microphone** is always on for the wake phrase. That audio is never saved.
- **The log** stays on the Pi. It includes the text of your requests.
- **With Gemini,** Google may use text from the free tier to improve its products. People may review it.
- **Two simple requests** work together: "Turn the light on and set the volume to 50".
- **Follow-ups** work too, such as "And tomorrow?" after the weather.
- **The AI service doesn't know** about requests that the Pi handled.
- **If the Pi can't do one,** such as an unknown place, it asks the service.

### Local-only mode

The assistant works without an AI service. It handles simple requests, and says that it can't do the
rest. Nothing goes to an AI service. There are two ways to use it:

- **Without a key.** Skip step 5 of the [set-up](#set-up). To add an AI service later,
  set up [Gemini](docs/gemini.md#set-it-up) or [another](docs/openai.md#set-it-up). Then
  [install the service again](#start-at-boot), and choose it.
- **By choice.** [Install the service again](#start-at-boot), and choose None.

Some things need an AI service, such as the time in Tokyo. So do "Remind me at 5 PM" and most
other wordings.
Weather, Wikipedia and Discord still work, so places, topics and to-dos go to them.

### Check what it heard

Use this to tell a mishearing from a poor answer:

| Ask | What happens |
|---|---|
| "What did you hear?" or "What did I last say?" | It says your last request back, and what handled it |
| "Say that again" or "What did you say?" | It repeats its last answer. Nothing is done again |
| "Do it again" | It repeats the last action, such as flashing the light |

It only remembers the last request, and forgets it at a restart. The
[log](#now-that-it-is-a-service) has older ones. This doesn't work with
`--no-local`.

### Never mind

If you wake the assistant by mistake, say "Never mind" or "Cancel that". The light stops blinking,
and the assistant says nothing. "Forget it" and "Stop" work too.

- **It works halfway through:** "Set a timer for, never mind." There has to be a short pause.
- **It doesn't undo anything.** To stop a timer, say "Cancel my timers".
- **Saying nothing** works too. The assistant gives up after 4 seconds.
- **A tap of the button** cancels at any time. While the assistant listens, nothing you said is used.
- **Once the assistant is thinking or speaking,** it can't hear you, so tap the button. It may already
  have done what you asked.
- **A reminder** that you cut off in its first moments is said once more.
- **This is handled on the Pi,** so it doesn't work with `--no-local`. The button still does.

### Ask about its setup

The answers come from the running program, so they match your options.

| Ask | It says |
|---|---|
| "How are you set up?" | A summary, and what else you can ask |
| "Tell me about your Whisper model" or "How big is your window?" | The speech to text model and its size. Then the [windows](#from-recording-to-window), and the longest request |
| "What voice are you using?" | The speaking program and voice |
| "What AI model are you using?" | The models it asks, in order |
| "What is your wake word?" | The phrase to say |
| "How long did that take?" | The length and window of the request before. Then the time to transcribe, answer and start speaking |

### Add a way of asking

The wording is in `voice/commands.py`. The top of the file explains the brackets.

```python
("set_led", {"on": True}, [
    "(turn|switch|put) {light} on",
    "(turn|switch|put) on {light}",
    "{light} on",
]),
```

1. Find the request. Add a line in lower case, such as `"light it up",`.
2. Add an example to `LOCAL` in `tests/test_local.py`.
3. Run `python3 scripts/list_requests.py` to update [the list of wordings](docs/local-requests.md).
4. Run `python3 -m unittest discover tests`.
5. Run `scripts/deploy.sh --restart zap@sparky`.

Use [`--no-local`](docs/destinations.md#skip-the-pi) to send everything to the AI service instead.

## How it fits together

### Answering a request

Everything is on the Pi except the three shaded boxes. The Mac is not needed, unless your AI
model runs on it.

```mermaid
flowchart TB
    you(["You: button and microphones"])
    ears["Listen<br/>listening.py, wake.py"]
    whisper["Speech to text<br/>whisper-server"]
    local{"Simple request?<br/>local.py, commands.py"}
    gem["Ask the AI service<br/>assistant.py, with gemini.py<br/>or openai_style.py"]
    api["Gemini, or an<br/>OpenAI-style service"]
    tools["Do it<br/>tools.py, weather.py,<br/>wikipedia.py"]
    discord["Discord"]
    lookups["Open-Meteo<br/>and Wikipedia"]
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
    tools <-->|"items to post,<br/>posts to read"| discord
    tools <-->|"place or topic,<br/>forecast or article"| lookups
    tools -->|"result in words"| speech
    speech -->|"the reply"| out
    classDef cloud fill:#fde7c8,stroke:#b86e00,color:#000
    class api,discord,lookups cloud
```

The diagram leaves out a few things:

- **`voice_loop.py`** runs every step except Whisper, which is a separate program.
  [Moonshine](#moonshine) runs inside it instead.
- **Some results** go back to the AI service to be put into words.
- **Discord** is only used if you [set it up](docs/setup-discord.md). It has
  [its own diagrams](docs/setup-discord.md#how-it-works).

[How requests are answered](docs/how-requests-are-answered.md) follows four requests step
by step.

### Building and deploying

The Mac is only needed to edit, build and deploy.

```mermaid
flowchart TB
    subgraph web["Downloads"]
        github["GitHub<br/>whisper.cpp source"]
        files["PyPI, Hugging Face and GitHub<br/>Python packages, Whisper and<br/>Moonshine models, Piper voice"]
        debian["Debian<br/>apt packages and<br/>container image"]
    end
    subgraph mac["Mac"]
        repo["This repository"]
        subgraph colima["Colima (Docker, arm64)"]
            container["debian:trixie container<br/>git, cmake, g++"]
        end
        build["build/pi<br/>whisper-server, whisper-cli,<br/>whisper-bench"]
        deploy["scripts/deploy.sh"]
        packages["scripts/install-packages.sh"]
    end
    subgraph pi["The Pi"]
        setup["setup-pi.sh<br/>sound card, apt packages"]
        service["install-service.sh"]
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
    folder -->|"run once, with sudo"| service
    service -->|"writes voice.service"| systemd
    debian --> setup
    debian --> container
    systemd -->|"starts at boot, and after a crash"| running
```

## Set up

You need:

- **A card** with 64-bit Raspberry Pi OS Lite (trixie). In Raspberry Pi Imager, set the
  host name, user, Wi-Fi and time zone. Turn on SSH too. The assistant goes by the host name.
- **A Mac** or similar, with `ssh`, `rsync`, `curl` and Python 3 with `pip`.
- **Docker** for arm64 on that computer, such as Colima on Apple silicon.
- **A Gemini key** from [AI Studio](https://aistudio.google.com/apikey). Leave billing off
  to stay on the free tier. This is optional; see [local-only mode](#local-only-mode).
  An [OpenAI-style service](docs/openai.md) works in its place.

Run these on the Mac, from this folder. Use your Pi's user and
name in place of `zap@sparky`. Scripts that change a Pi stop without it.

1. Prepare the Pi. This copies your SSH key and installs packages. It turns on the HAT
   and reboots:

   ```bash
   scripts/setup-ssh.sh zap@sparky
   ```

2. Install the Whisper and Moonshine models, wake word detector and Piper voice, once:

   ```bash
   scripts/install-packages.sh zap@sparky
   ```

3. Build whisper.cpp for the Pi. Set `DOCKER_CONTEXT` if you have several Docker engines:

   ```bash
   scripts/build-whisper.sh
   ```

4. Copy the program to the Pi. Repeat this after each change:

   ```bash
   scripts/deploy.sh zap@sparky
   ```

5. Save the key of an AI service. This is optional. For Gemini:

   ```bash
   scripts/setup-gemini.sh zap@sparky
   ```

   For an [OpenAI-style service](docs/openai.md), use `scripts/setup-openai.sh`. You can set up
   both, and choose one when you [start it at boot](#start-at-boot).

<details>
<summary>Step 1 by hand</summary>

`ssh-copy-id` asks for the Pi's password:

```bash
ssh-copy-id zap@sparky
```

Install the packages and turn on the HAT. Then turn off the default audio, and reboot:

```bash
scp scripts/setup-pi.sh zap@sparky: && ssh -t zap@sparky "sudo bash setup-pi.sh && sudo reboot"
```

</details>

## Run

```bash
ssh -t zap@sparky "voice/venv/bin/python voice/voice_loop.py"
```

It says "Ready." when it can listen. A request can last 10 seconds. This uses Gemini. For an
OpenAI-style service, add `--destination openai`.

### Options

You can combine these, by hand or [at boot](#start-at-boot).

| Option | Does |
|---|---|
| None | Listens for "Hey Jarvis", uses Gemini, and chooses models by [memory](#memory) |
| `--tts piper`, `rhvoice` or `flite` | Speaks with that [voice](#voices). Otherwise, [memory](#memory) decides |
| `--stt whisper` | Turns [speech into text](#speech-to-text) with Whisper. This is the default |
| `--stt whisper-base` or `whisper-tiny` | The same, accurately or quickly |
| `--stt moonshine` | Uses [Moonshine](#moonshine) instead. It needs more than 512 MB |
| `--wake-phrase NAME` | Listens for [another phrase](#wake-phrase) |
| `--no-wake-word` | Listens only when you press the button |
| `--destination local` | Uses [local-only mode](#local-only-mode): nothing goes to an AI service |
| `--destination openai` | Asks an [OpenAI-style service](docs/openai.md) in place of Gemini, such as Ollama on your Mac |
| `--no-local` | Sends everything to the AI service, even [what the Pi can answer](#what-stays-on-the-pi) |
| `--destination NAME` | Uses another [destination](docs/destinations.md), such as `echo` |

## Start at boot

Install it as a service, once:

```bash
ssh -t zap@sparky "sudo bash voice/install-service.sh"
```

It asks which AI service to use: Gemini, an [OpenAI-style one](docs/openai.md), or none. To skip
the question, add `--destination`, such as `--destination gemini`.

Run it again to change the [options](#options), such as `--wake-phrase nabu --tts rhvoice`.
**Other options are not kept,** so give all the ones you want. It shows the old and new ones.

It restarts itself after a crash. It gives up after 5 failed starts in 5 minutes.

### Now that it is a service

**After you change the program,** copy it and restart the service. This clears any timers:

```bash
scripts/deploy.sh --restart zap@sparky
```

**To restart it without copying:**

```bash
ssh -t zap@sparky "sudo systemctl restart voice"
```

**To follow what it hears and says,** run this. Ctrl+C stops watching:

```bash
ssh -t zap@sparky "journalctl -u voice -f"
```

**The log can't fill the card.** Raspberry Pi OS keeps it in memory, and drops the oldest
entries. The limit is about 8 MB on a Zero 2 W. A reboot clears it, but restarting the
service doesn't.

**Don't also start it by hand.** Only one copy can use the microphone, button and light.
Stop the service first:

```bash
ssh -t zap@sparky "sudo systemctl stop voice"
```

Start it again afterwards:

```bash
ssh -t zap@sparky "sudo systemctl start voice"
```

| Command | Does |
|---|---|
| `systemctl status voice` | Shows whether it is running |
| `sudo systemctl disable --now voice` | Stops it, and no longer starts it at boot |

## Wake phrase

| Name | Say | Heard, of 56 quiet clips |
|---|---|---|
| `jarvis` (normal) | "Hey Jarvis" | 51 |
| `nabu` | "Okay Nabu" | 54 |
| `mycroft` | "Hey Mycroft" | 56 |
| `alexa` | "Alexa" | 42; Amazon devices nearby will answer too |

The clips are computer voices, made as quiet as the HAT hears people. A person has only
tried "Hey Jarvis". It heard 14 of 15 tries, up to across the room.

**Say "Okay NAH-boo",** not "Hey Nabu", which is heard far less. "OK Jarvis" used to wake `nabu`
too, so it is stricter since that test. It still hears as many normal clips. It heard 18 of 22
very quiet ones, down from 20.

[Set up the service again](#start-at-boot) with `--wake-phrase NAME` to change it. Any
other phrase needs a new microWakeWord model, trained on a computer.

| Problem | Change |
|---|---|
| Wakes up by mistake | Raise `cutoff` in `voice/phrases.py`, for example to 0.8 |
| Doesn't hear you | Lower `cutoff`; test distances with `voice/venv/bin/python voice/wake_trial.py --wake-phrase NAME` (on the Pi, with the service stopped) |
| Cuts you off when you pause | Hold the button while you speak. Or raise `END_SILENCE` or `SHORT_END_SILENCE` in `voice/listening.py` |
| Cuts you off when you speak quietly | Look for "Stopped after" in the [log](#now-that-it-is-a-service). Its two levels are close if this is why |

It ignores the phrase while it is thinking or speaking.

## Speech to text

Whisper runs on the Pi. Choose a model with `--stt whisper-NAME`:

| Name | Whisper model | Fully right, near | Fully right, far | Time for 2 to 4 s of speech |
|---|---|---|---|---|
| `base` (normal) | `ggml-base.en-q5_1` | 79% | 70% | 3.7 s |
| `tiny` | `ggml-tiny.en-q5_1` | 62% | 58% | 2.5 s |

- **The test,** on 23 December 2026, was 25 requests in 8 computer voices. They were as
  quiet as the HAT hears people.
- **One wrong word** counts as a miss. Many of the rest are still understood.
- **`base`** needs about 40 MB more [memory](#memory).
- **`tiny`** sometimes gets stuck and repeats itself.
- **A hint** of words to expect is not used. It made `tiny` worse, and barely helped `base`.

### Moonshine

Moonshine is another model that runs on the Pi. Choose it with `--stt moonshine`. **It needs more
than 512 MB,** so a Pi Zero 2 W uses Whisper instead.

| | Whisper `base` | Moonshine base |
|---|---|---|
| Time for 2.5 s of speech | 3.5 s | 1.3 s |
| Time for 4 s of speech | 3.8 s | 2.0 s |
| Time for 6 s of speech | 6.2 s | 3.3 s |
| Fully right, near | 79% | 73% |
| Fully right, far | 70% | 64% |
| Fully right, in requests of about 4 to 10 s | 60% | 68% |
| Memory at its peak | 140 MB | 285 MB |

- **Times and memory** are from the Zero 2 W, on 24 December 2026. Nothing else was running.
- **The rest** is the same test as above, plus 64 longer recordings.
- **With a real voice, it did worse.** One person made 10 requests on a Pi 3. It got 4 right and
  3 wrong, and heard no words in 3. Whisper is the better choice so far.
- **Moonshine tiny** was tried too. It took 0.9 s, but only got 66% right near and 53% far.
- **The code** is in `voice/moonshine.py`. It uses sherpa-onnx.

### From recording to window

This is for Whisper `base`. `tiny` always gets the 10.2 s window. Moonshine records in the same
way, but has no window.

```mermaid
flowchart TB
    start{"How did you start?"}
    quiet["Record until<br/>1 or 2 s of quiet,<br/>or for 10 s"]
    held["Record until<br/>you let go,<br/>or for 10 s"]
    none(["Stop: nothing<br/>to transcribe"])
    trim["Trim the quiet,<br/>leaving about 0.3 s"]
    length{"How long is<br/>the recording?"}
    small["6.4 s window"]
    middle["7.7 s window"]
    full["10.2 s window"]
    whisper(["Whisper"])
    start -->|"wake phrase, or a tap under 1 s"| quiet
    start -->|"button held for 1 s or more"| held
    quiet -->|"nobody spoke for 4 s,<br/>or you tap the button"| none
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

`voice/listening.py` decides when a recording starts and ends:

| You | Starts | Ends |
|---|---|---|
| Say the wake phrase, pause, then ask | About 0.3 s before your request | After 1 s of quiet, or 2 s if you have said little |
| Say the wake phrase and ask in one breath | With the phrase, which is then removed from the text | After 1 s of quiet, or 2 s if you have said little |
| Tap the button (under 1 s) | About 0.3 s before you speak, or at the press if you speak straight away | After 1 s of quiet, or 2 s if you have said little |
| Hold the button (1 s or more) | When you press | About 0.2 s after you let go |
| Say nothing after the phrase or a tap | | After 4 s, and Whisper is not used |
| Tap the button while it listens | | At once, and Whisper is not used |

Every recording stops at 10 seconds, even if you are still talking.

Whisper takes as long over silence as over speech. So the program matches its window to
the recording. The sizes are `WINDOWS`, in `voice/voice_loop.py`:

| Recording | Window | Time with `base` |
|---|---|---|
| Up to 4 s | 6.4 s | 3.7 to 4.0 s |
| 4 to 6 s | 7.7 s | 4.4 to 4.9 s |
| 6 to 10 s | 10.2 s | 5.9 s |

The window needs room to spare. The 6.4 s window got 42% of words wrong in 5 to 6 s
recordings. The next size up got 1% wrong. `tiny` always uses the largest, because it
repeats itself more in a smaller one.

## Voices

RHVoice, Flite and Piper are all installed. [Memory](#memory) decides which one speaks:

- **512 MB or less:** RHVoice `slt`, which needs about 20 MB a phrase.
- **More than 512 MB:** Piper `en_US-lessac-low`. It sounds more natural, but needs about
  200 MB.

If Piper fails, RHVoice speaks. If that fails, Flite does.

These were tried on the Pi Zero 2 W, on 23 December 2026. None uses the cloud.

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
| Piper `en_US-lessac-low` (with `--tts piper`) | US woman | 63 MB | 194 MB | 7.1 s | 0.9 s | 2.8 s |
| Piper `en_US-ryan-low` | US man | 63 MB | 184 MB | 6.8 s | 0.9 s | 2.4 s |
| Piper `en_US-amy-low` | US woman | 63 MB | 202 MB | 12.3 s | 1.3 s | 3.3 s |
| Piper `en_GB-alan-low` | British man | 63 MB | 202 MB | 6.8 s | 1.2 s | 3.3 s |
| Piper `en_US-lessac-medium` | US woman, higher quality | 63 MB | 207 MB | 6.8 s | 1.3 s | 3.4 s |
| Kitten TTS 2 Pico, `eleanor` | Woman | 8 MB | 111 MB | 5.5 s | 2.0 s | 3.8 s |
| Kitten TTS 2 Pico int4, `eleanor` | Woman | 4 MB | 96 MB | 3.7 s | 1.9 s | 3.7 s |
| Kitten TTS 2 Nano, `grace` | Woman | 17 MB | 197 MB | 4.9 s | 5.0 s | 8.6 s |
| Silero | Not tried | 57 MB | | | | |

- **Reply times** are for making all of the speech. The short reply is "Timer set for ten
  minutes." The long one gives the temperature and uptime, in 15 words.
- **Peak memory** is for the voice alone, on the long reply.
- **Flite and RHVoice** start afresh each time, so the times include loading. The first run
  is the slower one.
- **RHVoice** makes two phrases at once, so that the next is ready in time. It comes from
  Debian's `rhvoice` and `rhvoice-english`.
- **Flite's extra voices** are at <http://www.festvox.org/flite/packed/flite-2.0/voices/>.
- **Kitten** normally needs PyTorch and spaCy, which are far too big here. These figures
  use Piper's eSpeak instead, so it may pronounce words worse than it should.
- **Silero** has no English voice without PyTorch, a 468 MB download.

### Change the voice

- **RHVoice:** set `RHVOICE_VOICE` in `voice/speech.py` to `clb`, `bdl` or `alan`.
  `RHVOICE_LOUDNESS` evens out how loud they are. Then deploy and restart.
- **Piper, RHVoice or Flite:** [set up the service again](#start-at-boot) with
  `--tts piper`, `--tts rhvoice` or `--tts flite`.
- **Another Piper voice:** set `VOICE` and `VOICE_URL` in `scripts/install-packages.sh`.
  Set `PIPER_VOICE` in `voice/speech.py` too.

## Memory

The program looks at the memory that Linux reports, and chooses:

| Memory | Voice | Whisper |
|---|---|---|
| 512 MB or less | RHVoice | `base` |
| 512 MB or less, with `--tts piper` | Piper | `tiny` |
| More than 512 MB | Piper | `base` |

`--stt` and `--tts` override this. Moonshine only works above 512 MB.

### On the Pi Zero 2 W, with 512 MB

Linux reports 415 MB. Its swap is compressed memory, not space on the card, so it adds
little. These were measured, except the first:

| Part | Memory |
|---|---|
| Linux and everything else | About 100 MB, worked out from the rest |
| Whisper | 130 to 140 MB with `base`, about 104 MB with `tiny` |
| The program and wake word detector | About 56 MB |
| RHVoice, only while speaking | About 40 MB, for two phrases |
| Piper, all the time | 194 MB at its peak |
| Free when idle, with `base` and RHVoice | 140 to 160 MB |

| Whisper and voice | Does it fit? |
|---|---|
| `base` and RHVoice | **Yes.** An estimated 340 MB at the worst moment |
| `tiny` and Piper | **Just.** See [Fitting Piper into memory](docs/piper-memory.md) |
| `base` and Piper | **Not advised,** and not measured. Expect slow replies |

### With 1 GB

This covers a 1 GB Raspberry Pi, or another board with 1 GB. **`base` and Piper work well on
a Pi 3 Model B.** These were measured on it, on 24 December 2026:

| On a Pi 3 | Measured |
|---|---|
| Memory in use, of 904 MB | About 400 MB |
| Processor use while it waits | 3% |
| Whisper `base`, on 2.5 s and 4 s of speech | 3.7 s and 4.2 s |
| Moonshine, on the same | 2.7 s and 2.2 s |

The rest are estimates from the Zero 2 W:

| Options | You get | Estimated use, of about 900 MB |
|---|---|---|
| None | The best of both: `base` and Piper | Up to 490 MB |
| `--tts rhvoice` | A quicker start, but a more mechanical voice | Up to 340 MB |
| `--stt moonshine` | Much quicker transcripts, with slightly more mistakes | Up to 635 MB |
| `--stt whisper-tiny` | Quicker transcripts, with more mistakes | Up to 455 MB |
| `--tts rhvoice --stt whisper-tiny` | The least memory, for running other programs too | Up to 300 MB |

- **Start with no options.** There is plenty of room.
- **Use a good power supply,** of 5.1 V and 2.5 A for a Pi 3. A weak one slows it down.
- **A Pi 3** has the same kind of processor as the Zero 2 W. **A Pi 4 or 5** is faster.
- **A bigger Whisper model** should fit, but will be slower. Add it to `MODELS` in
  `scripts/install-packages.sh`, and to `WHISPER_MODELS` in `voice/voice_loop.py`.

### On another board, or without the Voice HAT

This is untried too. These parts assume a Pi and the HAT:

| What | Where | Change |
|---|---|---|
| HAT | `scripts/setup-pi.sh` | Run it with `--packages-only`. Otherwise it turns off the Pi's own sound |
| Sound device | `AUDIO_DEVICE` in `voice/listening.py` | Use the name from `arecord -L`, and keep `plughw:`. It serves the microphone and speaker. Two devices need a change to `voice/speech.py` |
| Microphone level | `GAIN` in `voice/wake.py` | Lower it from 20 for a louder microphone |
| Button and light | `BUTTON_PIN` and `LED_PIN` in `voice/voice_loop.py` | Both are needed to start. Only a Pi can use gpiozero. Other boards need new code in `main()` and `Light` |
| Processor | `scripts/build-whisper.sh` | The build runs on any 64-bit Pi. For Intel or AMD, change `--platform` and remove the ARM settings. Change `PLATFORMS` in `scripts/install-packages.sh` too |
| System | `scripts/build-whisper.sh`, `scripts/install-packages.sh` | They assume 64-bit Debian trixie and Python 3.13 |
| RHVoice | `scripts/setup-pi.sh` | It needs Debian's "non-free" packages, which Raspberry Pi OS turns on |

`check_button.py` and `wake_trial.py` in `scripts/` have their own copies of the pins.
`wake_trial.py` has its own sound device too.

## How long answers take

These run from the end of the recording to the first sound of the reply. Noticing that you
have stopped adds 1 second, or 2 after a short request. They were measured on 23 December 2026.

**Two things have changed since:**

- Whisper `base` adds about 1 second to most requests.
- The Pi now answers simple requests itself. That saves the time in the Gemini column.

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

- **Each question** was timed once, with `gemini-3.5-flash-lite`, a computer voice and Piper.
  Expect a second or two either way.
- **RHVoice** was timed later, on similar replies. Its totals are worked out from that.
- **Backups** are extra models asked at the same time, not extra round trips.

What keeps it quick:

- **No round trip** for simple requests, and one for most others.
- **Another model** is asked when one is busy. With Gemini, that also happens when one is slow.
- **Speech starts early,** because long first sentences are split at a comma.
- **Piper works ahead,** making the next phrase while one plays. Long phrases are split so that
  it keeps up. On a Pi 3, it takes 0.7 s to make each second of speech.
- **Piper** warms up while the AI service thinks, because Whisper pushes it out of memory.

Google can still be slow or busy. [Gemini](docs/gemini.md#model-failure-and-fallback) has the
order of the models that it asks.

## Post to Discord

This is optional. [The Discord page](docs/setup-discord.md) has the steps, the wordings, and
what a bot needs to know.

- "Add milk to my list" posts `todo: Milk`.
- "Take a note, the plumber comes Tuesday" posts `note: The plumber comes Tuesday`.
- "Tell Discord I'm home" posts `message: I'm home`.
- "What are my last three to-dos?" reads them back. This needs a bot too.

## Reminders

| Say | What happens |
|---|---|
| "Remind me to file my taxes" | It has no time, so it goes to [Discord](#post-to-discord) as `todo: File my taxes` |
| "Remind me in 20 minutes to check the oven" | The assistant says "Reminder: check the oven" then |
| "Remind me on April 10 to file my taxes" | The assistant can't do dates yet, and says so. Say "Hey Jarvis", then "Yes", to make it a to-do |
| "Remind me to call Mom at 5 PM" | The AI service works out how long that is. It has to be within 24 hours |

- **A restart loses timed reminders,** like timers.
- **"How much time is left?"** lists them, and "Cancel my timers" cancels them too.
- **"Set a reminder to …"** works the same way as "Remind me to …".

## Add a tool

A tool is something the AI model can ask the Pi to do. It has two parts with the same name, both
in `voice/tools.py`. For example, to roll dice:

1. **Describe it.** Add this to the `DECLARATIONS` list, before the closing `]`. The
   model reads it to [choose the tool and its values](docs/how-requests-are-answered.md#how-gemini-chooses-a-tool-and-its-values).
   Leave out `parameters` if there are none:

   ```python
   {"name": "roll_dice", "description": "Roll some dice.",
    "parameters": {"type": "object", "required": ["count"],
                   "properties": {"count": {"type": "integer", "description": "1 to 5"}}}},
   ```

2. **Write the method.** Add this at the end of the `Tools` class, indented like the others:

   ```python
   def roll_dice(self, count):
       count = whole_number(count, "count", 1, 5)
       rolls = [random.randint(1, 6) for _ in range(count)]
       return f"You rolled {' and '.join(str(roll) for roll in rolls)}."
   ```

3. **Import what it uses.** Add `import random` at the top of the file.
4. **Copy it to the Pi and restart** with `scripts/deploy.sh --restart zap@sparky`.
5. **Try it.** Say "Hey Jarvis", then "Roll two dice".

To skip the AI service, [add ways of asking](#add-a-way-of-asking) too.

**Check the values you are given.** The model can get them wrong. `whole_number()` refuses
anything but 1 to 5 here.

**What you return decides who words the reply:**

| Return | What happens | Good for |
|---|---|---|
| A sentence, like `"You rolled 4 and 2."` | The Pi speaks it as it is, which is faster | Most tools |
| Data, like `{"celsius": 21.5}` | The AI model words the answer | Facts you might ask about in different ways |

[Example tools for hardware you add](docs/hardware-tools.md) has five more, for relays,
LEDs, switches and sensors. **They are not in the program.**

## Check things

On the Pi, [stop the service](#now-that-it-is-a-service) first.

| Command | Checks |
|---|---|
| `python3 -m unittest discover tests` (on the Mac) | Program logic. It skips one test without the wake word packages |
| `voice/venv/bin/python voice/voice_loop.py --text "Flash the light twice"` (on the Pi) | Requests and tools, without audio |
| `python3 voice/check_button.py` (on the Pi) | Button and LED |
| `voice/venv/bin/python voice/voice_loop.py --wav FILE` (on the Pi) | Transcribing a 16 kHz mono file |
| `python3 voice/bench_whisper.py FILE` (on the Pi) | Speed of both Whisper models, in each window |

## Hardware and network notes

- **The microphones are very quiet.** Speech averages about -51 dB, so the program boosts
  recordings.
- **Don't compare recordings with a fixed volume.** The program judges the end of a request
  from the room's level and your voice.
- **The HAT has no volume control.** It only runs at 48 kHz, 32-bit stereo. The `plughw`
  device converts for us.
- **IPv6 may not work** on your network, even if it is advertised. So connections try IPv4
  first, for 3 seconds. The scripts download on the Mac for the same reason.

## License

[MIT](LICENSE). The packages that the scripts install have their own licenses:

- **RHVoice** comes from the "non-free" part of Debian. Its voices have differing terms.
- **Piper** (`piper-tts`) is GPL-3.0-or-later. That matters if you pass on a copy together
  with this program.
- **Each Piper voice** has its own terms too.
