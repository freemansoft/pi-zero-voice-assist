# Fitting Piper into memory

[Back to the README](../README.md)

This only matters if Piper speaks on a 512 MB board. It was worked out on the Pi Zero 2 W
**with Whisper `tiny`**. `--tts piper` chooses `tiny` there by itself.

About 195 MB was free before a voice was loaded. Piper needs nearly all of that at its
peak. `voice/speech.py` does two things about it.

## 1. It uses the voice straight from its file

This is in `load_piper()`. It changes how the 60 MB of weights are held. Weights are the
numbers that make up the model.

- *Before:* Piper's own loader copied the weights into memory. When memory ran short, Linux
  moved the copy to swap and back.
- *Now:* Linux maps the file into memory. When memory is short, it drops those parts. It
  reads them from the card again later.

Mapping needs ONNX Runtime's own format. So the first start converts the `.onnx` file to
`.ort`. That takes about 20 seconds, once, and another 60 MB on the card.

The voice is then loaded with these settings:

| Setting | Does |
|---|---|
| `use_memory_mapped_ort_model` | Maps the file instead of reading it all in |
| `use_ort_model_bytes_for_initializers` | Uses the weights where they are, without copying them |
| `disable_prepacking` | Stops ONNX Runtime making a second copy, rearranged for speed |

These were measured on the Pi, with Piper alone. The [README's figures](../README.md#voices) are from
another test:

| | Copied | Mapped |
|---|---|---|
| Memory that can only be freed by swapping | 123 MB | 65 MB |
| Memory that can simply be dropped | 34 MB | 95 MB |
| Peak | 197 MB | 199 MB |
| Short reply, long reply | 1.3 s, 3.4 s | 1.4 s, 3.6 s |

The peak is the same. But about 60 MB can be given up at once when Whisper needs room.

## 2. It makes long sentences in pieces

It splits them at commas, or before words such as "and". Speech starts sooner, and less memory is needed at once.

## The result

These are with both changes, and everything loaded:

| | Before | After |
|---|---|---|
| Free memory | 99 MB | 178 to 201 MB |
| Swapped during a long reply | 251 MB | 4 MB |
| Long reply starts after | 8.1 s | 2.9 s |
