# Discord

[Back to the README](../README.md#post-to-discord)

The assistant can post to-dos, notes and messages to a Discord channel. It can read them back.

- **To post,** it uses a **webhook**: a secret web address for one channel. Steps 1 to 4 set
  that up.
- **To read,** it needs a **bot** of yours in the channel. That is [step 5](#5-let-the-pi-read-the-channel),
  and is optional.

[Setting it up](#set-it-up) is at the end.

## Ask for your posts

| Say | It reads |
|---|---|
| "What are my last three to-dos?" | The latest three `todo:` posts |
| "What's on my list?" | Up to ten `todo:` posts |
| "Read my last five notes" | The latest five `note:` posts |
| "What was my last note?" | One `note:` post |
| "Ask Discord for my last note" | The same. "Ask Discord" works for most of these |
| "Any messages?" | The latest three `message:` posts, and posts with no tag |
| "What did I last post?" | The latest post of any kind, by anyone |
| "Read the last ten posts" | The latest ten of any kind |
| "What are the last three to-dos from sparky2?" | The latest three `todo:` posts from [that device](#more-than-one-device) |

- **"Ask Discord" only reads.** To post a message, say "Tell Discord".
- **Newest first.** You get three unless you say how many, and ten at most. The assistant
  cuts a long answer short.
- **To finish an item,** react to it with ✅ in Discord, or delete it. The assistant then skips it.
  It also skips posts that you cross out with `~~`.
- **What you or a bot write** in the channel counts too. Without a tag, it is a message.
- **It looks back** through the latest 500 posts.
- **The Pi doesn't save the posts.** The assistant asks Discord each time, so this needs the network.
- **No AI service gets the posts.** One may have to work out your wording. Then it only
  learns that you want to hear them.
- **The log on the Pi** includes what the assistant read out, until the Pi reboots.

## More than one device

Devices can share one webhook. Each post appears under its Pi's hostname, such
as `sparky` or `sparky2`.

- **Give each Pi its own hostname.** You choose it when you write the card.
- **Set up each Pi** with the same webhook URL and bot token. Name the Pi at the end:

  ```bash
  scripts/setup-discord.sh zap@sparky2
  ```

  ```bash
  scripts/setup-discord-reading.sh zap@sparky2
  ```

To hear the posts from one sender, add "from" and the name:

| Say | It reads |
|---|---|
| "Read the last five posts from sparky2" | Only what `sparky2` posted |
| "Any messages from Sam?" | Only what Sam wrote, by username or display name |
| "Read the last three notes from this device" | Only what this Pi posted |
| "What did sparky2 last post?" | One post, of any kind |

- **Without a name,** you hear everyone's posts. "My to-dos" means everyone's too.
- **"Sparky two" finds `sparky2`.** Capitals, spaces and hyphens don't matter.
- **Older posts** have the webhook's own name, so "from sparky" may not find them.
- **The name is a label, not proof.** Anyone with the URL can post under any name. To be
  sure, give each device its own webhook in the same channel.
- **Discord refuses some names,** such as any with "discord" in them. Those posts appear under
  the webhook's own name.

## What the posts look like

Each post is one line: a tag, a colon, a space, and the item. There are only three tags:

| Tag | Used for | Say, for example | Posted |
|---|---|---|---|
| `todo:` | Something for a list | "Add milk to my list", "Add milk to my todos", "Post a to-do that says call Sam" | `todo: Milk` |
| `note:` | Something to remember | "Take a note, the plumber comes Tuesday", "Note to self, buy stamps" | `note: The plumber comes Tuesday` |
| `message:` | Anything else to post | "Tell Discord I'm home", "Post dinner is ready to Discord" | `message: Dinner is ready` |

These wordings skip the AI service, with your own words in place of the dots:

| Tag | Wordings |
|---|---|
| `todo:` | "Add … to my list", "… to my todos" or "… to my shopping list". "… to the grocery list". "Put … on my list". "Remind me to …", without a time. "Add a to-do: …" or "Create a to-do to …". "Post a to-do that says …" |
| `note:` | "Take a note, …" or "Take note, …". "Make a note to …" or "Add a note that …". "Post a note that says …". "Note that …" or "Note to self, …" |
| `message:` | "Tell Discord …", "Post … to Discord" or "Send … to Discord". "Send a message to Discord saying …" |

With any other wording, the AI service chooses the tag and may tidy the text.

If you write a bot to read them:

- **Split at the first colon only.** The item can have colons too.
- **The sender** is in `author.username`. It is the Pi's hostname.
- **Tags are in lower case.** The item starts with a capital letter, and has up to 1,500
  characters.
- **All lists use `todo:`.** "My shopping list" and "my list" look the same.
- **The time is when Discord got the post.** That can be later than when you said it.
- **An item can arrive twice** if the network drops at the wrong moment. Your bot should
  cope with a repeat.
- **Allow this webhook.** Many bots ignore posts from webhooks.
- **Mentions,** such as @everyone, notify nobody.
- **The set-up test** posts `message: Your voice assistant can post here.`

## If Discord can't be reached

Items wait on the Pi, in `~/.config/voice/waiting-discord`. The assistant tries again within 15
minutes, in the same order. A restart doesn't lose them.

## How it works

### Posting

The Pi saves each item before sending it. The oldest goes first, so they stay in order.

```mermaid
flowchart TB
    ask(["post_item, or set_reminder<br/>with no time"])
    check{"Webhook URL saved?<br/>discord_webhook.py"}
    none(["The Pi saves nothing"])
    save["Save the item<br/>waiting-discord"]
    send["Send the oldest item<br/>outbox.py"]
    discord["Discord webhook"]
    posted(["Posted: removed<br/>from the file"])
    dropped(["Dropped: removed<br/>from the file"])
    wait["Keep it, and wait"]
    boot(["The service starts"])
    ask --> check
    check -->|"no"| none
    check -->|"yes"| save
    save --> send
    send -->|"POST"| discord
    discord -->|"accepted"| posted
    discord -->|"HTTP 400:<br/>refused"| dropped
    discord -->|"no answer, or<br/>another error"| wait
    wait -->|"1 s, then 60 s,<br/>doubling up to 15 min"| send
    boot -->|"items are waiting"| send
    posted -->|"more are waiting: 1 s"| send
    dropped -->|"more are waiting"| send
    classDef cloud fill:#fde7c8,stroke:#b86e00,color:#000
    class discord cloud
```

- **The shaded box** is the only part outside the Pi.
- **After a post,** the next item goes 1 second later.
- **Only HTTP 400 drops an item.** Any other failure keeps it, such as a deleted webhook.
- **At most 200 items wait.** After that, the Pi doesn't save new ones.
- **At start,** the service sends what is still waiting.

### Reading

The webhook URL tells the reader which channel to read. That step doesn't send the bot's token.

```mermaid
sequenceDiagram
    actor You
    participant Tools as tools.py
    participant Reader as discord_reader.py
    participant Discord
    You->>Tools: "What are my last three to-dos?"
    Tools->>Reader: latest(3, "todo", any sender)
    Reader->>Discord: GET the webhook URL, with no bot token
    Discord-->>Reader: the webhook's channel
    loop Up to 5 pages, until it has 3
        Reader->>Discord: GET 100 messages, with the bot token
        Discord-->>Reader: messages, newest first
        Note over Reader: Keep the todo posts,<br/>from the sender if named.<br/>Skip the ones marked done
    end
    Reader-->>Tools: 3 posts
    Note over Tools: Saves nothing
    Tools->>You: The Pi speaks them
```

- **`local.py` or the AI model** chooses the tool, as for any request.
- **If the model chose it,** the Pi only tells it "Read aloud to the user."
- **The Pi doesn't ask the model again,** so it can't add to the answer.

## Where the code is

| File | Does |
|---|---|
| `voice/discord_webhook.py` | Checks the URL, and sends one item to Discord |
| `voice/discord_reader.py` | Reads the channel through the bot |
| `voice/outbox.py` | Holds the tags (`KINDS`), saves items, and tries again |
| `voice/commands.py` | Has the wordings |
| `~/.config/voice/discord` on the Pi | Holds the URL |
| `~/.config/voice/discord-bot` on the Pi | Holds the bot's token |

To use another service, copy `discord_webhook.py` and change how it sends. Then put it in
place of `Discord()` in `voice/tools.py`. The outbox does the rest.

## If something goes wrong

| Problem | Do this |
|---|---|
| "That is not a Discord webhook URL" | Copy it again. It starts with `https://discord.com/api/webhooks/` |
| "Discord answered 404" or "401" | The webhook is gone, or part of the URL is missing. Copy it again, or make a new one |
| The assistant says that Discord isn't set up | Run `scripts/setup-discord.sh` |
| The assistant says that it will post later | Check the Pi's network. The [log](../README.md#now-that-it-is-a-service) has the reason |
| "It needs a bot" | Do [step 5](#5-let-the-pi-read-the-channel) |
| "Discord is hiding the words" | Turn on **Message Content Intent**, on the bot's page |
| "The bot isn't allowed to read that channel" | Add the bot to the server, and to the channel if it is private |
| "Discord didn't accept the bot's token" | Click **Reset Token**, and run the script again |
| Someone else has the token | Click **Reset Token**. The old one stops working. Then run the script again |
| Someone else has the URL | Delete the webhook in Discord, make a new one, and run the script again |

## Set it up

Discord may change its menus, so names can differ a little.

### 1. Create a server, only if you don't have one

**Already have a server that you own or manage? Go to
[step 2](#2-create-a-channel).** Otherwise, make one. It's free.

1. Open the Discord desktop app, or log in at <https://discord.com> in a browser.
2. Click **+** (Add a Server) in the bar on the far left.
3. Choose **Create My Own**, then **For me and my friends**.
4. Enter a name, such as "Home", and click **Create**.

### 2. Create a channel

This is optional. A new server has a `#general` channel, which works too.

1. Click **+** next to **Text Channels**.
2. Choose **Text**.
3. Enter a name, such as `voice-inbox`.
4. If other people use the server, turn on **Private Channel**.
5. Click **Create Channel**.

### 3. Copy the webhook URL

1. Hover over the channel, and click the gear (**Edit Channel**).
2. Choose **Integrations**, then **Webhooks**.
3. Click **New Webhook**, or **Create Webhook**.
4. Click the new webhook to open it. Discord gives it a name, such as "Captain Hook".
5. Click **Copy Webhook URL**.

The webhook's own name doesn't matter. Each post appears under the
[name of the device](#more-than-one-device) that sent it.

**Keep the URL secret.** Anyone who has it can post to your channel. Don't put it in this
repository or in a chat.

### 4. Give it to the Pi

Run these on the Mac, from the project folder. The first copies the program to the Pi:

```bash
scripts/deploy-program.sh zap@sparky
```

This asks for the URL, and doesn't show it as you paste. Then it posts a test message:

```bash
scripts/setup-discord.sh zap@sparky
```

Restart the service if you copied new code. This clears any timers:

```bash
ssh -t zap@sparky "sudo systemctl restart voice"
```

Now say "Hey Jarvis", then "Add milk to my list". `todo: Milk` should appear in the channel.
The assistant reads the item back, so that you can catch a mishearing.

To change the URL, run `scripts/setup-discord.sh` again. That needs no restart.

### 5. Let the Pi read the channel

This is optional. A webhook can only post, so reading needs a bot. It's free.

1. Open <https://discord.com/developers/applications>, and click **New Application**. Enter
   a name, such as "Voice reader".
2. Choose **Bot** on the left.
3. Turn on **Message Content Intent**, and save. Without it, Discord hides the words.
4. Click **Reset Token**, and copy the token. **Keep it secret,** like a password.
5. Run this on the Mac, and paste the token when asked:

   ```bash
   scripts/setup-discord-reading.sh zap@sparky
   ```

6. Open the link that it prints, and add the bot to your server. It only asks to see
   channels and read their history.
7. If the channel is private, add the bot under **Edit Channel**, then **Permissions**.
8. Press Return in the script. It checks that the bot can read.

Now say "Hey Jarvis", then "What are my last three to-dos?" The service needs no restart,
unless you copied new code.
