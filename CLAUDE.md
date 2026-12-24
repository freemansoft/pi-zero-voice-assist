# Working on this project

## Docs

- **Every integration has its own page in `docs/`.** An integration is anything that talks to
  a service outside the Pi, such as Discord, the weather or Gemini.
- **Each AI service has its own page too.** Gemini has `docs/gemini.md`. An OpenAI-style
  connector gets one when it is added. `docs/destinations.md` only says how to choose.
- **The README only gets a short comment or a few examples,** and a link to that page.
- **A change to the program includes its docs,** in the same commit.

An integration's page has, where they apply: how to set it up, what to say, what is sent and
where, a diagram of how it works, "Where the code is", and "If something goes wrong".

Keep sentences under about 15 words, with no more than two clauses. Only state timings and
results that were measured, and say what is untested.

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

They need no Pi. `tests/test_docs.py` fails if a link is broken, an integration has no page,
or a tool or option is missing from the README.

## Code

- **Only the standard library,** plus the packages in `scripts/install-packages.sh`.
- **Connect with `Connection` in `voice/net.py`.** The docs test uses that to find integrations.
- **Never print or commit** a key, token or webhook address. This repository is public.
