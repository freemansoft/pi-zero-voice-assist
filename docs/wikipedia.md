# Wikipedia

[Back to the README](../README.md#tools)

The assistant can read you the start of a [Wikipedia](https://en.wikipedia.org) article. It needs no
key and no set-up.

**Many look-ups need no AI service.** If you name a topic, the Pi asks Wikipedia itself and reads the
answer. The AI service only gets questions, and topics with no article that fits.

## What you can say

| Say | What happens |
|---|---|
| "Ask Wikipedia about Ada Lovelace" | It reads the first sentence or two |
| "Ask Wikipedia for information about Tokyo" | The same |
| "What does Wikipedia say about black holes?" | The same |
| "Ask Wikipedia about Mercury" | It has several meanings, so the assistant names up to three and [asks which one](#choose-from-several-articles) |
| "Ask Wikipedia about Mercury planet" | It reads about the planet |
| "How do I look something up on Wikipedia?" | It explains how |
| "Ask Wikipedia how tall the Eiffel Tower is" | The AI service reads the article's introduction and answers |

**A name is quickest,** because the Pi handles it alone.
[This page has every wording](local-requests.md#wikipedia).

### Choose from several articles

"Ask Wikipedia about Mercury" gets "Which one: Mercury planet, Freddie Mercury, or Mercury element?" The light comes on, so
just answer:

| Say | What happens |
|---|---|
| "The planet" or "Freddie" | It reads that article |
| "The first one", "Number two" or "The last one" | The same |
| "No", "Neither" or "Never mind" | It says nothing more |
| Something else, such as "The singer" | The AI service gets your answer, and the question |

- **The Pi matches your answer itself.** Small mishearings are fine, such as "Freddy".
- **You have a minute.** After the light goes off, say the wake phrase first.

## What is sent

- **To Wikipedia:** the topic, and the public address of this project. Wikipedia asks
  programs to say what they are.
- **To the AI service:** nothing, if the Pi finds the article. Otherwise, your words go, and
  perhaps the introduction of the article. An answer that the Pi can't match goes with its question.

## How it works

```mermaid
sequenceDiagram
    actor You
    participant Local as local.py
    participant Wiki as wikipedia.py
    participant Web as Wikipedia
    participant Gem as AI service
    You->>Local: "Ask Wikipedia about Ada Lovelace"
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
        Wiki-->>Local: a question, with up to three articles
        Local->>You: The Pi asks which one
        You->>Local: "The planet"
        Note over Local: chosen() finds the one you meant,<br/>and the Pi looks it up as above
    else Wikipedia doesn't answer
        Wiki-->>Local: a sentence that says so
        Local->>You: The Pi speaks it
    else No article fits, perhaps from a mishearing
        Local->>Gem: your request
        Gem-->>You: an answer, perhaps after another look-up
    end
```

- **The name has to be close.** A misheard name shouldn't get you a different article.
- **It leaves out parts in brackets,** such as dates and how to say a name.
- **If Wikipedia says that its search is too busy,** the Pi tries once more after half a second. We looked up
  "New York" 20 times on 28 December 2026. Three were too busy at first, and one still was the second time.
- **If the AI service can't find it either,** the Pi tells it to say so. Anything it adds is from memory,
  so it can be wrong.
- **Without an AI service,** the assistant says that it couldn't find the topic.

## Where the code is

| File | Does |
|---|---|
| `voice/wikipedia.py` | Finds the article and shortens its start |
| `voice/commands.py` | Has the wordings |

**For another language,** change `HOST`, such as to `de.wikipedia.org`. We haven't tested this, and
the voices speak English.

## If something goes wrong

| Problem | Do this |
|---|---|
| "I couldn't find … on Wikipedia" | Say "What did you hear?" to check for a mishearing |
| "I can't reach Wikipedia right now" | Ask again, because its search may be too busy. If that fails, check the Pi's network. The [log](../README.md#now-that-it-is-a-service) has the reason |
| It says something is from memory | Don't rely on it. Ask again with the exact name |
| It reads about the wrong thing | Add a word, such as "Mercury planet" |

## Terms

Wikipedia's text has a [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.en) license.
When the Pi reads an article, it says "From Wikipedia" first. An AI service may not. The log has the address of each article it reads.

Wikipedia allowed 200 requests a minute in December 2026. A program that gives no contact
gets 10.
