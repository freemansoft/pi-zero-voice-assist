# Working on this project

## Docs

- **Every integration has its own page in `docs/`.** An integration talks to a
  service outside the Pi. Discord, the weather and Gemini are examples.
- **Each AI service has its own page too.** Gemini has `docs/gemini.md`, and OpenAI-style
  services have `docs/openai.md`. `docs/destinations.md` only says how to choose.
- **The README only gets a short comment or a few examples.** It links to that page.
- **A change to the program includes its docs,** in the same commit.

An integration's page has these sections, where they apply:

- What to say
- What is sent, and where
- How it works, with a diagram
- Where the code is
- If something goes wrong
- How to set it up. This goes last, because people only use it once

### Sentences

These apply to every page, and to the text in tables:

- **At most 20 words** in a sentence.
- **At most 3 clauses** in a sentence, so that a longer one doesn't run on.
- **Active voice.** Write "The Pi sends the text", not "The text is sent". Say "we" for tests that we made.
  Headings, and states such as "is connected", can stay as they are.
- **Only state measured** timings and results. Say what we haven't tested.
- **No machine names,** such as sparky. Write "the assistant" or "the Pi". Commands and examples
  of hostnames can have them.

| After changing | Update |
|---|---|
| `voice/commands.py` | Run `python3 scripts/list_requests.py`, which writes `docs/local-requests.md` |
| A tool in `voice/tools.py` | The Tools table in the README |
| An option of `voice_loop.py` | Options in the README, and `scripts/install-service.sh` |
| A memory limit, in `voice/memory.py` | The table in the README's Memory section, and the copy in `scripts/install-system.sh` |
| What is sent, or where | "What stays on the Pi" in the README, and the integration's page |

## Tests

```bash
python3 -m unittest discover tests
```

They need no Pi. `tests/test_docs.py` fails if:

- A link is broken.
- An integration has no page.
- The README lacks a tool or an option.
- A description has a machine name, outside quotes and code.
- A sentence has more than 20 words. It can't count clauses or find the passive voice, so check those yourself.

## Code

- **Only the standard library,** plus the packages in `scripts/install-downloads.sh`.
- **Each AI service has its own file,** such as `voice/gemini.py`. All that is particular to it
  goes there. `voice/assistant.py` has what they share, and knows no service's format.
- **Connect with `Connection` in `voice/net.py`.** The docs test uses that to find integrations.
- **Only `voice/memory.py` defines the memory limits.** Use its `small()` and `large()`. In the docs, write
  "1 GB or more" or "2 GB or more", and link to the README's Memory section.
- **Never print or commit** a key, token or webhook address. This repository is public.
