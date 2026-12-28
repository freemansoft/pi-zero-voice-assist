# Making a slow voice assistant feel faster

The first version of my voice assistant took about 15 seconds to tell me what day it was. No human would use it. Now it takes 5 to 6 seconds, on the same Raspberry Pi.

I run the assistant on some of the cheapest Raspberry Pis, a Pi Zero 2 W and a Pi 3. It [turns speech into text on the Pi itself](LINK-TO-SPEECH-ARTICLE), which is slow on hardware like that, and I didn't want to spend money on anything faster.

![Stacked bar chart of the same question on a Pi Zero 2 W. The first version took 15.3 seconds: 1.0 waiting, 5.1 on speech-to-text, 5.8 on the AI service and 3.4 to start speaking. Now it takes about 5.5 seconds, with no AI service](images/first-morning.png)

Most of the savings came from skipping work that didn't need doing, and overlapping the work that did. For example, the Pi now answers that question by itself, so the second bar has no AI service. The rest came from a voice that suits a small board better.

## Find out where the time goes

Before you change anything, have your program log how long each step takes. Mine has four:

1. **Waiting** to be sure you've finished talking
2. **Speech-to-text,** with a model called Whisper, on the Pi
3. **Answer generation,** sometimes by an AI service
4. **Starting to speak** the response

It's easy to assume that speech-to-text is the whole problem. In my first version, it was a third of the wait.

## Work while you wait

The assistant can't know when you're done talking. All it can do is wait for some quiet, and that's a trade-off. With a short wait, you get your answer sooner, but it cuts you off if you pause. With a long wait, you can pause, but every answer comes later.

The way around that is to start converting before the wait is over. There are two numbers to tune:

- **After 0.4 seconds of quiet,** the Pi starts turning what it has into text, but keeps listening. On the Pi Zero 2 W, it waits 0.7 seconds.
- **After 2 seconds of quiet,** it decides that you're done, and uses that text. This was 1 second at first, and it cut me off.

If you pick up talking again while Whisper is still converting, that conversion is missing your last words. It's no use any more, and Whisper has to convert the whole request again when you next go quiet.

At first, I let Whisper finish the wasted conversion before it started the new one. A short pause could hold up the answer, so I waited 0.7 seconds to avoid setting it off too often. Now the program stops Whisper as soon as you carry on, and starts it again. That takes about half a second, while you're still talking. A wasted start costs very little, so it can start sooner. I haven't tried that on the Pi Zero 2 W, where memory is tight, so it still works the old way.

![Timeline of a request on a Pi 3, from when you stop talking. Without the early start, the reply begins after 7.5 seconds. With it, speech-to-text overlaps the 2 second wait, and the reply begins after 5.9 seconds](images/early-start.png)

The first version of this, at 0.7 seconds, saved 1.3 to 1.5 seconds on most short requests, on both of my Pis. Starting at 0.4 seconds took off another 0.3 when I tried it on the Pi 3. The best part is that the longer wait is now free. Speech-to-text takes over 3 seconds, so it's still busy when the 2 seconds are up. The assistant gives me more time to finish, and still answers sooner.

Pauses cost less now, too. I played the Pi 3 a request with a 1 second pause in it, and the text was ready 3.8 seconds after the last word. It used to take 5.3. That's only one recording, though.

The Pi also leaves the middle of a long pause out of the recording before Whisper gets it. I tested that on the Pi 3 with 40 requests that had pauses in them, spoken by computer voices. The slowest one went from 7.4 seconds to 5.7, and the usual time from 4.7 to 4.4.

Small noises were another problem. After I answered "Yes" to a question, faint sounds in the room kept starting the 2 seconds again, and I waited about 15 seconds for a reply. Now a sound has to last about a quarter of a second to count as more talking. I ran test recordings with a short noise about every second through both versions. The old one stopped listening 5 to 7 seconds after the last word, and the new one after about 2.

## Give Whisper less to process

Whisper doesn't look at how long your recording is. It always processes a fixed length of sound, called a window, and fills the unused part with silence. Normally that's 30 seconds. So "What time is it?" takes as long to convert as 30 seconds of talking.

You can set a shorter window, and that's the change I made. My first version used about 10 seconds for everything, because that's the longest request I allow. Now the window changes with every request.

That works because Whisper doesn't listen while you talk. The Pi makes a recording, and hands it to Whisper when you go quiet. By then it knows how long the recording is, so it can send the right window size along with it:

| You talked for | Window | Time to convert |
|---|---|---|
| Up to 4 s | 6.4 s | 3.7 to 4.0 s |
| 4 to 6 s | 7.7 s | 4.4 to 4.9 s |
| 6 to 10 s | 10.2 s | 5.9 s |

Most requests are under 4 seconds, so most of them now convert about 2 seconds sooner. The window needs some room to spare, though. When I put 5 to 6 seconds of talking in the 6.4 second window, Whisper got 42% of the words wrong. In the next size up, it got 1% wrong.

## Skip the trip

There's a whole class of requests that the Pi can handle locally, without any AI. It has a clock, so it knows the time and the date. It can run a timer, change its own volume, and turn its light on and off. Sending those to an AI service only adds a wait.

So the assistant checks each request against a list of phrases that it knows, such as "What time is it?" and "Set a timer for ten minutes". If one matches, the Pi answers by itself. That works when the internet is down, too.

Some requests go straight to the service that has the answer, such as the weather or Wikipedia. The rest go to the AI service, but I cut the number of trips. In the first version, the three slowest questions I tried each went there twice: once to pick a tool, such as the clock, and again to turn the result into a sentence. Now most tools hand back a finished sentence, and the Pi just reads it out.

## Don't wait for a slow answer

The program has a list of models to ask, in order. If one is overloaded, or I've reached its rate limit, the program asks the next one straight away. It also skips a model that's over its limit until the AI provider says it's ready again. This works with Gemini, and with Groq and other services that use OpenAI's API.

Being slow counts too. Gemini took anywhere from 0.5 to 6.6 seconds to answer similar short questions. So if there's no answer after 1 second, the program asks the next model as well, and uses whichever answers first. Groq is steadier, so it gets 3 seconds. Actions such as setting a timer only happen for the answer that gets used, so you don't end up with two timers.

The catch is that each extra request counts toward the free limit.

## Start talking sooner

You don't notice how long the Pi takes to make a whole reply. You notice how long it takes to make the first few words.

So it makes the reply in pieces, and starts playing the first one while it works on the next. The shorter the first piece, the sooner you hear something:

> A Raspberry Pi | has 40 GPIO pins | on its header.

![Bar chart of the time until the first sound on a Pi 3, for four replies. Splitting the first phrase cut it from 2.3 to 0.9 seconds, 2.0 to 0.9, 2.5 to 1.2, and 3.8 to 1.2](images/first-sound.png)

That's a voice called Piper, on my Pi 3. Splitting has to be done with some care, because each piece must be ready before the one before it ends. When it isn't, you hear a gap. I still get one now and then.

A lighter voice helps on a small board. Piper barely fit in the Pi Zero 2 W's memory, and was slow to start when it got pushed out. RHVoice sounds less natural, but doesn't have to stay in memory. [The other article](LINK-TO-SPEECH-ARTICLE) has the details.

## Show that it's working

This one is human engineering, not software engineering. Some of the wait won't go away, and a silent box that's thinking looks just like a silent box that didn't hear you. People need to know that something is happening, and it helps to give them a clue about how far along it is.

My device has a big arcade action button with an LED in it, so I use that:

| Light | What it tells you |
|---|---|
| On | It's listening, or speaking |
| Slow blinks | It heard you, and the Pi is working on it |
| Quick blinks | It's waiting for the AI service |

The clues have to be simple. An earlier version used one, two or three blinks for the different steps, and the AI service often answered before the three blinks were over. You can tell slow from quick at a glance, without counting.

People also need a way out. A tap on the button stops it at any point.

## What I left alone

There are quicker speech-to-text models. I started with a smaller Whisper, called `tiny`, and gave it up for `base`. Going back would save me more than a second on each request, but `tiny` makes more mistakes. Then I'd have to ask again, and nothing is slower than asking twice.

## Final thoughts

It still isn't fast. On my Pi 3, a question that goes to an AI service starts getting its answer about 6 seconds after I stop talking. Half of that is speech-to-text. Only a faster processor will fix that without more mistakes. I've since tried a Pi 400, where Whisper took 1.3 seconds instead of 3.1, and gave exactly the same text.

Everything else was worth doing first, and it was free. Log your steps, overlap the ones you can, skip the ones you don't need, and get the first word out early. Then buy a faster board, if you still want one.

The code is in [my GitHub repository](https://github.com/freemansoft/pi-zero-voice-assist), with [the timings](https://github.com/freemansoft/pi-zero-voice-assist#how-long-answers-take) and more about [the early start](https://github.com/freemansoft/pi-zero-voice-assist/blob/main/docs/speech-to-text.md#starting-early).
