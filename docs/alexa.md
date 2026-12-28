# Alexa

[Back to the README](../README.md)

The assistant can pass a request to Amazon's Alexa, and play the answer.

**Most people can't use this, and don't need it.** It only works if you already registered a product
with the Alexa Voice Service (AVS). [Check whether you did](#can-you-use-this). Owning an Echo is not enough.

**It also needs a Pi with 1 GB of memory or more.** On a smaller one, it stays off.

**The assistant works fully without it.** If you say "Ask Alexa", it says why it can't.
It sends that request nowhere.

**It works on a Pi with 1 GB, but we have hardly used it.** On 27 December 2026, it told a joke and gave
the time. It also said whether a light was on, and controlled one.

Read the [requirements](#requirements) and [limitations](#limitations) first.
[Setting it up](#set-it-up) is at the end.

## Requirements

| You need | Details |
|---|---|
| An AVS product | You must already have one. [Check whether you do](#can-you-use-this) |
| The Amazon account that owns it | You log in with it during the set-up |
| The product's two IDs | The Product ID and the client ID. [Where to find them](#set-it-up) |
| A Pi with 1 GB of memory or more | With 512 MB, the set-up stops, and Alexa stays off |
| An internet connection | Every request goes to Amazon |
| Two extra packages | `h2` and `libsox-fmt-mp3`. The usual install scripts add both |
| For smart home requests, devices that Alexa controls | Link them in the Alexa app, with the same Amazon account |

You don't need an Echo, the client secret, or an AI service such as Gemini.

### Can you use this?

Amazon says that its AVS developer tools are no longer generally available. It archived their software
kit in January 2024. You probably can't register a new product. This may also stop working at any time.

To see whether you have a product:

1. Open the [AVS console](https://developer.amazon.com/alexa/console/avs/home). The skills console and
   the AWS console are different places.
2. Sign in with the Amazon account that you used as a developer. Another browser may use another account.
3. Look for a list of products.

| You see | Then |
|---|---|
| A product of yours | You can [set it up](#set-it-up). Keep the product, as you may not get another |
| No products, or no way in | You can't use Alexa here. Skip this page |

## Limitations

This is not a full Alexa device. It passes on one request at a time, and plays the spoken answer.

### Speech in, speech out

**Alexa is not a chatbot or an AI service here.** The Pi sends speech, and Alexa answers with speech.

- **Alexa never asks the Pi to do anything.** An AI service can ask the Pi to use a
  [tool](../README.md#tools), but Alexa can't. So it can't use the Pi's own light, Discord or timers.
- **Alexa does the work itself.** If you ask it to turn off a lamp, Amazon does that. The Pi only plays the reply.
- **The answer isn't data.** The Pi can't look up a value in it, or act on it.
- **Two small things come with the sound.** One is a caption, which is the words of the answer. The Pi uses it
  for its log. The other says whether Alexa wants a reply, so the Pi knows to listen.

### What it can and can't do

**What it can't do:**

- **Timers, alarms and reminders.** The Pi does [its own timers](../README.md#tools), so leave out Alexa's name.
- **Music, radio and audiobooks.** Only Alexa's spoken answers are played.
- **Announcements, calls and notifications.** The Pi only connects to Amazon while it handles a request.
- **Alexa's wake word.** Amazon never hears the room, so it can't listen for its name.
- **Knowing who is speaking.** Alexa only hears the Pi's voice, never yours.
- **Pictures.** There is no screen for them.

**What to expect:**

- **It has more steps than an Echo.** The Pi turns your voice into text, and then into speech again.
  In our tests, answers started 2.4 to 3.6 seconds after Whisper finished.
- **It can mishear you twice.** Whisper or Parakeet may get a word wrong, and Alexa may mishear the Pi's voice.
- **It only understands English,** because the Pi's speech models do.
- **Everyone uses one Amazon account.** Anyone near the Pi can control the devices linked to it.
- **A lost connection leaves doubt.** Alexa may have done it already, so check before you ask again.
- **Amazon could end it.** This depends on a service that Amazon no longer offers to most people.

## What to say

Wake the assistant as usual, then name Alexa first:

| Say | Alexa is asked |
|---|---|
| "Ask Alexa to turn off the kitchen lights" | "turn off the kitchen lights" |
| "Tell Alexa to turn on the fan" | "turn on the fan" |
| "Ask Alexa what the weather will be tomorrow" | "what will the weather be tomorrow?" |
| "Alexa, what's the news?" | "what's the news?" |
| "Ask Alexa" | Nothing yet. The assistant says "What should I ask Alexa?", so just answer |

- **Only requests that start this way** go to Alexa. "Who made Alexa?" is answered as usual.
- **The whole request goes.** "Ask Alexa to turn on the fan and set a timer" sends both parts.
- **A request for two services** doesn't go to Alexa. "Ask Alexa to stop the fan and ask Wikipedia about Mars" is one.
- **If Alexa asks you something, just answer.** You don't need the wake phrase. If you stay silent, your next
  request is a new one, so it doesn't go to Alexa.
- **During that answer,** "Ask Wikipedia about Mars" still goes to Wikipedia.
- **"Never mind"** sends nothing, as [with any request](../README.md#never-mind).
- **"What did you hear?"** and "Say that again" work too. Nothing is sent again.
- **If "Alexa" is your [wake phrase](../README.md#wake-phrase),** the name alone means the Pi. Say "Ask Alexa to …".

## What is sent

**Your voice never leaves the Pi.** The Pi turns it into text, and makes new speech from the
text. Alexa hears that computer-made speech.

This goes to Amazon, for requests that name Alexa:

- **The words of your request,** as speech in the Pi's own voice.
- **Your answer,** if Alexa just asked you something. Its words go in the same way.
- **The client ID and Product ID** of your AVS product.
- **A serial number,** which set-up makes up. It is not the Pi's own.
- **The login,** which ties the requests to your Amazon account.
- **What this device can do,** which is to hear speech and play spoken answers.

The set-up and `--check` also ask Alexa "what is two plus two".

**Alexa's history may keep your requests.** Amazon's own privacy settings apply there. The Pi's
[log](../README.md#now-that-it-is-a-service) has their text too.

### The saved login

The login is in `~/.config/voice/alexa.json` on the Pi. The IDs and serial number are there too.

- **Only your user can read it.** Its mode is 0600.
- **It is not encrypted.** Anyone who can read the card can use it.
- **The client secret is not used.** Don't type it in, and don't share it.

To remove the login, delete the file and restart the service:

```bash
ssh zap@sparky "rm .config/voice/alexa.json"
ssh -t zap@sparky "sudo systemctl restart voice"
```

This doesn't tell Amazon. Remove the device from your Amazon account too.

## How it works

```mermaid
sequenceDiagram
    actor You
    participant Ask as ask_alexa.py
    participant Alexa as alexa.py
    participant Speech as speech.py
    participant Amazon as Amazon
    You->>Ask: "Ask Alexa to turn off the kitchen lights",<br/>as text from Whisper or Parakeet
    Note over Ask: It names Alexa, so nothing else sees it
    alt Alexa isn't set up, or the Pi has too little memory
        Ask->>Speech: speak(): the reason
        Speech->>You: "Alexa isn't set up on this device."
    else Alexa is set up
        Ask->>Alexa: "turn off the kitchen lights"
        par While the speech is made
            Alexa->>Speech: recording()
            Speech-->>Alexa: the words, in the Pi's voice
        and The Pi connects
            opt The last login has run out
                Alexa->>Amazon: renew the login
            end
            Alexa->>Amazon: connect
        end
        Note over Alexa: If you tapped the button, stop here
        Alexa->>Amazon: the speech
        Amazon-->>Alexa: Alexa's answer, as MP3 sound
        Alexa-->>Ask: the sound, and whether Alexa wants an answer
        Ask->>Speech: speak()
        Speech->>You: Alexa's voice, through sox and aplay
        opt Alexa asked you something, such as "Which light?"
            alt You answer
                You->>Ask: "The big one"
                Note over Ask,Amazon: It goes to Alexa in the same way
            else You say nothing, or tap the button
                Note over Ask: Your next request is a new one
            end
        end
    end
```

- **It works with every [destination](destinations.md),** and with `--no-local`. It has no option of its own.
- **Alexa comes first.** The Pi and the AI service don't see these requests.
- **It gives up** after 20 seconds without an answer.
- **A request is never sent twice** once Amazon has all of it. That could switch something twice.
- **The login is only sent to Amazon's addresses.** Those end in `amazon.com` or `a2z.com`.

## Where the code is

| File | Does |
|---|---|
| `voice/alexa.py` | Logs in, talks to AVS, and has the set-up and checks |
| `voice/ask_alexa.py` | Spots requests for Alexa, and tidies their wording |
| `voice/speech.py` | Makes the speech for Alexa, and plays the answer |
| `voice/spoken.py` | Holds an answer that has its own sound |
| `scripts/setup-alexa.sh` | Runs the set-up or the check on the Pi |
| `~/.config/voice/alexa.json` on the Pi | Holds the IDs, serial number and login |

## If something goes wrong

Run the check. It tests four stages, and says which one failed:

```bash
scripts/setup-alexa.sh --check zap@sparky
```

The [log](../README.md#now-that-it-is-a-service) has more details. It leaves out the IDs and the login.

| The assistant says | Do this |
|---|---|
| "Alexa needs a Pi with more memory." | Use a Pi with 1 GB or more. The rest works without Alexa |
| "Alexa isn't set up on this device." | [Set it up](#set-it-up), if [you can](#can-you-use-this) |
| "Alexa isn't available right now." | Do step 1 and then step 5 of [the set-up](#set-it-up). The log has the reason |
| "Alexa is not set up properly. Please run its set-up again." | Do step 5 of [the set-up](#set-it-up) again |
| "Alexa is not set up properly. A package is missing." | Do step 1 of [the set-up](#set-it-up) |
| "Alexa's login has expired. Please run its set-up again." | Do step 5 of [the set-up](#set-it-up) again |
| "Amazon couldn't log me in to Alexa right now." | Try again later. If it goes on, do step 5 of [the set-up](#set-it-up) again |
| "Amazon refused this device. Please check the product I D in Alexa's set-up." | [Check the Product ID](#a-wrong-product-id) |
| "Amazon sent me to an address that I don't trust." | Nothing was sent there. The log has the address |
| "I can't reach Alexa right now." | Check the Pi's network |
| "I couldn't make the speech for Alexa." | Check that the assistant can speak at all |
| "I stopped waiting for Alexa. It may have done that already." | You stopped it too late. See if it was done |
| "I didn't ask Alexa." | You stopped it in time, so nothing was asked |
| "I lost the connection to Alexa. It may still have heard you." | See if it was done before you ask again |
| "Alexa didn't answer in time." or "Alexa's answer didn't arrive." | The same |
| "Alexa had a problem with that." | Look in the log for Amazon's reason |
| "I didn't understand the reply from Alexa." | Look in the log. Amazon may have changed something |
| "Sorry, I couldn't play the answer." | Do step 2 of [the set-up](#set-it-up), which adds MP3s to sox |
| An answer from the AI service or the Pi instead | Restart the service. Then ask "What did you hear?" |

The set-up and the check can say these:

| Message | Do this |
|---|---|
| "The h2 package is missing." | Do step 1 of [the set-up](#set-it-up) |
| "The sox program cannot play MP3s yet" or "sox can't play the sound" | Do step 2 of [the set-up](#set-it-up) |
| "Amazon does not know that client ID." | Use the one under "Other devices and platforms" |
| "Amazon did not accept the IDs." | Check both IDs |
| "That looks like the client secret" | Give the client ID. The secret is not needed |
| "The code expired, or was not entered." | Run it again, and enter the new code sooner |
| "Access was denied on Amazon's page." | Run it again, and choose Allow |
| "Amazon did not log this device in." | Run it again |
| "The saved login is no longer valid." | Do step 5 of [the set-up](#set-it-up) again |
| "Amazon refused this product." | [Check the Product ID](#a-wrong-product-id) |
| "The gateway accepted this login, and then refused it." | Try again. If that doesn't help, do step 5 of [the set-up](#set-it-up) again |
| "Alexa accepted the question, but said nothing." | Look for the device in the Alexa app, then try again |
| "Can't reach Amazon." | Check the Pi's network |
| "Amazon has a problem of its own." | Try again later |

### A wrong Product ID

**Logging in works even with a wrong Product ID.** Amazon only refuses it afterwards, with error 401.
So a good login doesn't show that the ID is right.

The Product ID has to match the console exactly, including capitals. If it does, Amazon may have
stopped the product.

## Set it up

You need [an existing AVS product](#can-you-use-this), and the Amazon account that owns it.

**Was your Pi set up before Alexa was added?** Then it lacks two things, so do steps 1 and 2.
On a newer Pi, skip both.

1. Install the packages again. This adds `h2`, which connects to Alexa:

   ```bash
   scripts/install-downloads.sh zap@sparky
   ```

2. Install the system's packages again. This adds `libsox-fmt-mp3`, which lets `sox` play the answers:

   ```bash
   scp scripts/install-system.sh zap@sparky:install-system.sh
   ssh -t zap@sparky "sudo bash install-system.sh --packages-only"
   ```

3. Copy the program to the Pi:

   ```bash
   scripts/deploy-program.sh zap@sparky
   ```

4. Find your two IDs in the [AVS console](https://developer.amazon.com/alexa/console/avs/home).
   Open your product there, and choose Product details:

   | You need | Where it is | Don't use |
   |---|---|---|
   | **Product ID** | The Information tab. You chose it, such as `MyVoicePi` | The Amazon ID, or a display name that differs |
   | **Client ID** | The Security Profile tab, then "Other devices and platforms" | The client ID beside the client secret, or the Security Profile ID |

   - **Copy and paste the Product ID,** because its capitals matter.
   - **If that tab has no client ID,** type any name there, and choose Generate ID.
   - **You don't need the client secret.**

5. Run the set-up:

   ```bash
   scripts/setup-alexa.sh zap@sparky
   ```

   Paste in the Product ID, then the client ID. Then open the address that it shows, and enter the
   code. The set-up waits for that. Then it asks Alexa a question, to check that everything works.

6. If step 3 copied a new version of the program, restart the service:

   ```bash
   ssh -t zap@sparky "sudo systemctl restart voice"
   ```

The set-up does not play the answer aloud. To hear Alexa, say "Hey Jarvis", then "Ask Alexa what
time it is".

**If only the spoken question failed,** the login is saved. Fix the reason, then run the script with
`--check`. **If an earlier stage failed,** nothing new is saved. An earlier login stays as it was.
