# pi-zero-voice-assist

Voice assistant for a Raspberry Pi Zero 2 W with a Google AIY Voice HAT v1.

Say **"Hey Jarvis"**, wait for the button to light up, and ask. It notices when
you stop. Or hold the button while you speak. The Pi transcribes your speech with Whisper, sends the
text to Google's Gemini, and speaks the reply with Piper. Gemini can also use the
[tools](#tools) in `voice/tools.py`: the button LED, timers, device status and
the clock.

The LED is on while listening and breathes while working. Otherwise it is as you
last asked (on, off or slowly pulsing).

## Tools

Everything Gemini can do on the Pi. You don't need exact words; it picks the tool
from what you ask, and can use several for one request.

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
| `get_date_time` | Gets the local date, time and weekday | `wanted`: time, date, both, or other to work something out | "What time is it?", "What time is it in Tokyo?" |

Up to 10 timers can run at once. They are lost if the program restarts.

## How it fits together

Everything runs on the Pi except Gemini. The Mac is only needed to edit, build
and deploy.

```mermaid
flowchart TB
    subgraph mac["Mac: edit, build, deploy"]
        repo["This repository"]
        deploy["scripts/deploy.sh"]
        subgraph colima["Colima: arm64 Linux VM with Docker"]
            container["debian:trixie container<br/>git, cmake, g++<br/>builds whisper.cpp"]
        end
        repo -->|"scripts/build-whisper.sh"| container
        container -->|"whisper-server, whisper-cli,<br/>whisper-bench in build/pi"| deploy
        repo -->|"voice/*.py"| deploy
    end

    subgraph pi["sparky: Raspberry Pi Zero 2 W"]
        systemd["systemd<br/>voice.service"]
        subgraph python["voice_loop.py (one Python process)"]
            ears["listening.py, wake.py<br/>microphone, Hey Jarvis,<br/>end of speech"]
            loop["voice_loop.py<br/>boost, transcribe"]
            gem["gemini.py<br/>requests and history"]
            tools["tools.py<br/>LED, volume, timers, status"]
            speech["speech.py, volume.py<br/>Piper voice, or Flite"]
        end
        whisper["whisper-server<br/>tiny.en-q5_1 model<br/>127.0.0.1:8178"]
        alsa["arecord / aplay"]
        subgraph hat["Google AIY Voice HAT v1"]
            button["Button<br/>GPIO 23"]
            led["LED<br/>GPIO 25"]
            audio["Microphones and speaker<br/>I2S"]
        end
    end

    subgraph google["Google"]
        api["Gemini API<br/>gemini-3.5-flash-lite"]
    end

    deploy -->|"rsync over SSH"| python
    systemd -->|"starts at boot"| loop
    loop -->|"starts, sends WAV"| whisper
    loop -->|"reply"| speech
    speech -->|"aplay"| alsa
    alsa -->|"arecord"| ears
    alsa <--> audio
    button --> ears
    ears -->|"your request"| loop
    loop -->|"text"| gem
    gem -->|"runs"| tools
    tools --> led
    gem <-->|"HTTPS: text and tool calls,<br/>never audio"| api
```

### What happens when you say "Flash the light three times"

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Whisper as whisper-server
    participant Gem as gemini.py
    participant API as Gemini API
    participant Tools as tools.py
    participant LED as LED (GPIO 25)

    You->>Voice: "Hey Jarvis", or hold the button
    Voice->>LED: on (listening)
    You->>Voice: Speak, then stop or release
    Voice->>LED: quick breathing (working)
    Voice->>Voice: boost() the quiet recording
    Voice->>Whisper: POST /inference (WAV)
    Whisper-->>Voice: "Flash the light three times."
    Voice->>Gem: destination(text)
    Gem->>API: POST generateContent: text, history,<br/>instructions, 10 tool descriptions
    API-->>Gem: functionCall flash_led, times = 3
    Gem->>Tools: call("flash_led", {"times": 3})
    Tools->>Tools: whole_number(3, 1 to 10)
    Tools->>LED: Light.flash(3): off, then blink 3 times
    Tools-->>Gem: "I flashed the light 3 times."
    Note over Gem,API: This sentence can be spoken as it is,<br/>so no second request is needed
    Gem-->>Voice: "I flashed the light 3 times."
    Voice->>LED: back to how you left it
    Voice->>You: Piper and aplay speak the reply
```

Sent to Gemini, shortened. The key travels in the `x-goog-api-key` header:

```json
{
  "systemInstruction": {"parts": [{"text": "You are Sparky, a voice assistant..."}]},
  "contents": [{"role": "user", "parts": [{"text": "Flash the light three times."}]}],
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

| Question | Whisper | Gemini | Piper | Total | Round trips to Gemini | Tool calls | Backups |
|---|---|---|---|---|---|---|---|
| Turn the light on. | 2.8 s | 0.8 s | 0.9 s | **4.6 s** | 1 | `set_led` | 0 |
| What time is it? | 2.6 s | 0.9 s | 1.3 s | **4.7 s** | 1 | `get_date_time` | 0 |
| What day is today? | 4.0 s | 1.0 s | 0.9 s | **5.9 s** | 1 | `get_date_time` | 0 |
| How many states are there in the US? | 2.8 s | 1.9 s | 1.5 s | **6.1 s** | 1 | None | 1 |
| What is the volume? | 2.6 s | 2.2 s | 1.3 s | **6.2 s** | 1 | `get_volume` | 2 |
| What time is it in Tokyo? | 2.6 s | 2.0 s | 2.0 s | **6.6 s** | 2 | `get_date_time` | 1 |
| How much disk space is on this device? | 2.8 s | 1.8 s | 2.3 s | **6.8 s** | 1 | `get_device_status` | 1 |
| Turn the light off, and tell me the capital of France. | 3.0 s | 2.7 s | 1.3 s | **7.0 s** | 2 | `set_led` | 2 |
| What is the status of this device? | 2.8 s | 1.9 s | 3.6 s | **8.4 s** | 1 | `get_device_status` | 1 |

Each was timed once, with a computer voice, so expect a second or two either way.
Backups are not extra round trips; see [below](#when-google-is-slow).

What keeps it down:

- **One round trip where possible.** `tools.py` words the time, date, device status,
  volume and timers itself. These took two trips before.
- **Backup requests** when Google is slow.
- **Speaking early.** The first sentence is split at a comma if it is long, and Piper
  is warmed up while waiting for Gemini, because Whisper pushes it out of memory.

### A lookup: "What day is today?"

One round trip. Gemini only picks the tool; the Pi words the answer.

```mermaid
sequenceDiagram
    actor You
    participant Voice as voice_loop.py
    participant Whisper as whisper-server
    participant Gem as gemini.py
    participant API as Gemini API
    participant Tools as tools.py
    participant Speech as speech.py

    You->>Voice: "What day is today?"
    Note over Voice: 1 s of quiet: you have finished
    Voice->>Whisper: WAV
    Whisper-->>Voice: text (2.6 to 4 s)
    Voice->>Speech: warm_up() in the background
    Voice->>Gem: text
    Gem->>API: 1st trip: text, history, tool descriptions
    API-->>Gem: functionCall get_date_time, wanted = date (about 1 s)
    Gem->>Tools: call("get_date_time", {"wanted": "date"})
    Tools-->>Gem: "Today is Wednesday, December 23."
    Note over Gem: A sentence, and nothing else was asked:<br/>no second trip
    Gem-->>Voice: the sentence
    Voice->>Speech: speak()
    Speech->>You: "Today is Wednesday," (after 0.9 s)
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
    Voice->>You: Piper speaks (after 2.0 s)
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
    Gem->>You: Piper speaks (after 1.3 s)
```

### When Google is slow

Google took from 0.5 to 6.6 s for similar short questions, at random. So if there is
no answer after 1 second, and again after 2, `first_answer()` sends the same request
again and uses whichever answer comes first.

```mermaid
sequenceDiagram
    participant Gem as gemini.py
    participant API as Gemini API

    Gem->>API: request
    Note over Gem,API: 1 s, no answer
    Gem->>API: 1st backup, the same request
    API-->>Gem: answer to the backup (0.6 s later)
    Note over Gem: Used after 1.6 s in all
    API-->>Gem: answer to the first request (after 6 s): ignored
```

Tools only run for the answer that is used, so nothing happens twice. The cost is up
to three requests per round trip, which count towards the free tier's limits. If
Google refuses one for that reason, no more backups are sent. Set `BACKUP_AFTER_S`
to `()` in `voice/gemini.py` to turn them off.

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

4. Install the wake word detector and the Piper voice on the Pi. Without them,
   only the button works, and Flite speaks:

   ```bash
   scripts/install-packages.sh
   ```

5. Download the Whisper model on the Pi:

   ```bash
   ssh zap@sparky "curl -fL -o voice/models/ggml-tiny.en-q5_1.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.en-q5_1.bin"
   ```

6. Create a Gemini key in [AI Studio](https://aistudio.google.com/apikey) and
   save it on the Pi. Leave billing off to stay on the free tier:

   ```bash
   ssh -t zap@sparky 'read -rsp "Gemini key: " k && mkdir -p ~/.config/voice && (umask 077; printf %s "$k" > ~/.config/voice/gemini.key) && echo " saved"'
   ```

On the free tier, Google may use what you say to improve its products, and people
may review it. Audio never leaves the Pi; only the transcribed text is sent.

## Run

```bash
ssh -t zap@sparky "voice/venv/bin/python voice/voice_loop.py"
```

Add `--no-wake-word` to listen only while the button is held, or `--flite` for the
simpler voice, which needs far less memory.

Requests are limited to 10 seconds. The microphone is on all the time for the wake
phrase, but that audio is only checked in memory on the Pi and is never saved.

## Tune the wake word

| Problem | Change |
|---|---|
| Wakes up by mistake | Raise `CUTOFF` in `voice/wake.py`, for example to 0.8 |
| Doesn't hear you | Lower `CUTOFF`; test distances with `voice/venv/bin/python voice/wake_trial.py` (on the Pi) |
| Cuts you off when you pause | Raise `END_SILENCE` in `voice/listening.py` |

It ignores the wake phrase while it is thinking or speaking.

## Start at boot

Install it as a service, once:

```bash
ssh -t zap@sparky "sudo bash voice/install-service.sh"
```

It says "Ready." when it can listen, and restarts itself after a crash.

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

The model is `gemini-3.5-flash-lite`. Set `GEMINI_MODEL` to use another. Use
`--destination echo` to run without a network.

## Voices

The program speaks with Piper's `en_US-lessac-low`, one phrase at a time, and falls
back to Flite if Piper fails. These voices were tried on the Pi Zero 2 W, on
23 December 2026. All of them run on the Pi, without the cloud.

| Voice | Sounds like | File | Peak memory | Load | Short reply | Long reply |
|---|---|---|---|---|---|---|
| Flite `slt` (fallback) | US woman, mechanical | Built in | 15 MB | None | 0.7 to 1.0 s | 0.7 s |
| Piper `en_US-lessac-low` (in use) | US woman | 63 MB | 194 MB | 7.1 s | 0.9 s | 2.8 s |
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

- **Kitten** normally needs PyTorch and spaCy to work out pronunciation, which are
  far too big here. These figures use Piper's eSpeak instead, so its pronunciation
  may be worse than it should be.
- **Silero** has no English voice that runs without PyTorch, a 468 MB download.

### Fitting Piper into memory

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

In `voice/tools.py`, write a method on `Tools` and describe it in `DECLARATIONS`
under the same name. Check the arguments, because a language model chooses them.
Return a sentence if it can be spoken as it is, which saves a round trip, or a
`dict` of data if Gemini should put it into words.

## Sample tools

These are not in the program. Copy the ones you want into `voice/tools.py`, then
run `scripts/deploy.sh` and restart the service.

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

### Set up the parts

At the top of `tools.py`:

```python
from gpiozero import MCP3008, PWMLED, Button, OutputDevice
from smbus2 import SMBus
```

At the end of `Tools.__init__`, only for the parts you have:

```python
self.relay = OutputDevice(17)          # driver header 1
self.lamp = PWMLED(12)                 # servo header 4
self.door = Button(24, pull_up=True)   # servo header 5: switch between pin and ground
self.knob = MCP3008(channel=0)         # SPI analogue converter
```

In `DECLARATIONS`:

```python
{"name": "set_relay", "description": "Turn the fan on or off.",
 "parameters": {"type": "object", "required": ["on"],
                "properties": {"on": {"type": "boolean"}}}},
{"name": "set_lamp", "description": "Set the lamp's brightness.",
 "parameters": {"type": "object", "required": ["percent"],
                "properties": {"percent": {"type": "integer",
                                           "description": "0 is off, 100 is full"}}}},
{"name": "get_door", "description": "Find out if the door is open or closed."},
{"name": "get_room_temperature", "description": "Get the room temperature from the sensor."},
{"name": "get_knob", "description": "Get the position of the knob, in percent."},
```

The rest go inside `class Tools`.

### Digital output: a relay

```python
def set_relay(self, on):
    if not isinstance(on, bool):
        raise ValueError("on must be true or false")
    self.relay.value = on
    return f"The fan is {'on' if on else 'off'}."
```

### PWM: a dimmable LED

```python
def set_lamp(self, percent):
    percent = whole_number(percent, "percent", 0, 100)
    self.lamp.value = percent / 100
    return f"The lamp is at {percent} percent." if percent else "The lamp is off."
```

### Digital input: a door switch

```python
def get_door(self):
    return {"door": "closed" if self.door.is_pressed else "open"}
```

### I2C: a temperature sensor

For a TMP102 or LM75 at its usual address, 0x48. Needs I2C turned on.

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

```python
def get_knob(self):
    return {"percent": round(self.knob.value * 100)}
```

## Add a destination

Add an entry to `DESTINATIONS` in `voice/destinations.py`, and run with
`--destination NAME`.

## Check things

| Command | Checks |
|---|---|
| `python3 -m unittest discover tests` | Program logic, on the Mac |
| `voice/venv/bin/python voice/voice_loop.py --text "Flash the light twice"` (on the Pi) | Gemini and tools, without audio |
| `python3 voice/check_button.py` (on the Pi) | Button and LED |
| `voice/venv/bin/python voice/voice_loop.py --wav FILE` (on the Pi) | Transcribing a file, without the button |
| `python3 voice/bench_whisper.py FILE` (on the Pi) | Speed of three Whisper setups; also needs `ggml-tiny.en.bin` |

## Voice HAT notes

- The microphones are very quiet (speech averages about -51 dB), so recordings
  are boosted in software. Do not compare them with a fixed volume: the end of a
  request is judged between the room's level and that of your "Hey Jarvis".
- The HAT has no hardware volume control and only runs at 48 kHz, 32-bit stereo.
  The `plughw` device converts for us.
- Button: GPIO 23. LED: GPIO 25.

## Network note

Connections try IPv4 first with a 3 second limit. On this network IPv6 is
advertised but does not work, and Python would otherwise stall for minutes.

## License

[MIT](LICENSE). The packages that `scripts/install-packages.sh` downloads have their
own licenses. Piper (`piper-tts`) is GPL-3.0-or-later, which matters if you pass on a
copy of this program together with it. Each Piper voice also has its own terms.
