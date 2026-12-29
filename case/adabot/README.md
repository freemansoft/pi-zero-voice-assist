# Robot head with moving ears

[Back to the README](../../README.md)

This is a 3D-printed case for the assistant. Two small servos inside it move the antennas.
It changes [Adafruit's AdaBot case](https://www.printables.com/model/7218-adabot-google-aiy-voice-kit).
The program for the ears is on [another page](../../docs/hardware-tools.md#moving-ears).

**This model is also [on Printables](https://www.printables.com/model/1985920-adabot-google-aiy-voice-kit-with-servos).**

![The robot head from the front, with an antenna on each side and two blue servos inside](head-assembled.png)

This picture is from the 3D design. It leaves out the lids, the electronics and the wires.

## Files

| File | What | How many |
|---|---|---|
| `head.stl` | The head, with servo seats behind the ears | 1 |
| `hub-half.stl` | Half of a servo antenna mount adapter. Two halves wrap a servo's horn and hold an antenna | 4 |
| `head.step`, `hub-half.step` | The same shapes, to change in a CAD program | |

Get these from [Adafruit's page](https://www.printables.com/model/7218-adabot-google-aiy-voice-kit):

| File | What | How many |
|---|---|---|
| `av-earc.stl` | Antenna | 2 |
| `av-lid-btm-k.stl` | Bottom lid | 1 |
| `lid-top-30mm.stl` | Top lid, for a 30 mm button | 1 |

You don't need Adafruit's ear pins. The servo antenna mount adapters replace them.
Below, we just call them adapters.

## Parts to buy

| Part | How many |
|---|---|
| SG90-style servo, with its straight double horn | 2 |
| M2 × 12 mm countersunk screw | 4 |
| M2 nut | 4 |
| 2 × 6 mm pan head self-tapping screw | 2 |
| 3-pin header, if the HAT's servo headers are bare holes | 2 |

The ears need a Pi with [1 GB of memory or more](../../README.md#memory).

## Measure your servos first

SG90 copies differ. We drew the head and adapters for these sizes:

| Size | mm |
|---|---|
| Servo body | 22.7 × 12.2 |
| Between the servo's screw holes | 27.8 |
| Top of the body to the tabs | 4.3 |
| Thickness of the horn's arms | 1.5 |
| Round middle of the horn, across | 7 |
| Behind the horn's arm, to the servo's round top | 2.9 |

The servos reach to 23 mm from the middle of the head. Check that your speaker and button leave room.

## Print

| Part | Which side down | Supports |
|---|---|---|
| Head | Bottom | None |
| Adapter half | The flat split side | None |

- **Both files are already the right way up.**
- **Print the adapter halves first,** and try them on a horn.
- **The top of the wide port opening** is a 49 mm bridge. It may sag a little.

## Build

Wear eye protection when you cut the horns.

1. Put each servo in its seat, with its shaft out through the ear.
2. Fix it with two M2 × 12 screws from outside, and nuts inside.
3. Shut the Pi down and unplug it. Plug the servos into [servo headers 2 and 4](../../docs/hardware-tools.md#servo-and-driver-headers).
4. Match the wires to the labels on the HAT. Orange is the signal, red is 5 V and brown is ground.
5. Cut both arms of each horn 8 mm from the middle.
6. Close two adapter halves around each horn. The horn's flat face goes toward the peg.
7. Start the Pi, and [hold the servos in the middle](../../docs/hardware-tools.md#check-the-ears).
8. Push each adapter onto its shaft, with the horn's arms straight up and down.
9. Fit a 2 × 6 mm screw through each adapter. Stop when it is snug, because the shaft is plastic.
10. Press the antennas onto the pegs. They hold the adapter halves shut.
11. Move one ear at a time. Stop if it buzzes or rubs.
12. Shut the Pi down. Move the electronics in, and snap on the lids.

Don't turn an adapter by hand. That can strip the servo's gears.

This cut through both ears shows how the parts fit together. The servos are blue, the horns are white
and the adapters are orange.

![A cut through the head, with a servo, horn, adapter and antenna on each side](head-cut-through.png)

## What has been tried

- **We printed and built one set** on 26 December 2026. "Wiggle your ears" worked.
- **The voltage was not too low** in [the check](../../docs/hardware-tools.md#check-the-ears). That was on a Pi 3.
- **We haven't tested** how long the parts last.

## License

| Files | License |
|---|---|
| `head.stl`, `head.step`, and the three pictures of the head | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `hub-half.stl`, `hub-half.step` | [MIT](../../LICENSE), like the program |

We adapted the head from `av-headh.stl` in "Adabot Google AIY Voice Kit" by Adafruit. That is
[on Printables](https://www.printables.com/model/7218-adabot-google-aiy-voice-kit), under CC BY 4.0. Adafruit
has not endorsed this version. These are the changes:

- We redrew it as a CAD model.
- It has seats and screw holes for two servos.
- The ear sockets are wider, and the rings around them are cones.
- The wide port opening has slanted top corners.

The pictures also show Adafruit's antenna, `av-earc.stl`. We didn't change its shape.
