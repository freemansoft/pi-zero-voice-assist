# Set up Discord

[Back to the README](../README.md#post-to-discord)

Sparky can post to-dos, notes and messages to a Discord channel. It doesn't read the channel.

It posts through a **webhook**: a secret web address for one channel. You don't need an
API key or a bot. Discord may change its menus, so names can differ a little.

## 1. Create a server, only if you don't have one

**Already have a server that you own or manage? Go to
[step 2](#2-create-a-channel).** Otherwise, make one. It's free.

1. Open the Discord desktop app, or log in at <https://discord.com> in a browser.
2. Click **+** (Add a Server) in the bar on the far left.
3. Choose **Create My Own**, then **For me and my friends**.
4. Enter a name, such as "Sparky", and click **Create**.

## 2. Create a channel

This is optional. A new server has a `#general` channel, which works too.

1. Click **+** next to **Text Channels**.
2. Choose **Text**.
3. Enter a name, such as `sparky-inbox`.
4. If other people use the server, turn on **Private Channel**.
5. Click **Create Channel**.

## 3. Copy the webhook URL

1. Hover over the channel, and click the gear (**Edit Channel**).
2. Choose **Integrations**, then **Webhooks**.
3. Click **New Webhook**, or **Create Webhook**.
4. Click the new webhook to open it. Discord gives it a name, such as "Captain Hook".
5. Rename it if you like, for example to "Sparky". Posts appear under this name.
6. Save any changes, then click **Copy Webhook URL**.

**Keep the URL secret.** Anyone who has it can post to your channel. Don't put it in this
repository or in a chat.

## 4. Give it to sparky

Run these on the Mac, from the project folder. The first copies the program to the Pi:

```bash
scripts/deploy.sh
```

This asks for the URL, and doesn't show it as you paste. Then it posts a test message:

```bash
scripts/setup-discord.sh
```

Restart the service if you copied new code. This clears any timers:

```bash
ssh -t zap@sparky "sudo systemctl restart voice"
```

Now say "Hey Jarvis", then "Add milk to my list". `todo: Milk` should appear in the channel.
Sparky reads the item back, so that you can catch a mishearing.

To change the URL, run `scripts/setup-discord.sh` again. That needs no restart.

## What the posts look like

Each post is one line: a tag, a colon, a space, and the item. There are only three tags:

| Tag | Used for | Say, for example | Posted |
|---|---|---|---|
| `todo:` | Something for a list | "Add milk to my list", "Add milk to my todos", "Add a to-do: call Sam" | `todo: Milk` |
| `note:` | Something to remember | "Take a note, the plumber comes Tuesday", "Note to self, buy stamps" | `note: The plumber comes Tuesday` |
| `message:` | Anything else to post | "Tell Discord I'm home", "Post dinner is ready to Discord" | `message: Dinner is ready` |

These wordings skip Gemini, with your own words in place of the dots:

| Tag | Wordings |
|---|---|
| `todo:` | "Add … to my list", "… to my todos", "… to my shopping list" or "… to the grocery list". "Put … on my list". "Remind me to …", without a time. "Add a to-do: …" or "Create a to-do to …" |
| `note:` | "Take a note, …", "Take note, …", "Make a note to …" or "Add a note that …". "Note that …" or "Note to self, …" |
| `message:` | "Tell Discord …", "Post … to Discord", "Send … to Discord" or "Send a message to Discord saying …" |

Common mishearings of "to-dos" work too, such as "todas". With any other wording, Gemini
chooses the tag and may tidy the text.

If you write a bot to read them:

- **Split at the first colon only.** The item can have colons too.
- **Tags are in lower case.** The item starts with a capital letter, and has up to 1,500
  characters.
- **All lists use `todo:`.** "My shopping list" and "my list" look the same.
- **The time is when Discord got the post.** That can be later than when you said it.
- **An item can arrive twice** if the network drops at the wrong moment, so cope with a
  repeat.
- **Allow this webhook.** Many bots ignore posts from webhooks.
- **Mentions,** such as @everyone, notify nobody.
- **The set-up test** posts `message: Your voice assistant can post here.`

## If Discord can't be reached

Items wait on the Pi, in `~/.config/voice/waiting-discord`. Sparky tries again within 15
minutes, in the same order. A restart doesn't lose them.

## Where the code is

| File | Does |
|---|---|
| `voice/discord_webhook.py` | Checks the URL, and sends one item to Discord |
| `voice/outbox.py` | Holds the tags (`KINDS`), saves items, and tries again |
| `voice/commands.py` | Has the wordings |
| `~/.config/voice/discord` on the Pi | Holds the URL |

To use another service, copy `discord_webhook.py` and change how it sends. Then put it in
place of `Discord()` in `voice/tools.py`. The outbox does the rest.

## If something goes wrong

| Problem | Do this |
|---|---|
| "That is not a Discord webhook URL" | Copy it again. It starts with `https://discord.com/api/webhooks/` |
| "Discord answered 404" or "401" | The webhook was deleted, or part of the URL is missing. Copy it again, or make a new one |
| Sparky says that Discord isn't set up | Run `scripts/setup-discord.sh` |
| Sparky says that it will post later | Check the Pi's network. The [log](../README.md#now-that-it-is-a-service) has the reason |
| Someone else has the URL | Delete the webhook in Discord, make a new one, and run the script again |
