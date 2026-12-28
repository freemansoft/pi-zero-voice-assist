# Text to speech

[Back to the README](../README.md#text-to-speech)

The Pi makes the assistant's speech by itself. None of the voices uses the cloud.

[Memory](../README.md#memory) decides which voice speaks. The install skips Piper on a 512 MB board:

- **512 MB:** RHVoice `slt`, which needs about 20 MB a phrase.
- **1 GB or more:** Piper `en_US-lessac-low`. It sounds more natural, but needs about
  200 MB.

If Piper fails, RHVoice speaks. If that fails, Flite does.

## Change the voice

- **RHVoice:** set `RHVOICE_VOICE` in `voice/speech.py` to `clb`, `bdl` or `alan`.
  `RHVOICE_LOUDNESS` evens out how loud they are. Then deploy and restart.
- **Piper, RHVoice or Flite:** [set up the service again](../README.md#start-at-boot) with
  `--tts piper`, `--tts rhvoice` or `--tts flite`.
- **Another Piper voice:** set `VOICE` and `VOICE_URL` in `scripts/install-downloads.sh`.
  Set `PIPER_VOICE` in `voice/speech.py` too.

## Compare the voices

We tried these on the Pi Zero 2 W, on 23 December 2026.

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

## Fitting Piper into memory

This only matters if Piper speaks on a 512 MB board. We worked it out on the Pi Zero 2 W
**with Whisper `tiny`**. `--tts piper` chooses `tiny` there by itself.

The install skips both on a 512 MB board. To add them, run this on the Mac:

```bash
scripts/install-downloads.sh zap@sparky piper tiny
```


About 195 MB was free before loading a voice. Piper needs nearly all of that at its
peak. `voice/speech.py` does two things about it.

### 1. It uses the voice straight from its file

`load_piper()` changes how the program holds the 60 MB of weights. Weights are the
numbers that make up the model.

- *Before:* Piper's own loader copied the weights into memory. When memory ran short, Linux
  moved the copy to swap and back.
- *Now:* Linux maps the file into memory. When memory is short, it drops those parts. It
  reads them from the card again later.

Mapping needs ONNX Runtime's own format. So the first start converts the `.onnx` file to
`.ort`. That takes about 20 seconds, once, and another 60 MB on the card.

The program then loads the voice with these settings:

| Setting | Does |
|---|---|
| `use_memory_mapped_ort_model` | Maps the file instead of reading it all in |
| `use_ort_model_bytes_for_initializers` | Uses the weights where they are, without copying them |
| `disable_prepacking` | Stops ONNX Runtime making a second copy, rearranged for speed |

We measured these on the Pi, with Piper alone. The [table above](#compare-the-voices) is from
another test:

| | Copied | Mapped |
|---|---|---|
| Memory that Linux can only free by swapping | 123 MB | 65 MB |
| Memory that Linux can simply drop | 34 MB | 95 MB |
| Peak | 197 MB | 199 MB |
| Short reply, long reply | 1.3 s, 3.4 s | 1.4 s, 3.6 s |

The peak is the same, but Linux can free about 60 MB at once when Whisper needs room.

### 2. It makes long sentences in pieces

It splits them at commas, or before words such as "and". Speech starts sooner, and
needs less memory at once.

The first phrase matters most, because you hear nothing until it is ready. So the program also
splits a long one before words such as "has":

> A Raspberry Pi | has 40 GPIO pins | on its header.

- **Each part must be ready in time.** If it wouldn't be, the program splits later, or not at all.
- **It counts speech sounds,** not letters. "1889" is short to write, but long to say.
- **It doesn't split RHVoice's phrases** like this.

We measured these on a Pi 3, on 25 December 2026, without playing the sound:

| Reply | Started after | Now |
|---|---|---|
| "A Raspberry Pi has 40 GPIO pins on its header." | 2.3 s | 0.9 s |
| "There are 50 states in the United States of America." | 2.0 s | 0.9 s |
| The Eiffel Tower's age and height, in 13 words | 2.5 s | 1.2 s |
| The pins of old and new models, in 14 words | 3.8 s | 1.2 s |

The longest silence that this added between two parts was 0.15 s.

#### Gaps in the speech

In real use, a Pi 3 had longer gaps in 2 of 21 replies. The speaker ran out of sound for at least 1.2 s and
1.6 s. Both replies were questions that began with "Do you want". We don't know the cause yet. The
[log](../README.md#now-that-it-is-a-service) says "underrun" when this happens.

### The result

These are with both changes, and everything loaded:

| | Before | After |
|---|---|---|
| Free memory | 99 MB | 178 to 201 MB |
| Swapped during a long reply | 251 MB | 4 MB |
| Long reply starts after | 8.1 s | 2.9 s |
