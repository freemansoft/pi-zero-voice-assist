# Speech to text

[Back to the README](../README.md#speech-to-text)

The Pi turns your speech into text by itself. No recording leaves it. Whisper `base` does this,
unless you choose another model with `--stt`. This page compares the models, and shows what you can tune.

## Choose a model

| Option | Best for |
|---|---|
| `--stt whisper-base` (normal) | Most people. It made the fewest mistakes on short requests |
| `--stt whisper-tiny` | Speed, or leaving room for Piper on a 512 MB board |
| `--stt moonshine` | Speed, with more than 512 MB. It did worse with a real voice |

[Set up the service again](../README.md#start-at-boot) to change it. Give your other options too.

## Whisper

| Name | Whisper model | Fully right, near | Fully right, far | Time for 2 to 4 s of speech |
|---|---|---|---|---|
| `base` (normal) | `ggml-base.en-q5_1` | 79% | 70% | 3.7 s |
| `tiny` | `ggml-tiny.en-q5_1` | 62% | 58% | 2.5 s |

- **The test,** on 23 December 2026, was 25 requests in 8 computer voices. They were as
  quiet as the HAT hears people.
- **One wrong word** counts as a miss. Many of the rest are still understood.
- **`base`** needs about 40 MB more [memory](../README.md#memory).
- **`tiny`** sometimes gets stuck and repeats itself.
- **A hint** of words to expect is not used. It made `tiny` worse, and barely helped `base`.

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
- **Moonshine tiny** was tried too. It took 0.9 s, but only got 66% right near and 53% far.
- **The code** is in `voice/moonshine.py`. It uses sherpa-onnx.

## From recording to window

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

## What you can tune

Deploy and restart after a change. Times are in seconds.

| Setting | Now | Where | Does |
|---|---|---|---|
| `END_SILENCE` | 1.0 | `voice/listening.py` | How much quiet ends a request. Raise it if you are cut off |
| `SHORT_END_SILENCE` | 2.0 | `voice/listening.py` | The same, when you have said little |
| `SHORT_REQUEST` | 1.5 | `voice/listening.py` | How much speech counts as little |
| `WAIT_FOR_SPEECH` | 4 | `voice/listening.py` | How long it waits for you to start |
| `MAX_RECORD` | 10 | `voice/listening.py` | The longest request. Whisper's largest window has to be longer |
| `TAP` | 1.0 | `voice/listening.py` | A shorter press is a tap |
| `WINDOWS` | See above | `voice/voice_loop.py` | Which window each recording gets, in steps of 0.02 |
| `WHISPER_MODELS` | `base`, `tiny` | `voice/voice_loop.py` | The models. Add the file to `MODELS` in `scripts/install-packages.sh` too |

`python3 voice/bench_whisper.py FILE` times the Whisper models on the Pi. Give it a recording, as a 16 kHz
mono WAV file.

## If something goes wrong

| Problem | Do this |
|---|---|
| You aren't sure what it heard | Say "What did you hear?" |
| It cuts you off when you pause | Hold the button while you speak, or raise `END_SILENCE` |
| It repeats itself | Use `base`, because `tiny` does this sometimes |
| Moonshine hears no words | Use Whisper |
