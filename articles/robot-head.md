# I modified an existing 3D-printed design with just four prompts

I find out something new about Claude every week. This week I took somebody else's 3D-printed design, told Claude what I wanted changed, and printed the result. It took four short prompts and about 16 minutes of Claude's time. One of the new parts didn't work the first time, and fixing it turned out to be a single prompt's worth of work. I don't know anything about serious 3D modeling, but apparently Claude does.

There are thousands of free designs out there that are almost what you want. Usually all you get is an STL file, which is just the outside surface of the shape. That's easy to print and hard to change, unless you know your way around a CAD program. I don't, and I didn't need to.

![The finished robot head on a desk, printed in white, with two black antennas and a green button on top](images/robot-head.jpg)

## The robot

I'm building a voice assistant from an old Google AIY Voice Kit. It's a Raspberry Pi with a board on top that adds a speaker, two microphones and a big arcade button. Adafruit published a [3D-printed case](https://www.printables.com/model/7218-adabot-google-aiy-voice-kit) for it that looks like the head of their robot, AdaBot.

The antennas on that case are glued on. I wanted them to wiggle, and that takes a small servo behind each antenna. There's plenty of room inside the head, but nowhere to mount anything. I planned to use a knife and hot glue. My son looked at me like I was broken and asked why I didn't just have Claude do it. I started with just the original STL.

## Prompt 1: make room for servos

> can you modify the head piece so that we could mount servos so that the servo shafts come out thrugh the ear depressions. Then I can mount the antenna on servos and wiggle the antenna

Half a minute later I added "sg90 style small servos". That was the whole specification, typo included.

Eight minutes later I had a new head. Claude had measured Adafruit's part and redrawn it as a proper CAD model, one that can be changed. Behind each ear it added a fitted seat for the servo, with screw holes. The shaft comes out in the center of the ear.

It also designed a new part that I hadn't thought about: a small hub that connects the servo to the antenna.

## Prompt 2: tell me how to build it

> Add the steps

This one was just me saying yes. Claude offered to write the instructions, and two minutes later I had printing, wiring and assembly steps.

They weren't just text. Claude gave me a 3D view of the whole design that I could turn around, and animations that showed how the parts go together. There were even buttons to wiggle the antennas on screen. I can't read a CAD file, but I could look at all that and decide if the design made sense before I printed anything.

## Prompt 3: no supports, please

> could you change the slope of the ear rings on the main piece so that no supports are needed

The rings around the ears were rounded domes, which need supports to print. Claude turned them into 45° cones.

It also found another spot that would have needed supports, the top of a wide opening on one side, and slanted its corners. I hadn't asked for that. It told me what it had done and why, and I kept it.

Here is the design from behind, with the back cut away to show the servos in their seats:

![The head from behind, cut open, with a blue servo bolted inside each side wall and an antenna outside](../case/adabot/head-servos.png)

I printed the head, and the servos fit. I never would have gotten that right myself.

Here they are in the finished head, with the speaker, the Pi and the Voice HAT:

![The open head from above. A blue servo sits against each side wall, next to the speaker and the Voice HAT. The lid beside it holds the button and the microphone board](images/robot-head-inside.jpg)

I recorded this video at that point, on Christmas Day. It shows Claude's 3D model, the printed head and the servos in their seats:

**[VIDEO: Claude modified my 3D printed model so its robot antenna can wiggle](https://youtu.be/3CJW3Fd8xN4)**

I say "three prompts" in the video. That was true when I recorded it. Then I tried to attach the antennas.

## The part that didn't work

Here is the first hub. The antenna presses onto the peg on top. The servo's plastic arm, called a horn, drops into the slot underneath.

![Four views of the first hub, a single piece with a slot for one servo arm](../case/adabot/hub-first-version.png)

On screen it was fine. It printed fine too. But the only thing holding the horn in that slot was glue, and I couldn't find a glue that worked.

The 3D model couldn't show me that. I had to have the parts in my hands.

## Prompt 4: hold it mechanically

> the antenna hub should have been different. It should be made to support double armed horns to get more contact area for glue and maybe screw holes. The other piece is that there could be a version of the antena hub with a smaller hole down th emiddle and then a longer screw could mechanically couple the horn to the antenna hub

This is the longest of the four prompts, and the only one that suggests how the part should work. By then I knew what was wrong with it.

Claude took the idea further than I had. Instead of a better place to put glue, it split the hub in half:

![Four views of one half of the new hub, with a slot running right across it](../case/adabot/hub-half.png)

Two of these close around a double-armed horn, with plastic on both sides of it. The antenna then presses over the peg and holds the halves together. A longer screw down the middle clamps it all to the servo. There's no glue anywhere.

Both halves are the same shape, so it's one file, printed four times.

It was a tight fit, and I had my doubts. While it was printing I asked Claude if there was really enough room. It listed the gaps, the tightest being 0.7 mm, and told me what to measure on my own servos. The hub fit.

My first prompt was just before noon. By the next morning, the antennas were wiggling. The code that moves them is another story.

## What I learned

**Starting from an existing design kept the prompts short.** Claude had the original part to measure, so I only had to say what I wanted to be different. I never described the head, and the parts I didn't mention stayed as Adafruit made them, apart from those slanted corners.

**Claude did the geometry, and I did the testing.** It got the servo seats and screw holes right without my help. It didn't know that the glue wouldn't hold. I found that out with a printed part, and one more prompt fixed it.

**Print the small part first.** The hubs take about 3 grams of plastic. The head and antennas take about 70. Claude's own instructions said to start with the hubs, and that's good advice for any design that nobody has built yet.

## Make your own

Everything is in the [AdaBot case folder](https://github.com/freemansoft/pi-zero-voice-assist/tree/main/case/adabot) on GitHub, with the parts list and build steps:

- [The head](https://github.com/freemansoft/pi-zero-voice-assist/blob/main/case/adabot/head.stl)
- [The hub half](https://github.com/freemansoft/pi-zero-voice-assist/blob/main/case/adabot/hub-half.stl), which you print four times. The instructions call it a "servo antenna mount adapter"
- [The first hub](https://github.com/freemansoft/pi-zero-voice-assist/blob/main/case/adabot/hub-first-version.stl), if you want to see what didn't work
- [All four prompts](https://github.com/freemansoft/pi-zero-voice-assist/blob/main/case/adabot/prompts.md), with their times

The model is also [on Printables](https://www.printables.com/model/1985920-adabot-google-aiy-voice-kit-with-servos).

GitHub shows the STL files in 3D, so you can turn them around in your browser. Small servos vary from maker to maker, so measure yours before you print.

The antennas and lids are Adafruit's originals. Get those from [their page](https://www.printables.com/model/7218-adabot-google-aiy-voice-kit). My head and its picture are adapted from their "Adabot Google AIY Voice Kit" and shared under the same license, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Adafruit hasn't endorsed this version.
