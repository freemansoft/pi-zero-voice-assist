# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The requests that are handled on the Pi, without asking an AI service.

Each entry is a tool from tools.py, its arguments, and the ways to ask for it. Add as
many ways as you like, in lower case and without punctuation:

    turn the light on       these words exactly
    (turn|switch)           any one of these
    [please]                may be left out
    {percent}               a value, which becomes an argument; see SLOTS in local.py
    {text}                  any words, kept as they were said
    {task}                  the same, but not if they hold a time
    {topic}                 the same, but only the name of something, not a question
    {name}                  the assistant's own name, from whoami.py
    ~years                  what Whisper may write by mistake. It works, but the docs leave it out.
                            It goes before one choice in (), or before a whole phrase

You need not cover "please", "can you", "what's" or "ten" for 10: local.py deals with
those. The whole request has to match. Anything else goes to the AI service.
"""

GOES_TO_GOOGLE = "Everything else you ask goes to Google, as text."  # or another service; see local.py
STAYS_HERE = "Nothing goes to an A I service, so I can't do anything else."  # if there is none
SUMMARY = ("I handle simple requests for the light, volume, timers, time, date, my status and setup, and the weather by myself. "
           "I can also tell you what I heard, or say my last answer again. "
           "For the weather, only the place is sent, to a service called Open Meteo. "
           "If you say ask Wikipedia about, and then a topic, only the topic is sent, to Wikipedia. "
           "Notes and to-dos go to Discord, if you have set that up, and I can read them back. "
           + GOES_TO_GOOGLE)
HOW_TO_LOOK_UP = ("Say ask Wikipedia about, and then a name or topic. For example: ask Wikipedia about Ada Lovelace. "
                  "I'll read you the start of the Wikipedia article.")

# Shorthand for wording that is used more than once.
WORDS = {
    "light": "[the|your|my] [button|button's|buttons] (light|lights|led)",
    "volume": "[the|your] volume",
    "timer": "[all] [of] [the|my] (timer|timers)",
    "using": "(are you|is {name}) (using|running)",
    "about": "(what (is|are)|describe|tell me about|tell me) (your|the) [current]",
    "where": "(outside|here|at home|at my (home|house)|in {place})",
    "day": "[for] {when}",
    "remind": "(remind me|(set|create|make|add) [a] reminder)",
    "todos": "(todo|todos|to do|to dos|~todo's|~todas|~(to|two|2) (do|dos|do's|doss|dose|does|doors))",
    # A new one, and the words before and after it. Both models often mishear these: "Post it to do that says".
    "new_todo": "(add|create|make|post|write|save|~add it|~added|~had|~post it|~posted|~poster|~pose|~posed|~posed it) "
                "[a|another|~the] [new] (to do|todo|~(to|two|2|tooth) (do|due)) [item]",
    "saying": "(that says|to|for|called|saying|~it says|~this as)",
    "list": "((my|the|our) [to do|todo|shopping|grocery] (list|lists)|[my|the|our] {todos})",
    "read": "(read|read out|read back|read me|say|tell me|show me|list|what (is|are|was|were)|{ask_discord})",
    "ask": "(ask|~that is)",  # Whisper wrote "Ask the weather for Denver" as "That's the weather for Denver" on a Pi
    "ask_discord": "{ask} discord (for|to read|to read me|what (is|are|was|were))",  # it only reads; "tell Discord" posts
    "latest": "(last|latest|newest|recent|most recent)",
    "by": "[(from|by|posted by|sent by) {sender}]",
    "dismiss": "(never mind|nevermind|cancel (that|this|it|that request|my request)|forget (it|that|about it)|ignore that|scratch that)",
    "facts": "([some|the|any|more] (information|info|facts|details|article|page|entry) (about|on|for|of)|about)",
    "wikipedia": "(wikipedia|~wiki pedia|~wikipedia's)",
    "service": "(gemini|google|groq|~grok|~grock)",
    "asked": "(say|say to you|ask|ask you|ask for|tell you|request)",
    "request": "(request|requests|question|questions|command|thing i said)",
    "repeat": "(repeat|read back|play back|playback|say|tell me)",
}

COMMANDS = [
    # The light
    ("set_led", {"on": True}, [
        "(turn|switch|put) {light} on",
        "(turn|switch|put) on {light}",
        "{light} on",
    ]),
    ("set_led", {"on": False}, [
        "(turn|switch|put) {light} off",
        "(turn|switch|put) off {light}",
        "{light} off",
        "stop (pulsing|breathing|flashing) [{light}]",
    ]),
    ("flash_led", {}, ["(flash|blink) {light} {times}"]),
    ("pulse_led", {}, ["pulse {light} [{times}]", "make {light} pulse [{times}]"]),
    ("pulse_led", {"breathe": True}, ["breathe {light} [{times}]", "make {light} breathe [{times}]"]),

    # The ears
    ("wiggle_ears", {}, ["(wiggle|waggle|move|twitch|flap) [your|the] (ears|ear|~years)"]),

    # The volume
    ("set_volume", {}, [
        "[set|turn|change|put] {volume} [to|at] {percent}",
        "[set|turn|change|put] {volume} (up|down) (to|at) {percent}",  # "up 20" is not "to 20"
        "turn (up|down) {volume} (to|at) {percent}",
    ]),
    ("set_volume", {"change": "up"}, [
        "[turn] {volume} up",
        "turn up {volume}",
        "turn it up",
        "[speak|be] louder",
        "speak up",
        "(increase|raise) {volume}",
    ]),
    ("set_volume", {"change": "down"}, [
        "[turn] {volume} down",
        "turn down {volume}",
        "turn it down",
        "[speak|be] (quieter|softer)",
        "(decrease|lower|reduce) {volume}",
    ]),
    ("get_volume", {}, ["what is [the|your] [current] volume [level] [set to|at]", "how loud are you"]),

    # Timers
    ("set_timer", {}, [
        "[set|start|create] [a|an|the|my] [{label}] timer [for] {duration}",
        "[set|start|create] [a|an|the|my] {duration} [{label}] timer",
        "(set|start|create) (a|an|the|my) timer [for] {duration} (for [the]|called) {label}",
        "(set|start|create) (a|an|the|my) {duration} timer (for [the]|called) {label}",
    ]),
    ("cancel_timers", {}, ["(cancel|stop|clear|delete) {timer}"]),
    ("list_timers", {}, [
        "how (long|much time|much longer) (is|do i have) (left|remaining) [on {timer}]",
        "how (long|much time|much longer) [is] on {timer}",
        "(what|which) timers (are|do i have) (running|set)",
        "(list|check) {timer}",
    ]),

    # Date and time
    ("get_date_time", {"wanted": "time"}, [
        "what time is it [now|right now]",
        "what is the [current] time [now|right now]",
        "tell me the time",
    ]),
    ("get_date_time", {"wanted": "date"}, [
        "what (day|date) [of the week] is (it|today|it today)",
        "what is (the date|the day) [today]",
        "what is (today|today's date)",
        "tell me the date",
    ]),
    ("get_date_time", {"wanted": "both"}, [
        "what is the (date and time|time and date)",
        "what (day|date) and time is it",
    ]),

    # This device
    ("get_device_status", {"about": "temperature"}, [
        "how hot are you",
        "how hot is (the|your) (processor|cpu)",
        "what is (the|your) (processor|cpu) temperature",
        "what is your temperature",
    ]),
    ("get_device_status", {"about": "memory"}, [
        "how much [free] (memory|ram) is (free|left|available)",
        "how much [free] (memory|ram) do you have [free|left]",
    ]),
    ("get_device_status", {"about": "storage"}, [
        "how much [free] (disk space|storage|storage space|space) is (free|left|available|on this device)",
        "how much [free] (disk space|storage|storage space|space) do you have [free|left]",
    ]),
    ("get_device_status", {"about": "uptime"}, ["how long have you been (running|on|up)", "what is your uptime"]),
    ("get_device_status", {"about": "all"}, ["[what is] [the|your] [device] status [of (this|the|your) device]"]),

    # How it is set up
    ("get_setup", {"about": "speech_to_text"}, [
        "(what|which) [size] (whisper|moonshine|parakeet|speech|speech to text|speech recognition|listening) model ({using}|do you use)",
        "{about} (whisper|moonshine|parakeet|speech|speech to text|speech recognition) (model|setup|window|window size)",
        "how (big|large|long) is (your|the) [whisper|moonshine|parakeet|speech|listening|recording] (model|window)",
        "what size is (your|the) [whisper|moonshine|parakeet|speech|listening|recording] (model|window)",
        "(what|which) (window|window size|window sizes) ({using}|do you use)",
        "how long can (i talk|i speak|a request be|my request be|my requests be|a recording be)",
        "how do you (hear|understand) (me|speech)",
    ]),
    ("get_setup", {"about": "voice"}, [
        "(what|which) voice ({using}|is this|is that|do you use|do you have)",
        "what is your [current] voice [called]",
        "(describe|tell me about) your [current] voice",
        "(what|which) (voice|speaking|text to speech) (model|engine|software) ({using}|do you use)",
    ]),
    ("get_setup", {"about": "ai_model"}, [
        "(what|which) (ai|language|cloud|{service}) (model|models) ({using}|do you use)",
        "{about} (ai|language|cloud|{service}) (model|models)",
    ]),
    ("get_setup", {"about": "wake_phrase"}, [
        "{about} wake (word|phrase)",
        "(what|which) wake (word|phrase) ({using}|do you use)",
        "what do i say to wake you [up]",
    ]),
    ("get_setup", {"about": "timing"}, [
        "how (long|much time) did (that|it|that request|my last request|the last request|the last answer) take",
        "how (fast|quick|slow) (was that|are you|was the last request)",
        "what (is|was|are|were) (your|the) [last] (timing|timings|latency|response time|response times)",
        "how long do you take to (answer|respond|reply)",
        "(describe|tell me about) your [last] (timing|timings|response time|response times)",
    ]),
    ("get_setup", {"about": "all"}, [
        "[{about}] (setup|set up|configuration|config|settings)",
        "your [current] (setup|set up|configuration|config|settings)",
        "how are you [currently] (set up|setup|configured)",
        "(what|which) (models|model|software|setup|settings) ({using}|do you use)",
    ]),

    # Whether its services can be reached
    ("run_self_test", {}, [
        "(run|do|start|perform) [a|the|your] [quick|full] (self test|selftest|self check|system test|system check|diagnostic|diagnostics)",
        "[a] (self test|selftest|self check)",
        "(test|check) (yourself|your (connections|connection|integrations|services))",
        "are [all] your (connections|integrations|services) working",
    ]),

    # The weather
    ("get_weather", {"when": "now"}, [
        "[(what|how) is] [the] weather [like] [{day}] [{where}|for {place}] [{day}]",
        "how (hot|cold|warm) is it [{day}] [{where}] [{day}]",
        "what is the temperature {where} [{day}]",
        "{ask} [for] [the] weather [[about] {day}] [{where}|for {place}] [[about] {day}]",
    ]),
    ("get_weather", {"when": "today"}, [
        "(what|how) (is|will) the weather [{day}] (going to be|be) [like] [{day}] [{where}] [{day}]",
        "[what is] [the] [weather] forecast [{day}] [{where}|for {place}] [{day}]",
        "(will it|is it going to) (rain|snow) [{day}] [{where}] [{day}]",
        "(do|will) i need an umbrella [{day}] [{where}] [{day}]",
        "{ask} [the] weather (if it will|if it is going to|will it|is it going to) (rain|snow) [{day}] [{where}] [{day}]",
        "{ask} [the] weather for (the|a) forecast [{day}] [{where}|for {place}] [{day}]",
    ]),
    ("set_home", {}, ["(set|change) [my] home [town|city] to {place}"]),

    # Wikipedia
    ("look_up_topic", {"brief": True}, [
        "ask {wikipedia} (about|for) [{facts}] {topic}",
        "~that's {wikipedia} about [{facts}] {topic}",  # on a Pi, for "ask"
        "(search|check) {wikipedia} for [{facts}] {topic}",
        "(look|search) (on|in) {wikipedia} for [{facts}] {topic}",
        "(look|search) for [{facts}] {topic} (on|in) {wikipedia}",
        "(find|get|get me|find me) [{facts}] {topic} (on|in|from) {wikipedia}",
        "ask {wikipedia} (who|what) (is|was|are|were) {topic}",
        "ask {wikipedia} (who|what) {topic} (is|was|are|were)",
        "what does {wikipedia} (say|know) about {topic}",
        "tell me about {topic} (from|on|in|according to|using) {wikipedia}",
        "(who|what) (is|was|are|were) {topic} according to {wikipedia}",
    ]),

    # Reminders. The first that fits is used, so a time is looked for before a plain task.
    ("set_reminder", {}, [
        "{remind} in {after} (to|that|about) {task}",
        "{remind} (to|that|about) {task} in {after} [from now]",
        "in {after} {remind} (to|that|about) {task}",
        "{remind} {date} (to|that|about) {task}",
        "{remind} (to|that|about) {task} {date}",
        "{date} {remind} (to|that|about) {task}",
        "{remind} (to|that|about) {task}",
    ]),

    # Discord
    ("post_item", {"kind": "todo"}, [
        "(add|~and|~at|~ad|put) {text} (to|on|in) {list}",
        "{new_todo} [{saying}] {text} (to|on|in) discord",
        "{new_todo} [(to|on|in) discord] [{saying}] {text}",
    ]),
    ("post_item", {"kind": "note"}, [
        "(take|make|add|save|write|post) (a|another) [new] note [that says|that|to|saying|of] {text}",
        "take note [that|to|of] {text}",
        "note (that|to self) [that|to] {text}",
    ]),
    ("post_item", {"kind": "message"}, [
        "(post|send) [the message] {text} (to|on|in) discord",
        "(post|send) [a message] (to|on|in) discord [that says|that|saying] {text}",
        "tell discord [that] {text}",
        "~(sell|fell) discord [that] {text}",
        "~(post|posted|us) (to|a|the) (discord|discard) (that says|that|saying) {text}",
    ]),
    # Reading them back. One is read for "my last note", and a few for "my notes".
    *[("read_items", {**kind, **count}, phrases) for kind, one, many in (
        ({"kind": "todo"}, "(todo|to do) [item]", "({todos}|(todo|to do) items)"),
        ({"kind": "note"}, "note", "notes"),
        ({"kind": "message"}, "message", "messages"),
        ({}, "(post|discord post|item)", "(posts|discord posts|items|discord)"),
    ) for count, phrases in (
        ({"count": 1}, [f"{{read}} [my|the] {{latest}} {one} [on|in|from] [discord] {{by}}"]),
        ({}, [f"{{read}} [my|the] {{latest}} {{count}} {many} [on|in|from] [discord] {{by}}",
              f"{{read}} [my|the] {{count}} {{latest}} {many} [on|in|from] [discord] {{by}}",
              f"{{read}} (my|the) [{{latest}}] {many} [on|in|from] [discord] {{by}}",
              f"{{read}} {{latest}} {many} [on|in|from] [discord] {{by}}",
              f"(do i have|are there) any [new] {many} [on|in] [discord] {{by}}", f"what {many} (do i have|are there) {{by}}",
              f"{{ask}} discord for [any|any new|new] {many} {{by}}",
              f"{{ask}} discord (if|whether) (i have|there are) any [new] {many} {{by}}",
              f"{{ask}} discord what {many} (i have|there are|do i have|are there) {{by}}"]),
    )],
    ("read_items", {"kind": "todo", "count": 10}, ["{read} (on|in) {list} {by}", "read [me|out] [me] {list} {by}",
                                                 "{ask} discord (for|to read|to read me) {list} {by}"]),
    ("read_items", {"kind": "todo"}, ["{read} [the|my] {latest} {count} (items|things) (on|in|from) {list} {by}"]),
    ("read_items", {"count": 1}, ["what did i ({latest}|just) post [on|in|to] [discord]",
                                  "what did {sender} ({latest}|just) post [on|in|to] [discord]"]),
    ("read_items", {"kind": "message"}, ["any [new] messages {by}"]),

    # The last request and answer. "recall" is not a tool: local.py remembers them.
    ("recall", {"what": "request"}, [
        "what did you [just|last] (hear|hear me say|hear me ask)",
        "what (did|do) you think i [just|last] (said|asked)",
        "what did i [just|last] {asked}",
        "what have i just (said|asked)",
        "what (is|was) the last thing (i (said|asked)|you heard|you heard me say)",
        "what (is|was) (my|the) (last|previous) {request}",
        "{repeat} (my|the) (last|previous) {request}",
        "{repeat} (what|the last thing) (i|you) [just|last] (asked|heard)",
        "{repeat} (what|the last thing) i [just|last] said",
        "did you hear (me|that) [right|correctly|properly]",
    ]),
    ("recall", {"what": "answer"}, [
        "(say|repeat) (that|it) [again|one more time]",
        "repeat yourself",
        "{repeat} (what|the last thing) you [just|last] said",
        "what did you [just|last] say",
        "what (is|was) the last thing you said",
        "what (is|was) your [last|previous] (answer|reply|response)",
        "{repeat} (your|the) (last|previous) (answer|reply|response) [again]",
    ]),

    # Said after waking the assistant by mistake. "dismiss" is not a tool: local.py says
    # nothing. It also drops a request that ends with one of these: "Set a timer, never mind."
    ("dismiss", {}, ["[oh|no|actually] {dismiss}", "stop", "cancel", "nothing", "go away", "ignore me"]),

    # What is handled here. "say" is not a tool: the text is spoken as it is.
    ("say", {"text": HOW_TO_LOOK_UP}, [
        "how (do|can|would|should) (i|you) (look up|search|search for|find) (something|things|stuff|a topic|topics|articles|an article) (on|in|from|with|using) {wikipedia}",
        "how (do|can|would|should) (i|you) look (something|things|stuff|a topic|topics) up [(on|in|from|with|using) {wikipedia}]",
        "how (do|can|would|should) (i|you) (use|search|ask) {wikipedia}",
        "how does {wikipedia} work (here|on this device)",
        "what can (i|you) (look up|ask) (on|in|from) {wikipedia}",
        "can (i|you) (use|search|look things up on|look up things on|look stuff up on) {wikipedia}",
    ]),
    ("say", {"text": SUMMARY}, [
        "(what|which) (commands|requests|questions|things) (stay|are|are kept) (local|private|on {name}|on the device|here)",
        "what stays (local|private|on {name}|on the device|here)",
        "(what|which) (commands|requests|questions|things) (do not|never) (go to|leave|use) ({service}|{name}|the device)",
        "what can you do without (the internet|{service})",
        "what can you (do|handle) (locally|privately|yourself|by yourself)",
        "(what|which) (commands|requests|questions|things) can you (do|handle) (locally|privately|yourself)",
    ]),
]
