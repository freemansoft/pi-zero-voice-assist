# Speech to text

[Back to the README](../README.md#speech-to-text)

The Pi turns your speech into text by itself. No recording leaves it. Whisper `base` does this,
unless you choose another model with `--stt`. This page compares the models, and shows what you can tune.

## Choose a model

| Option | Best for |
|---|---|
| `--stt whisper-base` (normal) | Most people. It made the fewest mistakes on short requests |
| `--stt whisper-tiny` | Speed, or leaving room for Piper on a 512 MB board |
| `--stt whisper-small` | [A trial](#a-bigger-whisper-model) on a Pi 400. It made fewer mistakes than `base`, but took 4 times as long |
| `--stt moonshine` | Speed, with more than 512 MB. It did worse with a real voice |

[Set up the service again](../README.md#start-at-boot) to change it. Give your other options too.

## Whisper

| Name | Whisper model | Fully right, near | Fully right, far | Time for 2 to 4 s of speech |
|---|---|---|---|---|
| `base` (normal) | `ggml-base.en-q5_1` | 79% | 70% | 3.7 s |
| `tiny` | `ggml-tiny.en-q5_1` | 62% | 58% | 2.5 s |

- **The test,** on 23 December 2026, was 25 requests in 8 computer voices. They were as
  quiet as the HAT hears people.
- **One wrong word** counts as a miss. The assistant still understands many of the rest.
- **`base`** needs about 40 MB more [memory](../README.md#memory).
- **`tiny`** sometimes gets stuck and repeats itself. [`base` can too](#when-whisper-gets-stuck).
- **We don't give Whisper a hint** of words to expect. That made `tiny` worse, and barely helped `base`.

### A phrase that it mishears

`base` often mishears "Wiggle your ears", such as "whether your ears". We tried these settings on 25
December 2026. One person said it 5 times to a Zero 2 W:

| Setting | Fully right | Time |
|---|---|---|
| As it is | 2 of 5 | 3.6 s |
| Up to 2 or 4 times louder | 1 of 5 | 3.6 s |
| The 10.2 s window | 1 of 5 | 5.8 s |
| A 5.1 s window | 2 of 5 | 3.0 s |
| More silence around it | 1 of 5 | 3.6 s |
| A hint with that phrase | 3 of 5 | 3.8 s |

"What time is it?" was right 3 of 3 times with every setting. So a quiet voice
isn't the cause. None of these helped enough to use.

### A bigger Whisper model

Whisper `small` is bigger than `base`, in spite of its name. We tested both on a Pi 400 on 27 December 2026,
with 100 quiet recordings of computer voices:

| Model | Fully right | Usual time | Peak memory |
|---|---|---|---|
| `base` | 73 | 1.3 s | 149 MB |
| `small` | 83 | 4.9 s | 336 MB |

- **We haven't scored it with a real voice.** The program uses `base` instead on 512 MB boards.
- **Pausing in a request can make it slower still.** The Pi may [start early](#starting-early), and can't stop until that ends.

The install script doesn't download it. Get
[`ggml-small.en-q5_1.bin`](https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en-q5_1.bin),
and copy it to `voice/models/` on the Pi. Then use `--stt whisper-small`.

## Moonshine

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
- **We tried Moonshine tiny** too. It took 0.9 s, but only got 66% right near and 53% far.
- **The code** is in `voice/moonshine.py`. It uses sherpa-onnx.

## From recording to window

This is for Whisper `base`. `tiny` always gets the 10.2 s window. Moonshine records in the same
way, but has no window.

```mermaid
flowchart TB
    start{"How did you start?"}
    quiet["Record until<br/>2 s of quiet,<br/>or for 10 s"]
    held["Record until<br/>you let go,<br/>or for 10 s"]
    none(["Stop: nothing<br/>to transcribe"])
    trim["Trim the quiet,<br/>leaving about 0.3 s"]
    length{"How long is<br/>the recording?"}
    small["6.4 s window"]
    middle["7.7 s window"]
    full["10.2 s window"]
    whisper(["Whisper"])
    start -->|"wake phrase, or a tap under 1 s"| quiet
    start -->|"just after its question"| quiet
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
| Say the wake phrase, pause, then ask | About 0.3 s before your request | After 2 s of quiet |
| Say the wake phrase and ask in one breath | With the phrase, which the assistant then removes from the text | After 2 s of quiet |
| Tap the button (under 1 s) | About 0.3 s before you speak, or at the press if you speak straight away | After 2 s of quiet |
| Answer its [question](../README.md#when-it-asks-you-something) | About 0.3 s before you speak | After 2 s of quiet |
| Hold the button (1 s or more) | When you press | About 0.2 s after you let go |
| Say nothing after the phrase, a tap or its question | | After 4 s, without using Whisper |
| Tap the button while it listens | | At once, without using Whisper |

Every recording stops at 10 seconds, even if you are still talking.

### Starting early

The assistant doesn't wait idly for that quiet. After about 0.7 s, it starts to turn what you have
said into text. The microphone keeps listening.

```mermaid
flowchart TB
    pause["About 0.7 s of quiet"]
    begin["Start on the text,<br/>and keep listening"]
    more{"Do you say<br/>more?"}
    use["Use the text"]
    again["Drop it, and start again<br/>with the whole recording"]
    pause --> begin
    begin --> more
    more -->|"no, for the full 2 s"| use
    more -->|"yes"| again
```

- **It doesn't cut you off.** The assistant still waits for the full 2 s of quiet.
- **It hears the same words.** It only uses the text if the recording is exactly the same.
- **A pause means starting again.** The assistant can't stop an early start. The next one begins when it ends,
  if you are still quiet.
- **Holding the button** has no wait, so nothing starts early.

We measured these on 25 December 2026, with Whisper `base` and a real voice. They are for
requests of up to 2.4 s, such as "What time is it?":

| | Zero 2 W | Pi 3 |
|---|---|---|
| Requests | 10 | 16 |
| Time to make the text | 3.6 to 4.2 s | 3.0 to 3.2 s |
| Of that, after the 2 s wait | 2.2 to 2.8 s | 1.5 to 1.9 s |
| Saved | 1.3 to 1.5 s | 1.3 to 1.5 s |

- **Two more on the Zero 2 W were slow.** They took 5.5 s and 8.8 s after the wait. In the slower one, Whisper
  got stuck on one letter.
- **Two requests with pauses** started again before the wait was over. The text came 2.9 s and 3.5 s after it.

The [log](../README.md#now-that-it-is-a-service) shows how well it works:

| Log | Means |
|---|---|
| "Early start: transcribed in 3.7 s" | How long the early text took |
| "Early start: transcribed", twice | You paused, and it started again before the wait was over |
| "Early start: not used" | You said more, so it started again after the wait |
| "Whisper got stuck, so trying again" | It [repeated itself](#when-whisper-gets-stuck) |
| "Carried on after a pause of 0.8 s" | How long you paused during a request |

If many pauses are a little longer than `EARLY`, raise it.

### Window sizes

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

### When Whisper gets stuck

Whisper can repeat one letter or word, such as "W W W W". The same recording does that every time. So the
program does this:

- **It limits the length** of the text to suit the recording, which wastes less time.
- **It tries once more,** with 0.3 s of silence at the start.
- **If that gets stuck too,** it counts as hearing nothing, and the Pi doesn't ask the AI service.

It takes many repeats to count, so "Stop, stop, stop" still works.

We tried this on a Pi 3, on 26 December 2026. We used 40 recordings of a real voice, from 8 feet away:

| Recordings | Before | Now |
|---|---|---|
| The one that got stuck | "W W W W", after 10.1 s | "Wiggly your ears", after 7.1 s |
| The other 39 | | The same text |

## What you can tune

Deploy and restart after a change. Times are in seconds.

| Setting | Now | Where | Does |
|---|---|---|---|
| `END_SILENCE` | 2.0 | `voice/listening.py` | How much quiet ends a request. Raise it if it cuts you off |
| `EARLY` | 0.72 | `voice/listening.py` | How much quiet starts the text early. Keep it above 0.32. Above 2 turns it off |
| `WAIT_FOR_SPEECH` | 4 | `voice/listening.py` | How long it waits for you to start |
| `MAX_ANSWERS` | 2 | `voice/voice_loop.py` | How many times in a row it listens after its own questions |
| `MAX_RECORD` | 10 | `voice/listening.py` | The longest request. Whisper's largest window has to be longer |
| `TAP` | 1.0 | `voice/listening.py` | A shorter press is a tap |
| `WINDOWS` | See above | `voice/voice_loop.py` | Which window each recording gets, in steps of 0.02 |
| `WHISPER_MODELS` | `base`, `tiny` | `voice/voice_loop.py` | The models. Add the file to `MODELS` in `scripts/install-downloads.sh` too |

`python3 voice/bench_whisper.py FILE` times the Whisper models on the Pi. Give it a recording, as a 16 kHz
mono WAV file.

## If something goes wrong

| Problem | Do this |
|---|---|
| You aren't sure what it heard | Say "What did you hear?" |
| It cuts you off when you pause | Hold the button while you speak, or raise `END_SILENCE` |
| It often mishears one phrase | Use other words, or [add a way of asking](../README.md#add-a-way-of-asking) |
| It repeats itself | Use `base`. `tiny` does this more often. It [tries again](#when-whisper-gets-stuck) by itself |
| Moonshine hears no words | Use Whisper |
