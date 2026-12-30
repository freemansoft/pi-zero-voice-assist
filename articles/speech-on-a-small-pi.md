# Choosing speech recognition and voices to fit your Raspberry Pi

The best speech-to-text and text-to-speech for a Raspberry Pi depend on how much memory it has and how fast its processor is. Two of the cheapest are a Pi Zero 2 W, with 512 MB, and a Pi 3, with 1 GB. Both can do all of the speech processing locally, if we pick the right software for each.

My [voice assistant](https://github.com/freemansoft/pi-zero-voice-assist) checks the memory when it starts, and picks its speech-to-text and text-to-speech to match. I tried several speech-to-text models and 18 voice options to work out what it should pick:

| Memory | Speech-to-text | Text-to-speech |
|---|---|---|
| 512 MB | Whisper `base` | RHVoice |
| 1 GB | Whisper `base` | Piper |
| 2 GB or more | Parakeet | Piper |

Whisper is the same on the two small boards, and the memory decides which text-to-speech fits next to it. With 2 GB or more, there's room for a bigger speech-to-text model called Parakeet.

Fitting in memory isn't enough for a speech-to-text model. It also has to be quick, because nothing else can happen until it has worked out what you said. The slowest I settled for was Whisper `base` on the two small boards, at 3 to 4 seconds for a short request. A bigger Whisper model took almost 5 seconds even on a Pi 400, which has a faster processor, so it didn't make the list.

My program only checks memory size. That works because every Pi with 2 GB or more also has a faster processor than a Pi 3.

## The memory budget

The small Pi sets the limits. On a Pi Zero 2 W, Linux reports 415 MB, not 512. Linux itself takes about 100 MB of that. My program and its wake word detector take another 56 MB.

That leaves about 260 MB for everything to do with speech. The swap on Raspberry Pi OS doesn't help much, because it's compressed memory and not space on the card.

**On 512 MB, use Whisper `base` and RHVoice.** I estimate about 340 MB in use at the worst moment, out of 415. It leaves 140 to 160 MB free when nothing is happening.

**On 1 GB, use Whisper `base` and Piper.** On a Pi 3 the whole system uses about 400 MB of 904, so there's plenty of room. About half the memory is still free. A bigger Whisper model should fit in it, but you'd wait much longer for each answer. Even on a faster Pi, it took [almost four times as long](#with-2-gb-or-more).

![Bar chart of estimated memory. Whisper base with RHVoice needs 340 MB, tiny with Piper 455 MB, and base with Piper 490 MB. A 512 MB Pi has 415 MB usable, and a 1 GB Pi has 904 MB](images/memory-budget.png)

Whisper `tiny` with Piper crosses the 512 MB line, but it can still run there, because Linux can drop parts of Piper's voice file and read them again later. More on that [below](#if-you-really-want-piper-on-512-mb).

Don't expect a Pi 3 to be much quicker, though. It has the same kind of processor as the Zero 2 W, and Whisper takes about 3 to 4 seconds on either one. The extra memory gets you a better voice, not a faster answer.

## Speech-to-text

I compared two sizes of Whisper with Moonshine, a newer model that also runs on the Pi. The test was 25 short requests in 8 computer voices, made as quiet as the ones my microphones pick up. One wrong word counted as a miss.

| | Whisper `base` | Whisper `tiny` | Moonshine base |
|---|---|---|---|
| Fully right, near | 79% | 62% | 73% |
| Fully right, far | 70% | 58% | 64% |
| Time for a short request | 3.5 to 3.8 s | 2.5 s | 1.3 to 2.0 s |
| Peak memory | 140 MB | 104 MB | 285 MB |

The times and memory are from the Pi Zero 2 W. Both Whisper models are the compressed, English-only versions, running in whisper.cpp.

![Bar charts comparing accuracy, time and memory for Whisper base, Whisper tiny and Moonshine base](images/speech-to-text.png)

On paper, Moonshine looks great. It was about twice as fast on short requests and nearly as accurate. On longer requests it beat Whisper, with 68% right against 60%. It needs more than 512 MB, but it should have been an easy choice for a bigger Pi.

Then I tried it with a real person. Out of 10 requests on a Pi 3, it got 4 right and 3 wrong. In the other 3 it heard no words at all.

Whisper `base` did much better with a real voice. In a later test, with different requests from 8 feet away, it got 17 out of 20 on one Pi and 19 out of 20 on another.

![Bar chart of requests that came out fully right. Whisper base got 79% with computer voices and 90% with a real person. Moonshine base got 73% and 40%](images/real-voice.png)

So I stayed with Whisper on the small boards. **Computer voices are fine for ruling a model out, but test with a real voice before you pick one.**

Whisper has its own quirk. It sometimes gets stuck and repeats itself, and `tiny` does that more often. A request once came out as "W W W W". My program now spots that and tries again.

### With 2 GB or more

Later I got a Pi 400, which has 4 GB and a faster processor, so I tried bigger models. I made a new set of 100 recordings for this, so don't compare these numbers with the ones above.

| | Whisper `base` | Whisper `small` | Parakeet |
|---|---|---|---|
| Fully right, of 100 | 73 | 83 | 85 |
| Usual time | 1.3 s | 4.9 s | 1.6 s |
| Peak memory | 149 MB | 336 MB | 823 MB |

![Bar charts comparing accuracy, time and memory on a Pi 400. Parakeet and Whisper small are about equally accurate and both beat Whisper base, but Whisper small takes three times as long as Parakeet. Parakeet needs the most memory](images/bigger-models.png)

Parakeet is a model from NVIDIA, and I used the version with 600 million parameters. 85 against 83 is too close to call, but Parakeet got there in a third of the time. The price is memory. With Piper running too, the whole system uses about 1.2 GB, so my program only picks Parakeet on a Pi with 2 GB or more. A 1 GB Pi reports about 900 MB, and Parakeet needs 823 of that by itself, before Linux, Piper or my program. I've only tried it on my 4 GB Pi 400, not on a 2 GB board.

I took my own advice and tried it with a real voice, though only for 7 requests so far. None of them came out garbled. It spelled two names wrong: "Joe Quinn" for Joaquin, and "Mycraft" for Mycroft. Later it wrote "tomorrow" as "to morrow", so my program didn't notice the date in a reminder. Now the program fixes that one itself.

The faster processor helped Whisper `base` too. It took 3.1 seconds on the Pi 3 and 1.3 on the Pi 400, and gave exactly the same text on both. **A faster board gets you the same answer sooner. A bigger model gets you a better one.**

### Could an LLM fix the mistakes?

Sometimes. When my Pi doesn't recognize a request, it sends the text to an LLM, and tells it that the text may contain speech recognition mistakes. The LLM can sometimes work out what I meant from the rest of the sentence.

I could send it every request to correct, but then the text of everything I say would leave the Pi, even for a timer. It would also add a wait, and might cost money. And it only works when the sentence gives the mistake away. If the Pi hears "fifteen minutes" instead of "fifty", nothing looks wrong. I haven't measured how much it helps, and I'd rather start with a better model on the Pi.

## Text-to-speech

Here is one voice from each of the four programs I tried:

| | Voice | File | Peak memory | Load | Short reply | Long reply |
|---|---|---|---|---|---|---|
| Flite `slt` | US woman, mechanical | Built in | 15 MB | None | 0.7 to 1.0 s | 0.7 s |
| RHVoice `slt` | US woman | 8 MB | 20 MB | None | 1.1 to 1.5 s | 1.7 s |
| Piper `lessac-low` | US woman, more natural | 63 MB | 194 MB | 7.1 s | 0.9 s | 2.8 s |
| Kitten TTS 2 Pico | Woman | 8 MB | 111 MB | 5.5 s | 2.0 s | 3.8 s |

The times are how long the Pi Zero 2 W took to make all of the speech. The short reply was "Timer set for ten minutes."

**The size of the file tells you very little.** Kitten and RHVoice are both 8 MB downloads, but Kitten used more than five times the memory and took longer to speak.

![Bar chart comparing each voice's file size with its peak memory. Kitten's 8 MB file needs 111 MB, and RHVoice's 8 MB file needs 20 MB](images/voice-memory.png)

**Loading matters too.** Piper and Kitten take seconds to load, so they have to stay in memory all the time. RHVoice and Flite start fresh for each phrase and give the memory back afterwards. That makes RHVoice a great fit for a small Pi.

### If you really want Piper on 512 MB

You can have Piper on 512 MB, but only just, and you have to drop to Whisper `tiny` to make room. Even then, about 195 MB is free before Piper loads, and it needs nearly all of that at its peak. You get a nicer voice in exchange for more mistakes, and I'd rather be understood.

Piper's own loader copies 60 MB of voice data into memory. When the Pi ran short, Linux kept moving that copy in and out of swap, and long replies took 8 seconds to start.

Two changes fixed it, with Whisper `tiny` running alongside:

1. **Use the voice straight from its file.** Linux can then drop parts of it when memory is short, and read them back from the card later.
2. **Make long sentences in pieces.** Speech starts sooner, and each piece needs less memory.

| | Before | After |
|---|---|---|
| Free memory | 99 MB | 178 to 201 MB |
| Swapped during a long reply | 251 MB | 4 MB |
| Long reply starts after | 8.1 s | 2.9 s |

The second change is worth making on any Pi, because you hear the first words sooner.

## Final thoughts

You don't need a big computer or a cloud service to talk to a Raspberry Pi, but you're still limited by the hardware. On a Pi Zero 2 W or a Pi 3, it takes 3 to 4 seconds to turn a short request into text, and about another second to start speaking. That's fine for setting a timer. It's slow for a conversation, and only a faster processor fixes that without more mistakes.

You do need to choose the speech recognition and the voice together, and start from the memory you have. Then check that the speech recognition is quick enough on your processor. With 512 MB, you have to decide which matters more: understanding you correctly, or sounding natural. I chose understanding. With 1 GB, you don't have to choose. With 2 GB or more, you can have a model that understands you better still.

All the measurements are on the [speech-to-text](https://github.com/freemansoft/pi-zero-voice-assist/blob/main/docs/speech-to-text.md) and [text-to-speech](https://github.com/freemansoft/pi-zero-voice-assist/blob/main/docs/text-to-speech.md) pages in my GitHub repository, including the other 14 voice options.
