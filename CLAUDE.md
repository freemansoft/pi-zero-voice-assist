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
- How to set it up. This goes last, because it is only used once

### Sentences

These apply to every page, and to the text in tables:

- **At most 15 words** in a sentence.
- **At most 3 clauses** in a sentence.
- **Only state measured** timings and results. Say what is untested.
- **No machine names,** such as sparky. Write "the assistant" or "the Pi". Commands and examples
  of hostnames can have them.

| After changing | Update |
|---|---|
| `voice/commands.py` | Run `python3 scripts/list_requests.py`, which writes `docs/local-requests.md` |
| A tool in `voice/tools.py` | The Tools table in the README |
| An option of `voice_loop.py` | Options in the README, and `scripts/install-service.sh` |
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
- A sentence has more than 15 words. It can't count clauses, so check those yourself.

## Code

- **Only the standard library,** plus the packages in `scripts/install-packages.sh`.
- **Each AI service has its own file,** such as `voice/gemini.py`. All that is particular to it
  goes there. `voice/assistant.py` has what they share, and knows no service's format.
- **Connect with `Connection` in `voice/net.py`.** The docs test uses that to find integrations.
- **Never print or commit** a key, token or webhook address. This repository is public.
