# pi-zero-voice-assist

A voice assistant for a Raspberry Pi Zero 2 W or Pi 3. It uses a Google AIY Voice HAT v1.

1. Say **"Hey Jarvis"**, or **tap the button**.
2. Wait for the button to light up, then ask. It notices when you stop.

You can also **hold the button** while you speak, which suits a noisy room.
A press of under a second counts as a tap.

**To stop the assistant,** tap the button while it is listening, thinking or speaking. Tap again to
ask something else.

The Pi turns your speech into text with Whisper or Parakeet. It answers
[simple requests](#what-stays-on-the-pi) itself. An AI service answers the rest, from the text
only. It is Google's [Gemini](docs/gemini.md), or an [OpenAI-style service](docs/openai.md).

| Button light | Means |
|---|---|
| On | Listening, or speaking. A tap stops it |
| Slow blinks | Working, on the Pi |
| Quick blinks | **Waiting for the AI service**, so the Pi has sent the text of your request |
| Off, or as you last asked | Idle |

**If it asks you something, just answer.** You don't need the wake phrase. See
[When it asks you something](#when-it-asks-you-something).

If you left the light on, it goes off for a moment before listening.

You can [control this light too](docs/local-requests.md#button-light). The assistant takes it over during each request.

**Contents:** [Tools](#tools) · [What stays on the Pi](#what-stays-on-the-pi) ·
[How it fits together](#how-it-fits-together) · [Set up](#set-up) · [Run](#run) ·
[Start at boot](#start-at-boot) · [Wake phrase](#wake-phrase) ·
[Speech to text](#speech-to-text) · [Text to speech](#text-to-speech) ·
[Memory, and 1 GB boards](#memory) · [Speed](#how-long-answers-take) ·
[Post to Discord](#post-to-discord) · [Reminders](#reminders) · [Add a tool](#add-a-tool) · [Check things](#check-things)

**More detail:** [How requests are answered](docs/how-requests-are-answered.md) ·
[Speech to text](docs/speech-to-text.md) · [Text to speech](docs/text-to-speech.md) ·
[Hardware you add: pins, ears and example tools](docs/hardware-tools.md) ·
[Gemini](docs/gemini.md) · [OpenAI-style services](docs/openai.md) ·
[Destinations](docs/destinations.md) · [Alexa](docs/alexa.md) ·
[Weather](docs/weather.md) · [Wikipedia](docs/wikipedia.md) · [Discord](docs/setup-discord.md) ·
[Self-test](docs/self-test.md) ·
[What you can say without an AI service](docs/local-requests.md) ·
[3D-printed head with moving ears](case/adabot/README.md)

## Tools

A tool is one thing that the Pi can do. You don't need exact words. The AI service works out what you mean if the Pi can't.

| Tool | Does | Arguments | Say, for example |
|---|---|---|---|
| `set_led` | Turns the button light on or off, and leaves it that way | `on`: true or false | "Turn the light on" |
| `flash_led` | Flashes the button light sharply | `times`: 1 to 10 | "Flash the light three times" |
| `pulse_led` | Fades the button light up and down | `times`: 1 to 5, or none to keep going. Turning the light on or off stops it<br>`breathe`: true for a slower fade | "Pulse the light", "Make the light breathe" |
| `wiggle_ears` | Wiggles its ears, if it has [two servos](docs/hardware-tools.md#moving-ears) and 1 GB of memory or more | None | "Wiggle your ears" |
| `set_volume` | Changes how loud it speaks, and remembers it | `percent`: 10 to 100 (40 is normal)<br>or `change`: up or down, by 15 | "Turn the volume up" |
| `get_volume` | Says how loud it is set to speak | None | "What's the volume?" |
| `set_timer` | Starts a timer, announced aloud when it ends | `seconds`: 1 to 86400 (a day)<br>`label`: optional name | "Set a pasta timer for ten minutes" |
| `set_reminder` | [Reminds you](#reminders), or adds a to-do | `text`: what to do<br>`seconds`: from now, or `when`: a date | "Remind me in 20 minutes to check the oven" |
| `cancel_timers` | Cancels every running timer and timed reminder | None | "Cancel my timers" |
| `list_timers` | Says which timers and timed reminders are running, and the time left | None | "How long is left on the timer?" |
| `get_device_status` | Gets the processor temperature, free memory, free storage and uptime | `about`: temperature, memory, storage, uptime or all | "How hot are you?" |
| `get_setup` | Says which speech model, voice, AI models and wake phrase it uses, and what else is set up. Also says how long your last request took | `about`: speech_to_text, voice, ai_model, wake_phrase, timing or all | "What voice are you using?", "What is your setup?" |
| `run_self_test` | [Checks each service](docs/self-test.md) that is set up, and says which it can reach | None | "Run a self-test" |
| `get_weather` | Gets the weather now, or the forecast up to a week ahead | `when`: now, today, tomorrow, a weekday or week<br>`place`: a town, or none for your home | "Will it rain tomorrow?", "What's the weather in Paris?" |
| `set_home` | Remembers where you live, for the weather | `place`: a town, with its state or country | "Set my home to Portland, Maine" |
| `look_up_topic` | Reads the start of a [Wikipedia](docs/wikipedia.md) article | `topic`: a person, place or thing | "Ask Wikipedia about Ada Lovelace" |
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
| Ears | "Wiggle your ears" | Nothing |
| Volume | "Louder", "Set the volume to 50" | Nothing |
| Timers | "Set a pasta timer for ten minutes", "How much time is left?" | Nothing |
| Time and date | "What time is it?", "What day is today?" | Nothing |
| Device status | "How hot are you?", "What is your status?" | Nothing |
| Its own setup | "What is your setup?", "What speech model are you using?", "How long did that take?" | Nothing |
| [Self-test](docs/self-test.md) | "Run a self-test" | A check of each service, with nothing you said |
| What it heard | "What did you hear?", "Say that again" | Nothing |
| [Changing your mind](#never-mind) | "Never mind", "Cancel that" | Nothing |
| Weather and home | "Will it rain tomorrow?", "Ask the weather for tomorrow", "Set my home to Portland, Maine" | The place, to Open-Meteo |
| Wikipedia | "Ask Wikipedia about Ada Lovelace" | The topic, to Wikipedia |
| Timed reminders | "Remind me in 20 minutes to check the oven" | Nothing |
| Notes and to-dos | "Add milk to my list", "Take a note. The plumber comes Tuesday" | The item and the Pi's hostname, to Discord |
| Reading them back | "What's on my list?", "Ask Discord for my last note" | A request, to Discord |
| [Alexa](docs/alexa.md), if you set it up | "Ask Alexa to turn off the kitchen lights" | The request, in the Pi's own voice, to Amazon |
| **Anything else** | "What time is it in Tokyo?", "Why is the sky blue?" | **The text, to the AI service** |

- **Your voice** never leaves the Pi, only text. Alexa gets speech that the Pi makes from the text.
- **The text goes to one AI service,** the one that you [chose](docs/destinations.md).
- **The microphone** is always on for the wake phrase, but the Pi never saves that audio.
- **After it asks you something,** it treats what it hears next as your answer.
  If Alexa asked, your answer goes to Amazon.
- **The log** stays on the Pi. It includes the text of your requests.
- **With Gemini,** Google may use text from the free tier to improve its products. People may review it.
- **Two simple requests** work together: "Turn the light on and set the volume to 50".
- **Follow-ups** work too, such as "And tomorrow?" after the weather.
- **The AI service doesn't know** about requests that the Pi handled. If it can't use your answer
  to its own question, it sends that question too.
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
[Alexa](docs/alexa.md) works too, if you already have an Alexa Voice Service product. Most people don't.
See its [requirements](docs/alexa.md#requirements) and [limitations](docs/alexa.md#limitations).
It needs a Pi with 1 GB of memory or more. Requests that name it go to Amazon.

### Check what it heard

Use this to tell a mishearing from a poor answer:

| Ask | What happens |
|---|---|
| "What did you hear?" or "What did I last say?" | It says your last request back, and what handled it |
| "Say that again" or "What did you say?" | It repeats its last answer, without doing anything again |
| "Do it again" | It repeats the last action, such as flashing the light |

It only remembers the last request, and forgets it at a restart. The
[log](#now-that-it-is-a-service) has older ones. This doesn't work with
`--no-local`.

### When it asks you something

Some replies end with a question, such as "How long should the timer be?" The light then comes on
again, and you can answer without the wake phrase.

- **To say nothing,** wait about 4 seconds. The light goes off.
- **To end it sooner,** tap the button, or say "Never mind".
- **It listens at most twice in a row.** After that, it needs the wake phrase or a tap. So a
  television can't keep it talking.
- **You can choose from a list too,** such as [Wikipedia](docs/wikipedia.md#choose-from-several-articles) articles.
- **The AI service remembers its question** for 5 minutes, so you can also answer later.

### Never mind

If you wake the assistant by mistake, say "Never mind" or "Cancel that". The light stops blinking,
and the assistant says nothing. "Forget it" and "Stop" work too.

- **It works halfway through:** "Set a timer for, never mind." There has to be a short pause.
- **It doesn't undo anything.** To stop a timer, say "Cancel my timers".
- **Saying nothing** works too. The assistant gives up after 4 seconds.
- **A tap of the button** cancels at any time. If the assistant is still listening, it ignores what you said.
- **Once the assistant is thinking or speaking,** it can't hear you, so tap the button. It may already
  have done what you asked.
- **If you cut off a reminder** in its first moments, the assistant says it once more.
- **The Pi handles this itself,** so it doesn't work with `--no-local`. The button still does.

### Ask about its setup

The answers come from the running program, so they match your options.

| Ask | It says |
|---|---|
| "How are you set up?" | A summary, and what else you can ask |
| "Tell me about your speech model" or "How big is your window?" | The speech to text model and its size. Then the [windows](docs/speech-to-text.md#from-recording-to-window), and the longest request |
| "What voice are you using?" | The speaking program and voice |
| "What AI model are you using?" | The models it asks, in order |
| "What is your wake word?" | The phrase to say |
| "How long did that take?" | The length and window of the request before. Then the wait for the text, the answer and the voice |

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
5. Run `scripts/deploy-program.sh --restart zap@sparky`.

Use [`--no-local`](docs/destinations.md#skip-the-pi) to send everything to the AI service instead.

## How it fits together

### Answering a request

Everything is on the Pi except the four shaded boxes. You don't need the Mac, unless your AI
model runs on it.

```mermaid
flowchart TB
    you(["You: button and microphones"])
    ears["Listen<br/>listening.py, wake.py"]
    whisper["Speech to text<br/>Whisper or Parakeet"]
    local{"Simple request?<br/>local.py, commands.py"}
    gem["Ask the AI service<br/>assistant.py, with gemini.py<br/>or openai_style.py"]
    api["Gemini, or an<br/>OpenAI-style service"]
    alexa["Ask Alexa, if set up<br/>ask_alexa.py, alexa.py"]
    amazon["Amazon's Alexa"]
    tools["Do it<br/>tools.py, weather.py,<br/>wikipedia.py"]
    discord["Discord"]
    lookups["Open-Meteo<br/>and Wikipedia"]
    speech["Text to speech<br/>speech.py"]
    out(["Speaker"])
    things(["Button light,<br/>and ears"])
    you -->|"a press or the wake phrase, then your voice"| ears
    ears -->|"recording"| whisper
    whisper -->|"text"| local
    whisper -->|"text that names Alexa"| alexa
    alexa <-->|"speech and<br/>answer"| amazon
    speech <-->|"request as speech,<br/>and Alexa's answer"| alexa
    local -->|"no: text"| gem
    gem -->|"text, never audio"| api
    api -->|"answer or tool to use"| gem
    local -->|"yes: tool to use"| tools
    gem -->|"tool to use"| tools
    gem -->|"answer"| speech
    tools <-->|"items to post,<br/>posts to read"| discord
    tools <-->|"place or topic,<br/>forecast or article"| lookups
    tools -->|"result in words"| speech
    tools -->|"turn on, flash<br/>or wiggle"| things
    speech -->|"the reply"| out
    out -.->|"after a question,<br/>it listens again"| ears
    classDef cloud fill:#fde7c8,stroke:#b86e00,color:#000
    class api,discord,lookups,amazon cloud
```

The diagram leaves out a few things:

- **`voice_loop.py`** runs every step except Whisper, which is a separate program.
  [Parakeet](docs/speech-to-text.md#parakeet) and [Moonshine](docs/speech-to-text.md#moonshine) run inside it.
- **Some results** go back to the AI service, which puts them into words.
- **Discord** only plays a part if you [set it up](docs/setup-discord.md). It has
  [its own diagrams](docs/setup-discord.md#how-it-works).

[How requests are answered](docs/how-requests-are-answered.md) follows five requests step
by step.

### Building and deploying

You only need the Mac to edit, build and deploy.

Keys and logins go straight to the Pi. They are never in this repository.

```mermaid
flowchart TB
    subgraph web["Downloads"]
        github["GitHub<br/>whisper.cpp source"]
        files["PyPI, Hugging Face and GitHub<br/>Python packages, speech models,<br/>Piper voice"]
        debian["Debian<br/>apt packages and<br/>container image"]
    end
    accounts["Your accounts, all optional<br/>AI service, Discord, Alexa"]
    subgraph mac["Mac"]
        repo["This repository"]
        subgraph colima["Colima (Docker, arm64)"]
            container["debian:trixie container<br/>git, cmake, g++"]
        end
        build["build/pi<br/>whisper-server, whisper-cli,<br/>whisper-bench"]
        deploy["scripts/deploy-program.sh"]
        packages["scripts/install-downloads.sh"]
        connect["setup-gemini.sh or<br/>setup-openai.sh,<br/>setup-discord.sh,<br/>setup-discord-reading.sh,<br/>setup-alexa.sh"]
    end
    subgraph pi["The Pi"]
        setup["install-system.sh<br/>apt packages, sound card,<br/>servo pins with 1 GB"]
        service["install-service.sh"]
        folder["~/voice<br/>programs, binaries, models<br/>and Python environment"]
        logins["~/.config/voice<br/>keys and logins"]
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
    accounts -->|"key, address or IDs,<br/>which you type in"| connect
    connect -->|"over SSH, once for each"| logins
    logins -->|"read by"| running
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

Run the scripts in this order:

| Step | Script | What it does | How often |
|---|---|---|---|
| 1 | `prepare-pi.sh` | Copies your SSH key, runs `install-system.sh` on the Pi, and reboots | Once for each Pi |
| 2 | `install-downloads.sh` | Installs the speech models, the voice and the Python packages | Once for each Pi |
| 3 | `build-whisper.sh` | Builds whisper.cpp on the Mac | Once, for all your Pis |
| 4 | `deploy-program.sh` | Copies whisper.cpp and the program to the Pi | For each Pi, after every change |
| 5 | `setup-….sh` | Connects a service, such as Gemini or Discord | Once for each service you want |
| 6 | `install-service.sh` | Starts the assistant at boot | Once for each Pi, and to change its options |

Run these on the Mac, from this folder. Use your Pi's user and
name in place of `zap@sparky`. Scripts that change a Pi stop without it.

1. Prepare the Pi. This copies your SSH key and installs system packages from apt. It turns on the HAT
   and reboots:

   ```bash
   scripts/prepare-pi.sh zap@sparky
   ```

   It warns you if it can't find the Voice HAT, and carries on.

2. Install the wake word detector, and the [speech models and voice that suit the Pi's memory](#memory), once:

   ```bash
   scripts/install-downloads.sh zap@sparky
   ```

   To use [another speech model](docs/speech-to-text.md#install-another-model), add its name.

3. Build whisper.cpp for the Pi. Skip this if you built it for another Pi. Set `DOCKER_CONTEXT` if you
   have several Docker engines:

   ```bash
   scripts/build-whisper.sh
   ```

4. Copy the program to the Pi. Repeat this after each change:

   ```bash
   scripts/deploy-program.sh zap@sparky
   ```

5. Connect the services you want. They are all optional. For Gemini:

   ```bash
   scripts/setup-gemini.sh zap@sparky
   ```

   Run the others in the same way:

   | Script | Connects | You need |
   |---|---|---|
   | `scripts/setup-gemini.sh` | [Gemini](docs/gemini.md) | A key |
   | `scripts/setup-openai.sh` | An [OpenAI-style service](docs/openai.md) | Its address and model names, and perhaps a key |
   | `scripts/setup-discord.sh` | [Discord](docs/setup-discord.md), to post items | A webhook address |
   | `scripts/setup-discord-reading.sh` | Discord, to read items aloud | A bot. Run `setup-discord.sh` first |
   | `scripts/setup-alexa.sh` | [Alexa](docs/alexa.md) | An Alexa Voice Service product, and 1 GB of memory or more |

   You can set up both AI services, and choose one in the next step.

6. Start the assistant at boot. It asks which AI service to use:

   ```bash
   ssh -t zap@sparky "sudo bash voice/install-service.sh"
   ```

   [Start at boot](#start-at-boot) has its options. To try the assistant first, [run it by hand](#run).

<details>
<summary>Step 1 by hand</summary>

`ssh-copy-id` asks for the Pi's password:

```bash
ssh-copy-id zap@sparky
```

Install the system packages and turn on the HAT. Then turn off the default audio, and reboot. On a Pi with 1 GB
or more, this also sets up [two servo headers](docs/hardware-tools.md#servos-and-hardware-pwm):

```bash
scp scripts/install-system.sh zap@sparky: && ssh -t zap@sparky "sudo bash install-system.sh && sudo reboot"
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
| `--tts piper`, `rhvoice` or `flite` | Speaks with that [voice](#text-to-speech). Otherwise, [memory](#memory) decides |
| `--stt whisper` | Turns [speech into text](#speech-to-text) with Whisper. Otherwise, [memory](#memory) decides |
| `--stt whisper-base` or `whisper-tiny` | The same, accurately or quickly |
| `--stt whisper-small` | The same, more accurately but [much more slowly](docs/speech-to-text.md#a-bigger-whisper-model). This is a trial |
| `--stt moonshine` | Uses [Moonshine](docs/speech-to-text.md#moonshine) instead. It needs a Pi with 1 GB or more |
| `--stt parakeet` | Uses [Parakeet](docs/speech-to-text.md#parakeet) instead. It needs a Pi with 2 GB or more, and is the default there |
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
**It doesn't keep your other options,** so give all the ones you want. It shows the old and new ones.

It restarts itself after a crash. It gives up after 5 failed starts in 5 minutes.

### Now that it is a service

**After you change the program,** copy it and restart the service. This clears any timers:

```bash
scripts/deploy-program.sh --restart zap@sparky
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

The clips are computer voices, made as quiet as the HAT hears people. A person tried
"Hey Jarvis" from up to across the room. It heard 14 of 15 tries. We use "Okay Nabu" too, but
didn't count its misses.

**Say "Okay NAH-boo",** not "Hey Nabu", which it hears far less. "OK Jarvis" used to wake `nabu`
too, so it is stricter since that test. It still hears as many normal clips. It heard 18 of 22
very quiet ones, down from 20.

**"Hey Mycroft" is stricter too,** since it woke by mistake four times in seven minutes. We then played it
62 minutes of quiet talk by computer voices. It woke 3 times instead of 18, and still heard all 63 clips of the
phrase. A person has only tried the new setting a few times. "Hey Jarvis" made no mistakes in the same talk.

[Set up the service again](#start-at-boot) with `--wake-phrase NAME` to change it. Any
other phrase needs a new microWakeWord model, trained on a computer.

| Problem | Change |
|---|---|
| Wakes up by mistake | Raise `cutoff` in `voice/phrases.py`, up to about 0.95. A higher one can miss you more often |
| Doesn't hear you | Lower `cutoff`; test distances with `voice/venv/bin/python voice/wake_trial.py --wake-phrase NAME` (on the Pi, with the service stopped) |
| Cuts you off when you pause | Hold the button while you speak. Or raise `END_SILENCE` in `voice/listening.py` |
| Cuts you off when you speak quietly | Look for "Stopped after" in the [log](#now-that-it-is-a-service). Its two levels are close if this is why |

It ignores the phrase while it is thinking or speaking.

## Speech to text

Whisper or Parakeet runs on the Pi, so no recording leaves it. [Memory](#memory) decides which one:

- **Less than 2 GB:** Whisper `base`.
- **2 GB or more:** [Parakeet](docs/speech-to-text.md#parakeet). On a Pi 400, it got 85 of 100 test recordings right, and Whisper `base` got 73.

Choose one yourself with `--stt`. We tested these on a Zero 2 W:

| Option | Fully right, near | Time for a short request |
|---|---|---|
| `whisper-base` | 79% | 3.7 s |
| `whisper-tiny` | 62% | 2.5 s |
| `moonshine`, on a Pi with 1 GB or more | 73% | 1.3 to 2.0 s |

The Pi 400 test used other recordings, so don't compare its numbers with this table.
With a real voice, Moonshine did worse. [Speech to text](docs/speech-to-text.md) has the tests
and the settings to tune. It also shows how a recording starts and ends.

## Text to speech

[Memory](#memory) decides which voice speaks:

- **512 MB:** RHVoice, which needs about 20 MB a phrase. The install skips Piper.
- **1 GB or more:** Piper. It sounds more natural, but needs about 200 MB.

Choose one yourself with `--tts`. [Text to speech](docs/text-to-speech.md) compares 18 voices,
and explains how to change to another.

## Memory

The program looks at the memory that Linux reports, and chooses:

| Pi's memory | Such as | Speech to text | Voice | [Alexa](docs/alexa.md) and [ears](docs/hardware-tools.md#moving-ears) |
|---|---|---|---|---|
| 512 MB | Pi Zero 2 W | Whisper `base` | RHVoice | No |
| 1 GB | Pi 3 | Whisper `base` | Piper | Yes, if set up |
| 2 GB or more | Pi 400 | Parakeet | Piper | Yes, if set up |

- **There are two limits,** 512 MB and 1.5 GB. The Pi has to report more than that to Linux. They are in
  `voice/memory.py`.
- **They are below 1 GB and 2 GB,** because Linux always reports less than a Pi has.
- **Only memory counts,** not the processor.
- **The install uses the same limits.** It only downloads what the Pi will use, and Whisper `base` as a backup.
- **`--stt` and `--tts` override this.** You may have to [install](docs/speech-to-text.md#install-another-model) what
  you choose. Moonshine needs 1 GB or more, and Parakeet needs 2 GB or more.
- **With `--tts piper` on a 512 MB Pi,** Whisper uses `tiny`, if you installed it.

### On the Pi Zero 2 W, with 512 MB

Linux reports 415 MB. Its swap is compressed memory, not space on the card, so it adds
little. We measured these, except the first:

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
| `tiny` and Piper | **Just.** See [Fitting Piper into memory](docs/text-to-speech.md#fitting-piper-into-memory) |
| `base` and Piper | **We don't advise it,** and haven't measured it. Expect slow replies |

### With 1 GB

This covers a 1 GB Raspberry Pi, or another board with 1 GB. **`base` and Piper work well on
a Pi 3 Model B.** We measured these on one, on 24 December 2026:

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

### With 2 GB or more

Parakeet and Piper run together. On a Pi 400 with 4 GB, we measured about 1.2 GB in use on 28 December 2026.
We haven't tried a Pi with 2 GB.

- **Whisper `small`** fits too, but [it took 4.9 s where Parakeet took 1.6 s](docs/speech-to-text.md#parakeet).
- **If Parakeet can't load,** the Pi uses Whisper `base`. It doesn't do that if you chose `--stt parakeet`.

### On another board, or without the Voice HAT

We haven't tried this. These parts assume a Pi and the HAT:

| What | Where | Change |
|---|---|---|
| HAT | `scripts/install-system.sh` | Run it with `--packages-only`. Otherwise it turns off the Pi's own sound |
| Sound device | `AUDIO_DEVICE` in `voice/listening.py` | Use the name from `arecord -L`, and keep `plughw:`. It serves the microphone and speaker. Two devices need a change to `voice/speech.py` |
| Microphone level | `GAIN` in `voice/wake.py` | Lower it from 20 for a louder microphone |
| Button and light | `BUTTON_PIN` and `LED_PIN` in `voice/voice_loop.py` | The program needs both to start. Only a Pi can use gpiozero. Other boards need new code in `main()` and `Light` |
| Processor | `scripts/build-whisper.sh` | The build runs on any 64-bit Pi. For Intel or AMD, change `--platform` and remove the ARM settings. Change `PLATFORMS` in `scripts/install-downloads.sh` too |
| System | `scripts/build-whisper.sh`, `scripts/install-downloads.sh` | They assume 64-bit Debian trixie and Python 3.13 |
| RHVoice | `scripts/install-system.sh` | It needs Debian's "non-free" packages, which Raspberry Pi OS turns on |

`check_button.py` and `wake_trial.py` in `scripts/` have their own copies of the pins.
`wake_trial.py` has its own sound device too.

## How long answers take

These run from the end of the recording to the first sound of the reply. Noticing that you
have stopped adds 2 seconds. We measured them on 23 December 2026.

**Three things have changed since:**

- Whisper `base` adds about 1 second to most requests. We haven't timed Parakeet in this way.
- The Pi now answers simple requests itself. That saves the time in the Gemini column.
- Transcribing now [starts early](docs/speech-to-text.md#starting-early), before the wait is over. That saves 1.3 to 1.5 seconds on most short requests.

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

- **We timed each question** once, with `gemini-3.5-flash-lite`, a computer voice and Piper.
  Expect a second or two either way.
- **We timed RHVoice** later, on similar replies, and worked out its totals from that.
- **Backups** are extra models asked at the same time, not extra round trips.

What keeps it quick:

- **Transcribing starts early,** while the assistant waits to be sure that you have finished.
- **No round trip** for simple requests, and one for most others.
- **It asks another model** when one is busy, or slow. With Gemini, slow means over 1 second. For other cloud services, it is 3.
- **Speech starts early,** because the program splits a long first sentence at a comma. With Piper, it [splits the first phrase again](docs/text-to-speech.md#2-it-makes-long-sentences-in-pieces).
- **Piper works ahead,** making the next phrase while one plays. The program splits long phrases so that
  it keeps up. On a Pi 3, it takes 0.7 s to make each second of speech. [Gaps](docs/text-to-speech.md#gaps-in-the-speech) still happen.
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
| "Remind me on April 10 to file my taxes" | The assistant can't do dates yet, and says so. It asks if you want a to-do instead, so say "Yes" |
| "Remind me to call Mom at 5 PM" | The AI service works out how long that is. It has to be within 24 hours |

- **A restart loses timed reminders,** like timers.
- **"How much time is left?"** lists them, and "Cancel my timers" cancels them too.
- **"Set a reminder to …"** works the same way as "Remind me to …".

## Add a tool

A tool is something the AI model can ask the Pi to do. It has two parts with the same name, both
in `voice/tools.py`. For example, to roll dice:

1. **Describe it.** Add this to the `DECLARATIONS` list, before the closing `]`. The
   model reads it to [choose the tool and its values](docs/how-requests-are-answered.md#how-the-ai-service-chooses-a-tool-and-its-values).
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
4. **Copy it to the Pi and restart** with `scripts/deploy-program.sh --restart zap@sparky`.
5. **Try it.** Say "Hey Jarvis", then "Roll two dice".

To skip the AI service, [add ways of asking](#add-a-way-of-asking) too.

**Check the values that the model gives you.** It can get them wrong. `whole_number()` refuses
anything but 1 to 5 here.

**What you return decides who words the reply:**

| Return | What happens | Good for |
|---|---|---|
| A sentence, like `"You rolled 4 and 2."` | The Pi speaks it as it is, which is faster | Most tools |
| Data, like `{"celsius": 21.5}` | The AI model words the answer | Facts you might ask about in different ways |

[Hardware you add](docs/hardware-tools.md) has five more, for relays,
LEDs, switches and sensors. **They are not in the program.**

## Check things

On the Pi, [stop the service](#now-that-it-is-a-service) first.

| Command | Checks |
|---|---|
| `python3 -m unittest discover tests` (on the Mac) | Program logic. It skips one test without the wake word packages |
| `voice/venv/bin/python voice/voice_loop.py --text "Flash the light twice"` (on the Pi) | Requests and tools, without audio |
| `python3 voice/check_button.py` (on the Pi) | Button and LED |
| `python3 voice/check_ears.py both` (on the Pi) | [The servos for the ears](docs/hardware-tools.md#check-the-ears), and the voltage |
| `voice/venv/bin/python voice/voice_loop.py --wav FILE` (on the Pi) | Transcribing a 16 kHz mono file |
| `python3 voice/bench_whisper.py FILE` (on the Pi) | Speed of both Whisper models, in each window |

## Hardware and network notes

- **The microphones are very quiet.** Speech averages about -51 dB, so the program boosts
  recordings.
- **Don't compare recordings with a fixed volume.** The program judges the end of a request
  from the room's level and your voice.
- **The HAT has no volume control.** It only runs at 48 kHz, 32-bit stereo. The `plughw`
  device converts for us.
- **IPv6 may not work** on your network, even if your router advertises it. So connections try IPv4
  first, for 3 seconds. The scripts download on the Mac for the same reason.

## License

[MIT](LICENSE), except [the 3D-printed head](case/adabot/README.md#license), which is CC BY 4.0. The
packages that the scripts install have their own licenses:

- **RHVoice** comes from the "non-free" part of Debian. Its voices have differing terms.
- **Piper** (`piper-tts`) is GPL-3.0-or-later. That matters if you pass on a copy together
  with this program.
- **Each Piper voice** has its own terms too.
