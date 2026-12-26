# Wikipedia

[Back to the README](../README.md#tools)

The assistant can read you the start of a [Wikipedia](https://en.wikipedia.org) article. It needs no
key and no set-up.

**Many look-ups need no AI service.** If you name a topic, the Pi asks Wikipedia itself and reads the
answer. The AI service only gets questions, and topics with no article that fits.

## What you can say

| Say | What happens |
|---|---|
| "Look up Ada Lovelace" | It reads the first sentence or two |
| "Look up information about Tokyo" | The same |
| "What does Wikipedia say about black holes?" | The same |
| "Look up Mercury" | It has several meanings, so the assistant names up to three. Say the wake phrase, then "Look up" and one of them |
| "Look up Mercury planet" | It reads about the planet |
| "How do I look something up on Wikipedia?" | It explains how |
| "Look up how tall the Eiffel Tower is" | The AI service reads the article's introduction and answers |

**A name is quickest,** because the Pi handles it alone.
[This page has every wording](local-requests.md#wikipedia).

## What is sent

- **To Wikipedia:** the topic, and the public address of this project. Wikipedia asks
  programs to say what they are.
- **To the AI service:** nothing, if the Pi finds the article. Otherwise, your words go, and
  perhaps the introduction of the article.

## How it works

```mermaid
sequenceDiagram
    actor You
    participant Local as local.py
    participant Wiki as wikipedia.py
    participant Web as Wikipedia
    participant Gem as AI service
    You->>Local: "Look up Ada Lovelace"
    Local->>Wiki: look_up("Ada Lovelace")
    Wiki->>Web: search for the topic
    Web-->>Wiki: up to 8 articles
    opt No article has that exact name, or its text is missing
        Wiki->>Web: ask for one article by name
        Web-->>Wiki: the article, if there is one
    end
    alt An article has a name like the topic
        Wiki-->>Local: its first sentence or two
        Local->>You: The Pi speaks them
    else The name has several meanings
        Wiki-->>Local: up to three articles to choose from
        Local->>You: The Pi speaks them
    else Wikipedia can't be reached
        Wiki-->>Local: a sentence that says so
        Local->>You: The Pi speaks it
    else No article fits, perhaps from a mishearing
        Local->>Gem: your request
        Gem-->>You: an answer, perhaps after another look-up
    end
```

- **The name has to be close.** A misheard name shouldn't get you a different article.
- **Parts in brackets** are left out, such as dates and how to say a name.
- **If the AI service can't find it either,** it is told to say so. Anything it adds is from memory,
  so it can be wrong.
- **Without an AI service,** the assistant says that it couldn't find the topic.

## Where the code is

| File | Does |
|---|---|
| `voice/wikipedia.py` | Finds the article and shortens its start |
| `voice/commands.py` | Has the wordings |

**For another language,** change `HOST`, such as to `de.wikipedia.org`. This is untested, and
the voices speak English.

## If something goes wrong

| Problem | Do this |
|---|---|
| "I couldn't find … on Wikipedia" | Say "What did you hear?" to check for a mishearing |
| "I can't reach Wikipedia right now" | Check the Pi's network. The [log](../README.md#now-that-it-is-a-service) has the reason |
| It says something is from memory | Don't rely on it. Ask again with the exact name |
| It reads about the wrong thing | Add a word, such as "Mercury planet" |

## Terms

Wikipedia's text is licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.en).
When the Pi reads an article, it says "From Wikipedia" first. An AI service may not. The log has the address of each article it reads.

Wikipedia allowed 200 requests a minute in December 2026. A program that gives no contact
gets 10.
