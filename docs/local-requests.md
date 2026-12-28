# What you can say without an AI service

[Back to the README](../README.md#what-stays-on-the-pi)

The Pi handles these requests itself. **Almost anything else goes to the AI service,** if you use one. It
often understands other wordings. A script makes this page from `voice/commands.py`, so change that instead, then run
`python3 scripts/list_requests.py`.

**[Alexa](alexa.md) is separate from the AI service.** Requests that start with "Ask Alexa" go to Amazon, if you
set that up. If not, the Pi says why it can't ask. They aren't in the tables below.

## How to read it

| In the "Every way" column | Means |
|---|---|
| `(turn / switch)` | Any one of these |
| `[please]` | You can leave it out |
| `{light}` | One of the [shared words](#shared-words) |
| `<place>` | A [value that you choose](#values) |

These work everywhere, so the tables leave them out:

- **The Pi ignores** a wake phrase, "please", "can you", "thanks" and similar words.
- **"What's"** is the same as "what is", and **"ten"** is the same as "10".
- **Two requests** can go together: "Turn the light on and set the volume to 50".

After some answers, a short follow-up works too:

| After | Say |
|---|---|
| The weather | "And tomorrow?" or "What about in Paris?" |
| Any request on this page | "Again", "Do it again" or "Once more" |
| A reminder with a date | "Yes" or "Add it", to put it on your list. "No" ends it |
| Several Wikipedia articles | Which one, such as "The planet" or "The first one" |

If the assistant [asked you something](../README.md#when-it-asks-you-something), you don't need the wake
phrase first.

## Button light

**The assistant uses this light too.** During each request, it [shows what it is
doing](../README.md). Afterwards, the light goes back to how you left it. A change to the light
shows as soon as the reply starts.

| For example | Every way |
|---|---|
| Turn the light on | `(turn / switch / put) {light} on` |
| Turn on the light | `(turn / switch / put) on {light}` |
| The light on | `{light} on` |
| Turn the light off | `(turn / switch / put) {light} off` |
| Turn off the light | `(turn / switch / put) off {light}` |
| The light off | `{light} off` |
| Stop pulsing | `stop (pulsing / breathing / flashing) [{light}]` |
| Flash the light 3 times | `(flash / blink) {light} <times>` |
| Pulse the light | `pulse {light} [<times>]` |
| Make the light pulse | `make {light} pulse [<times>]` |
| Breathe the light | `breathe {light} [<times>]` |
| Make the light breathe | `make {light} breathe [<times>]` |

## Ears

This needs [two servos](hardware-tools.md#moving-ears), and a Pi with 1 GB of memory or more.

| For example | Every way |
|---|---|
| Wiggle your ears | `(wiggle / waggle / move / twitch / flap) [your / the] (ears / ear)` |

## Volume

| For example | Every way |
|---|---|
| Set the volume to 50 percent | `[set / turn / change / put] {volume} [to / at] <percent>` |
| Set the volume up to 50 percent | `[set / turn / change / put] {volume} (up / down) (to / at) <percent>` |
| Turn up the volume to 50 percent | `turn (up / down) {volume} (to / at) <percent>` |
| Turn the volume up | `[turn] {volume} up` |
| Turn up the volume | `turn up {volume}` |
| Turn it up | `turn it up` |
| Louder | `[speak / be] louder` |
| Speak up | `speak up` |
| Increase the volume | `(increase / raise) {volume}` |
| Turn the volume down | `[turn] {volume} down` |
| Turn down the volume | `turn down {volume}` |
| Turn it down | `turn it down` |
| Quieter | `[speak / be] (quieter / softer)` |
| Decrease the volume | `(decrease / lower / reduce) {volume}` |
| What is the volume? | `what is [the / your] [current] volume [level] [set to / at]` |
| How loud are you? | `how loud are you` |

## Timers

| For example | Every way |
|---|---|
| Set a timer for 10 minutes | `[set / start / create] [a / an / the / my] [<label>] timer [for] <duration>` |
| Set a 10 minute timer | `[set / start / create] [a / an / the / my] <duration> [<label>] timer` |
| Set a timer for 10 minutes for the pasta | `(set / start / create) (a / an / the / my) timer [for] <duration> (for [the] / called) <label>` |
| Set a 10 minute timer for the pasta | `(set / start / create) (a / an / the / my) <duration> timer (for [the] / called) <label>` |
| Cancel my timers | `(cancel / stop / clear / delete) {timer}` |
| How long is left? | `how (long / much time / much longer) (is / do i have) (left / remaining) [on {timer}]` |
| How long is on my timers? | `how (long / much time / much longer) [is] on {timer}` |
| What timers are running? | `(what / which) timers (are / do i have) (running / set)` |
| List my timers | `(list / check) {timer}` |

## Time and date

| For example | Every way |
|---|---|
| What time is it? | `what time is it [now / right now]` |
| What is the time? | `what is the [current] time [now / right now]` |
| Tell me the time | `tell me the time` |
| What day is it? | `what (day / date) [of the week] is (it / today / it today)` |
| What is the date? | `what is (the date / the day) [today]` |
| What is today? | `what is (today / today's date)` |
| Tell me the date | `tell me the date` |
| What is the date and time? | `what is the (date and time / time and date)` |
| What day and time is it? | `what (day / date) and time is it` |

## This device

| For example | Every way |
|---|---|
| How hot are you? | `how hot are you` |
| How hot is the processor? | `how hot is (the / your) (processor / cpu)` |
| What is the processor temperature? | `what is (the / your) (processor / cpu) temperature` |
| What is your temperature? | `what is your temperature` |
| How much memory is free? | `how much [free] (memory / ram) is (free / left / available)` |
| How much memory do you have? | `how much [free] (memory / ram) do you have [free / left]` |
| How much disk space is free? | `how much [free] (disk space / storage / storage space / space) is (free / left / available / on this device)` |
| How much disk space do you have? | `how much [free] (disk space / storage / storage space / space) do you have [free / left]` |
| How long have you been running? | `how long have you been (running / on / up)` |
| What is your uptime? | `what is your uptime` |
| What is the status? | `[what is] [the / your] [device] status [of (this / the / your) device]` |

## Its setup

| For example | Every way |
|---|---|
| What Whisper model are you using? | `(what / which) [size] (whisper / moonshine / parakeet / speech / speech to text / speech recognition / listening) model ({using} / do you use)` |
| What is your Whisper model? | `{about} (whisper / moonshine / parakeet / speech / speech to text / speech recognition) (model / setup / window / window size)` |
| How big is your model? | `how (big / large / long) is (your / the) [whisper / moonshine / parakeet / speech / listening / recording] (model / window)` |
| What size is your model? | `what size is (your / the) [whisper / moonshine / parakeet / speech / listening / recording] (model / window)` |
| What window are you using? | `(what / which) (window / window size / window sizes) ({using} / do you use)` |
| How long can I talk? | `how long can (i talk / i speak / a request be / my request be / my requests be / a recording be)` |
| How do you hear me? | `how do you (hear / understand) (me / speech)` |
| What voice are you using? | `(what / which) voice ({using} / is this / is that / do you use / do you have)` |
| What is your voice? | `what is your [current] voice [called]` |
| Describe your voice | `(describe / tell me about) your [current] voice` |
| What voice model are you using? | `(what / which) (voice / speaking / text to speech) (model / engine / software) ({using} / do you use)` |
| What AI model are you using? | `(what / which) (ai / language / cloud / {service}) (model / models) ({using} / do you use)` |
| What is your AI model? | `{about} (ai / language / cloud / {service}) (model / models)` |
| What is your wake word? | `{about} wake (word / phrase)` |
| What wake word are you using? | `(what / which) wake (word / phrase) ({using} / do you use)` |
| What do I say to wake you? | `what do i say to wake you [up]` |
| How long did that take? | `how (long / much time) did (that / it / that request / my last request / the last request / the last answer) take` |
| How fast was that? | `how (fast / quick / slow) (was that / are you / was the last request)` |
| What is your timing? | `what (is / was / are / were) (your / the) [last] (timing / timings / latency / response time / response times)` |
| How long do you take to answer? | `how long do you take to (answer / respond / reply)` |
| Describe your timing | `(describe / tell me about) your [last] (timing / timings / response time / response times)` |
| What is your setup? | `[{about}] (setup / set up / configuration / config / settings)` |
| Your setup | `your [current] (setup / set up / configuration / config / settings)` |
| How are you set up? | `how are you [currently] (set up / setup / configured)` |
| What models are you using? | `(what / which) (models / model / software / setup / settings) ({using} / do you use)` |

## Self-test

This [contacts each service](self-test.md), but posts nothing and asks nothing.

| For example | Every way |
|---|---|
| Run a self test | `(run / do / start / perform) [a / the / your] [quick / full] (self test / selftest / self check / system test / system check / diagnostic / diagnostics)` |
| A self test | `[a] (self test / selftest / self check)` |
| Test yourself | `(test / check) (yourself / your (connections / connection / integrations / services))` |
| Are your connections working | `are [all] your (connections / integrations / services) working` |

## Weather and home

| For example | Every way |
|---|---|
| What is the weather like? | `[(what / how) is] [the] weather [like] [{day}] [{where} / for <place>] [{day}]` |
| How hot is it? | `how (hot / cold / warm) is it [{day}] [{where}] [{day}]` |
| What is the temperature outside? | `what is the temperature {where} [{day}]` |
| Ask for the weather | `ask [for] [the] weather [[about] {day}] [{where} / for <place>] [[about] {day}]` |
| What is the weather going to be like? | `(what / how) (is / will) the weather [{day}] (going to be / be) [like] [{day}] [{where}] [{day}]` |
| What is the forecast? | `[what is] [the] [weather] forecast [{day}] [{where} / for <place>] [{day}]` |
| Will it rain? | `(will it / is it going to) (rain / snow) [{day}] [{where}] [{day}]` |
| Do I need an umbrella? | `(do / will) i need an umbrella [{day}] [{where}] [{day}]` |
| Ask the weather if it will rain | `ask [the] weather (if it will / if it is going to / will it / is it going to) (rain / snow) [{day}] [{where}] [{day}]` |
| Ask the weather for the forecast | `ask [the] weather for (the / a) forecast [{day}] [{where} / for <place>] [{day}]` |
| Set my home to Paris | `(set / change) [my] home [town / city] to <place>` |

## Wikipedia

| For example | Every way |
|---|---|
| Ask Wikipedia about Ada Lovelace | `ask wikipedia (about / for) [{facts}] <topic>` |
| Search Wikipedia for Ada Lovelace | `(search / check) wikipedia for [{facts}] <topic>` |
| Look on Wikipedia for Ada Lovelace | `(look / search) (on / in) wikipedia for [{facts}] <topic>` |
| Look for Ada Lovelace on Wikipedia | `(look / search) for [{facts}] <topic> (on / in) wikipedia` |
| Find Ada Lovelace on Wikipedia | `(find / get / get me / find me) [{facts}] <topic> (on / in / from) wikipedia` |
| Ask Wikipedia who is Ada Lovelace | `ask wikipedia (who / what) (is / was / are / were) <topic>` |
| Ask Wikipedia who Ada Lovelace is | `ask wikipedia (who / what) <topic> (is / was / are / were)` |
| What does Wikipedia say about Ada Lovelace? | `what does wikipedia (say / know) about <topic>` |
| Tell me about Ada Lovelace from Wikipedia | `tell me about <topic> (from / on / in / according to / using) wikipedia` |
| Who is Ada Lovelace according to Wikipedia? | `(who / what) (is / was / are / were) <topic> according to wikipedia` |

## Reminders

| For example | Every way |
|---|---|
| Remind me in 20 minutes to check the oven | `{remind} in <after> (to / that / about) <task>` |
| Remind me to check the oven in 20 minutes | `{remind} (to / that / about) <task> in <after> [from now]` |
| In 20 minutes remind me to check the oven | `in <after> {remind} (to / that / about) <task>` |
| Remind me on Friday to check the oven | `{remind} <date> (to / that / about) <task>` |
| Remind me to check the oven on Friday | `{remind} (to / that / about) <task> <date>` |
| On Friday remind me to check the oven | `<date> {remind} (to / that / about) <task>` |
| Remind me to check the oven | `{remind} (to / that / about) <task>` |

## Post to Discord

| For example | Every way |
|---|---|
| Add call Sam to my list | `(add / put) <text> (to / on / in) {list}` |
| Add a to do call Sam to Discord | `{new_todo} [{saying}] <text> (to / on / in) discord` |
| Add a to do call Sam | `{new_todo} [(to / on / in) discord] [{saying}] <text>` |
| Take a note call Sam | `(take / make / add / save / write / post) (a / another) [new] note [that says / that / to / saying / of] <text>` |
| Take note call Sam | `take note [that / to / of] <text>` |
| Note that call Sam | `note (that / to self) [that / to] <text>` |
| Post call Sam to Discord | `(post / send) [the message] <text> (to / on / in) discord` |
| Post to Discord call Sam | `(post / send) [a message] (to / on / in) discord [that says / that / saying] <text>` |
| Tell Discord call Sam | `tell discord [that] <text>` |

## Read from Discord

| For example | Every way |
|---|---|
| Read my last todo | `{read} [my / the] {latest} (todo / to do) [item] [on / in / from] [discord] {by}` |
| Read my last 3 todos | `{read} [my / the] {latest} <count> ({todos} / (todo / to do) items) [on / in / from] [discord] {by}` |
| Read my 3 last todos | `{read} [my / the] <count> {latest} ({todos} / (todo / to do) items) [on / in / from] [discord] {by}` |
| Read my todos | `{read} (my / the) [{latest}] ({todos} / (todo / to do) items) [on / in / from] [discord] {by}` |
| Read last todos | `{read} {latest} ({todos} / (todo / to do) items) [on / in / from] [discord] {by}` |
| Do I have any todos? | `(do i have / are there) any [new] ({todos} / (todo / to do) items) [on / in] [discord] {by}` |
| What todos do I have? | `what ({todos} / (todo / to do) items) (do i have / are there) {by}` |
| Ask Discord for todos | `ask discord for [any / any new / new] ({todos} / (todo / to do) items) {by}` |
| Ask Discord if I have any todos | `ask discord (if / whether) (i have / there are) any [new] ({todos} / (todo / to do) items) {by}` |
| Ask Discord what todos I have | `ask discord what ({todos} / (todo / to do) items) (i have / there are / do i have / are there) {by}` |
| Read my last note | `{read} [my / the] {latest} note [on / in / from] [discord] {by}` |
| Read my last 3 notes | `{read} [my / the] {latest} <count> notes [on / in / from] [discord] {by}` |
| Read my 3 last notes | `{read} [my / the] <count> {latest} notes [on / in / from] [discord] {by}` |
| Read my notes | `{read} (my / the) [{latest}] notes [on / in / from] [discord] {by}` |
| Read last notes | `{read} {latest} notes [on / in / from] [discord] {by}` |
| Do I have any notes? | `(do i have / are there) any [new] notes [on / in] [discord] {by}` |
| What notes do I have? | `what notes (do i have / are there) {by}` |
| Ask Discord for notes | `ask discord for [any / any new / new] notes {by}` |
| Ask Discord if I have any notes | `ask discord (if / whether) (i have / there are) any [new] notes {by}` |
| Ask Discord what notes I have | `ask discord what notes (i have / there are / do i have / are there) {by}` |
| Read my last message | `{read} [my / the] {latest} message [on / in / from] [discord] {by}` |
| Read my last 3 messages | `{read} [my / the] {latest} <count> messages [on / in / from] [discord] {by}` |
| Read my 3 last messages | `{read} [my / the] <count> {latest} messages [on / in / from] [discord] {by}` |
| Read my messages | `{read} (my / the) [{latest}] messages [on / in / from] [discord] {by}` |
| Read last messages | `{read} {latest} messages [on / in / from] [discord] {by}` |
| Do I have any messages? | `(do i have / are there) any [new] messages [on / in] [discord] {by}` |
| What messages do I have? | `what messages (do i have / are there) {by}` |
| Ask Discord for messages | `ask discord for [any / any new / new] messages {by}` |
| Ask Discord if I have any messages | `ask discord (if / whether) (i have / there are) any [new] messages {by}` |
| Ask Discord what messages I have | `ask discord what messages (i have / there are / do i have / are there) {by}` |
| Read my last post | `{read} [my / the] {latest} (post / discord post / item) [on / in / from] [discord] {by}` |
| Read my last 3 posts | `{read} [my / the] {latest} <count> (posts / discord posts / items / discord) [on / in / from] [discord] {by}` |
| Read my 3 last posts | `{read} [my / the] <count> {latest} (posts / discord posts / items / discord) [on / in / from] [discord] {by}` |
| Read my posts | `{read} (my / the) [{latest}] (posts / discord posts / items / discord) [on / in / from] [discord] {by}` |
| Read last posts | `{read} {latest} (posts / discord posts / items / discord) [on / in / from] [discord] {by}` |
| Do I have any posts? | `(do i have / are there) any [new] (posts / discord posts / items / discord) [on / in] [discord] {by}` |
| What posts do I have? | `what (posts / discord posts / items / discord) (do i have / are there) {by}` |
| Ask Discord for posts | `ask discord for [any / any new / new] (posts / discord posts / items / discord) {by}` |
| Ask Discord if I have any posts | `ask discord (if / whether) (i have / there are) any [new] (posts / discord posts / items / discord) {by}` |
| Ask Discord what posts I have | `ask discord what (posts / discord posts / items / discord) (i have / there are / do i have / are there) {by}` |
| What's on my list? | `{read} (on / in) {list} {by}` |
| Read my list | `read [me / out] [me] {list} {by}` |
| Ask Discord for my list | `ask discord (for / to read / to read me) {list} {by}` |
| Read the last 3 items on my list | `{read} [the / my] {latest} <count> (items / things) (on / in / from) {list} {by}` |
| What did I last post? | `what did i ({latest} / just) post [on / in / to] [discord]` |
| What did Sam last post? | `what did <sender> ({latest} / just) post [on / in / to] [discord]` |
| Any messages? | `any [new] messages {by}` |

## What it heard and said

| For example | Every way |
|---|---|
| What did you hear? | `what did you [just / last] (hear / hear me say / hear me ask)` |
| What did you think I said? | `what (did / do) you think i [just / last] (said / asked)` |
| What did I say? | `what did i [just / last] {asked}` |
| What have I just said? | `what have i just (said / asked)` |
| What is the last thing I said? | `what (is / was) the last thing (i (said / asked) / you heard / you heard me say)` |
| What is my last request? | `what (is / was) (my / the) (last / previous) {request}` |
| Repeat my last request | `{repeat} (my / the) (last / previous) {request}` |
| Repeat what I asked | `{repeat} (what / the last thing) (i / you) [just / last] (asked / heard)` |
| Repeat what I said | `{repeat} (what / the last thing) i [just / last] said` |
| Did you hear me? | `did you hear (me / that) [right / correctly / properly]` |
| Say that again | `(say / repeat) (that / it) [again / one more time]` |
| Repeat yourself | `repeat yourself` |
| Repeat what you said | `{repeat} (what / the last thing) you [just / last] said` |
| What did you say? | `what did you [just / last] say` |
| What is the last thing you said? | `what (is / was) the last thing you said` |
| What is your answer? | `what (is / was) your [last / previous] (answer / reply / response)` |
| Repeat your last answer again | `{repeat} (your / the) (last / previous) (answer / reply / response) [again]` |

## Never mind

| For example | Every way |
|---|---|
| Never mind | `[oh / no / actually] {dismiss}` |
| Stop | `stop` |
| Cancel | `cancel` |
| Nothing | `nothing` |
| Go away | `go away` |
| Ignore me | `ignore me` |

## What it can do by itself

| For example | Every way |
|---|---|
| How do I look up something on Wikipedia? | `how (do / can / would / should) (i / you) (look up / search / search for / find) (something / things / stuff / a topic / topics / articles / an article) (on / in / from / with / using) wikipedia` |
| How do I look something up? | `how (do / can / would / should) (i / you) look (something / things / stuff / a topic / topics) up [(on / in / from / with / using) wikipedia]` |
| How do I use Wikipedia? | `how (do / can / would / should) (i / you) (use / search / ask) wikipedia` |
| How does Wikipedia work here? | `how does wikipedia work (here / on this device)` |
| What can I look up on Wikipedia? | `what can (i / you) (look up / ask) (on / in / from) wikipedia` |
| Can I use Wikipedia? | `can (i / you) (use / search / look things up on / look up things on / look stuff up on) wikipedia` |
| What commands stay local? | `(what / which) (commands / requests / questions / things) (stay / are / are kept) (local / private / on <name> / on the device / here)` |
| What stays local? | `what stays (local / private / on <name> / on the device / here)` |
| What commands do not go to Gemini? | `(what / which) (commands / requests / questions / things) (do not / never) (go to / leave / use) ({service} / <name> / the device)` |
| What can you do without the internet? | `what can you do without (the internet / {service})` |
| What can you do locally? | `what can you (do / handle) (locally / privately / yourself / by yourself)` |
| What commands can you do locally? | `(what / which) (commands / requests / questions / things) can you (do / handle) (locally / privately / yourself)` |

## Shared words

| Name | Stands for |
|---|---|
| `{light}` | `[the / your / my] [button / button's / buttons] (light / lights / led)` |
| `{volume}` | `[the / your] volume` |
| `{timer}` | `[all] [of] [the / my] (timer / timers)` |
| `{using}` | `(are you / is <name>) (using / running)` |
| `{about}` | `(what (is / are) / describe / tell me about / tell me) (your / the) [current]` |
| `{where}` | `(outside / here / at home / at my (home / house) / in <place>)` |
| `{day}` | `[for] <when>` |
| `{remind}` | `(remind me / (set / create / make / add) [a] reminder)` |
| `{todos}` | `(todo / todos / to do / to dos)` |
| `{new_todo}` | `(add / create / make / post / write / save) [a / another] [new] (to do / todo) [item]` |
| `{saying}` | `(that says / to / for / called / saying)` |
| `{list}` | `((my / the / our) [to do / todo / shopping / grocery] (list / lists) / [my / the / our] {todos})` |
| `{read}` | `(read / read out / read back / read me / say / tell me / show me / list / what (is / are / was / were) / {ask_discord})` |
| `{ask_discord}` | `ask discord (for / to read / to read me / what (is / are / was / were))` |
| `{latest}` | `(last / latest / newest / recent / most recent)` |
| `{by}` | `[(from / by / posted by / sent by) <sender>]` |
| `{dismiss}` | `(never mind / nevermind / cancel (that / this / it / that request / my request) / forget (it / that / about it) / ignore that / scratch that)` |
| `{facts}` | `([some / the / any / more] (information / info / facts / details / article / page / entry) (about / on / for / of) / about)` |
| `{service}` | `(gemini / google / groq)` |
| `{asked}` | `(say / say to you / ask / ask you / ask for / tell you / request)` |
| `{request}` | `(request / requests / question / questions / command / thing i said)` |
| `{repeat}` | `(repeat / read back / play back / playback / say / tell me)` |

## Values

| Name | What you can say | For example |
|---|---|---|
| `<percent>` | A number, with or without "percent" | 50 percent |
| `<times>` | "Once", "twice" or "3 times" | 3 times |
| `<count>` | A number | 3 |
| `<duration>` | A length of time | 10 minutes |
| `<label>` | One word | pasta |
| `<when>` | "Now", "today", "tomorrow" or a weekday | tomorrow |
| `<place>` | A town | Paris |
| `<sender>` | A device or person | Sam |
| `<text>` | Your own words | call Sam |
| `<name>` | The Pi's hostname, which is the assistant's name | kitchen |
| `<topic>` | The name of a person, place or thing | Ada Lovelace |
| `<task>` | Your own words, with no time in them | check the oven |
| `<after>` | A length of time | 20 minutes |
| `<date>` | A day, date or month, such as "on Friday" | on Friday |
