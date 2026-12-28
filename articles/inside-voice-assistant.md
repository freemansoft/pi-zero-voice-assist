# Inside a homemade voice assistant

This is how my Raspberry Pi voice assistant fits together. It has four main jobs: listen, turn speech into text, work out who should answer, and speak the reply. Each one is a separate part, so you can change one or add a feature without rewriting the rest.

There's no code here. If you want to add a feature, skip to [the table near the end](#where-a-new-feature-goes) to see which part to change.

## The whole picture

![Diagram: on the Raspberry Pi, listening leads to speech-to-text, then to request routing, then to tools and text-to-speech. Two parts are on the internet: an LLM, and services such as the weather](images/architecture.png)

The Pi does the heavy lifting. It listens, decides where each request goes, runs the tools, and calls services such as the weather directly. The LLM is the fallback, for requests that the Pi doesn't know how to handle.

A light in the button lets you track its progress. It stays on while the Pi listens or speaks, blinks slowly while the Pi works, and blinks quickly while it waits for the LLM.

## Waking up and activating

The Pi waits for a wake phrase, such as "Hey Jarvis", or a button press. A small detector on the Pi listens for the phrase, and that's all it knows. It doesn't understand anything else you say.

## Hearing you

The Pi records you until you go quiet for 2 seconds. Then a speech-to-text model on the Pi turns the recording into text. That's Whisper, or Parakeet on a Pi with more memory. From here on, everything works with text. No other part knows or cares that you spoke.

This separation makes it easy to run test scenarios without having to convert the test data to sound first.

Speech-to-text is usually the slowest step. I've written about [choosing the model](LINK-TO-SPEECH-ARTICLE) and [hiding the wait](LINK-TO-FASTER-ARTICLE).

## Request routing - who responds

This is the heart of it. Each request takes one of three routes:

1. **The Pi does it.** It checks your words against a list of phrases that it knows. "Set a timer for ten minutes" is one, so the Pi just does it.
2. **The Pi asks a service.** "Ask Wikipedia about Ada Lovelace" is also a phrase that it knows. The answer isn't on the Pi, but it knows where to get it.
3. **The Pi asks an LLM to figure it out.** Anything the Pi doesn't recognize goes to an LLM, such as Gemini or a model on Groq. It either answers, or picks a tool.

![Diagram of four requests. A timer stays on the Pi. A Wikipedia request goes from the Pi to Wikipedia. "Give me three flashes" goes to the LLM, which picks the light tool on the Pi. A question about the US goes to the LLM and straight back](images/routes.png)

The Pi goes first because it may be able to resolve the request without leaving the box. That's quicker and more private, and it doesn't use up an LLM's free limit. The list of phrases has to be written by hand, though, and people ask for things in ways you didn't think of. That's what the LLM is good at. "Give me three flashes" isn't on my list, but the LLM knows what I mean.

## Take action

A tool is one thing that the assistant can do: start a timer, turn on the light, get the weather, or post to a to-do list on Discord. Each has a name, a short description, and the values it needs, such as the number of seconds.

The important part is that **both the Pi and the LLM use the same tools.** When the Pi recognizes a phrase, it picks the tool itself. When it doesn't, the LLM reads the descriptions and says which tool to use. The LLM never touches the light or the timer. It asks, and the Pi does it.

So the Pi gets the last word, and it should use it. An LLM can ask for a timer of minus five minutes. Each tool checks what it's given, and refuses if it makes no sense.

Alexa is the odd one out, because it's audio only. The Alexa ecosystem takes requests as speech and answers with speech, so it isn't one of the tools. The Pi just acts as a pass-through. When you say "Ask Alexa to turn off the kitchen lights", it turns the request back into speech in its own voice, sends that to Amazon, and plays the answer.

## Answering

Most tools hand back a finished sentence, and the Pi reads it out. If a tool returns raw facts instead, the LLM gets them and writes the reply. Text-to-speech runs on the Pi too.

If the reply is a question, the Pi listens again without the wake phrase. That's how "Set a timer" turns into "How long should the timer be?" and then a timer.

## What leaves your house

| Part | What it gets |
|---|---|
| The LLM | The text of your request, and the last few with their answers if they were recent. Also what a tool said, if the LLM picked it. Never the Discord posts it reads to you |
| The weather service | The place you asked about |
| Wikipedia | The topic |
| Discord, if you set it up | The to-do, note or message, and the Pi's name |
| Alexa, if you set it up | Your request, in the Pi's voice |

None of them ever gets a recording of your voice. If the internet goes down, timers, the time, the volume and the light still work.

## Where a new feature goes

| You want | What to change |
|---|---|
| Another way to ask for something it already does | Add a phrase to the Pi's list |
| Something new that the Pi can do, such as switching on a fan | Add a tool. The LLM can use it straight away |
| Information from another service, such as a calendar | Add a tool that connects to it |
| A quicker answer from your new tool | Add phrases for it, so that it skips the LLM. The tool has to return a finished sentence |

I'd start with a tool and no phrases. You can try it by voice right away, and what people really say to it tells you which phrases are worth adding.

## Pick your own parts

These are the parts I chose, but the design doesn't depend on them.

| Part | What I've tried | Why you might change it |
|---|---|---|
| LLM | Gemini, Groq, a model on my Mac, or none at all | Cost, speed, or keeping requests in your house |
| Speech-to-text | Whisper, Moonshine and Parakeet | Your Pi's memory, and how well it understands you |
| Voice | Piper, RHVoice and Flite | Your Pi's memory, and how natural it sounds |

The sound board is currently the only piece that isn't swappable. The program is written for my [Google Voice HAT](LINK-TO-VOICE-HAT-ARTICLE), including its button and light, so using another board means changing the code.

## Final thoughts

None of these parts is a solution in itself, not even the LLM. What makes it work is that each one does a single job, and hands over something simple.

The code is in [my GitHub repository](https://github.com/freemansoft/pi-zero-voice-assist). It has [a more detailed diagram](https://github.com/freemansoft/pi-zero-voice-assist#how-it-fits-together), [every tool](https://github.com/freemansoft/pi-zero-voice-assist#tools), and the steps for [adding a tool](https://github.com/freemansoft/pi-zero-voice-assist#add-a-tool) or [a phrase](https://github.com/freemansoft/pi-zero-voice-assist#add-a-way-of-asking).
