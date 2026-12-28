# The prompts that made the moving ears

[Back to the head](README.md)

**These four prompts are the only ones that we used to redesign the case.** They turned Adafruit's AdaBot head into
one with moving ears. The only other input to the design was two short replies, shown with prompts 1 and 3.

These are notes for an article. We used Claude Code, with the Opus 5.6 model. The prompts are word for word, with
their typos. Times are US Eastern.

## Before the first prompt

Claude already had two things from earlier in the same conversation:

- **The original part,** `av-headh.stl`, from Adafruit's design. We had given it to Claude for another idea, a display.
- **The servo pins.** We had already worked out which of the HAT's headers could drive servos.

## The four prompts

| | When | Claude's time | What it made |
|---|---|---|---|
| 1 | 25 December 2026, 11:59 am | 8 minutes | The new head, and the first servo antenna mount adapters |
| 2 | 12:10 pm | 2 minutes | The build steps |
| 3 | 12:14 pm | 2 minutes | A head that prints without supports |
| 4 | 11:58 pm | 4 minutes | The servo antenna mount adapters that we use now |

### 1. Put servos in the head

> can you modify the head piece so that we could mount servos so that the servo shafts come out thrugh the ear depressions.  Then I can mount the antenna on servos and wiggle the antenna

Half a minute later, while Claude was working, we added:

> sg90 style small servos

Claude redrew the head as a CAD model, with a servo seat behind each ear. It widened the ear sockets from 12 mm to
18.4 mm. It also designed the servo antenna mount adapters, which join each antenna to its servo.
Those needed glue to hold the servo's horn.

That first version is `hub-first-version.stl`. It is only here for the article, so don't print it for a build.
We exported it later, from the saved source of the first design.

### 2. Ask for the steps

> Add the steps

Claude had offered to write these, and this is the label of the button it showed.
They cover measuring, printing, wiring and building.

### 3. Remove the supports

> could you change the slope of the ear rings on the main piece so that no supports are needed

Claude changed the round ear rings into cones with a 45° slope. It also slanted two corners of the wide port opening,
which we hadn't asked for. It told us, and we answered "Keep them".

### 4. Redesign the servo antenna mount adapters

> the antenna hub should have been different.  It should be made to support double armed horns to get more contact area for glue and maybe screw holes.  The other piece is that there could be a version of the antena hub with a smaller hole down th emiddle and then a longer screw could mechanically couple the horn to the antenna hub

We had printed the first version, but we couldn't find a glue that worked. That is why we asked for a second one.

The prompt calls the servo antenna mount adapter an "antenna hub". Claude split each one into two halves that wrap
the servo's horn. The antenna holds them shut, so they need no glue. A longer screw through the middle holds the
adapter to the servo, as we had suggested.

## What else we said

These messages didn't change the design:

| What we said | What came of it |
|---|---|
| "I don't see the angled opening changes in the build it tab" | We were looking at the other side of the head |
| "printing now but do we really think there is enough room for the clamshell" | Claude listed the gaps, and four sizes to measure |
| "that worked fine" | The servo antenna mount adapters fitted |
| "I just tested with "watch my ears" and they work" | The ears moved, at 9:18 am on 26 December |

## What the count leaves out

- **The program for the ears** came from other prompts.
- **So did** the test script, and copying the files into this folder.
- **Claude's time** doesn't include printing, building or our own thinking.
