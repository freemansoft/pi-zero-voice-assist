# Build the Voice HAT version

[Back to the case notes](README.md)

![The finished case, with a red front and a button on top](pictures/front.png)

This case turns a Raspberry Pi 400 and a Google AIY Voice Kit v1 into one voice device. The pictures on this
page are from the 3D design. They leave out the screws.

**We haven't built this version yet.** We assembled an earlier one, which used screws in place of the clips.
So try each clip before any electronics go in.

## What you need

**Parts**

- A Raspberry Pi 400 with its own power supply, and a memory card or USB drive
- From the voice kit: the Voice HAT, microphone board, speaker, arcade button and their cables
- A 40-pin extension cable with a socket on one end and pins on the other, such as Adafruit 4823
- Six M3 x 8 mm pan head screws for plastic
- Eight M2.5 x 6 mm screws for plastic, with heads up to 1.8 mm high
- Four of the Pi 400's own small screws
- Four stick-on rubber feet, 12.7 mm across
- Thin foam tape, and three small cable ties
- A spare soft thermal pad, as thick as the gray one in your Pi 400

**Tools**

- A small Phillips screwdriver
- A thin plastic pry tool, or a guitar pick
- A multimeter that beeps
- The tools for [cutting the plate](cutting-the-plate.md#what-you-need)

## 1. Check the ribbon cable

1. Measure the ribbon between its connectors. The design uses 170 mm, and 150 to 170 mm should fit.
2. Check that the ribbon leaves both plugs sideways, at a right angle to the pins.

**Don't use a cable with two sockets and a pin strip.** It swaps the two rows of pins. That can put 5 V on a 3.3 V pin.

## 2. Take the Pi 400 apart

1. Turn on SSH first, because the Pi will have no keyboard later.
2. Shut it down, unplug everything, and take out the memory card.
3. Work a thin plastic tool around the seam to free the clips. Go slowly, because they can snap.
4. A short ribbon joins the keyboard to the board. Open its latch before you lift the keyboard away.
5. Touch bare grounded metal. From now on, hold the board by its edges.
6. Undo the small screws in the metal plate, and keep them.
7. Lift the plate straight up. If its gray pad sticks, twist gently, and don't pry against the chips.

## 3. Print the parts

Print the board rail first, and try it on the board. The README has the [files](README.md#files-to-print) and the
[print settings](README.md#print-settings).

- Print the rail and the two spacer rings in PETG, since they hold the warm metal plate.
- Print the body face down, with a 5 mm outer brim. Trim the brim off cleanly, because the panel fits inside that rim.
- Before you print the panel, put the button and microphone plugs in the HAT.
- Measure from the front of the HAT to the highest point of those wires. It should be at most 18 mm.

## 4. Cut the metal plate

Follow [Cut the Pi 400's metal plate](cutting-the-plate.md). It has a template to print.

## 5. Try the clips

1. Tilt the panel's top toward you, and set its four bottom tabs into the grooves in the floor.
2. Press along the top edge, near one tab at a time, until all four click.
3. To take the panel out, push its top outward from inside, near one tab at a time. A wooden spoon helps.
4. Press the back cover on until it clicks.
5. To open it, twist a coin in the notch in its lower edge.

If a click is too loose or too stiff, [change that clip's size](README.md#clips) and print that part again.

## 6. Check pin 1 with a meter

Connect no power until step 11.

1. Push the cable's socket onto the Pi's 40 pins, and its pins into the loose Voice HAT.
2. Find the Pi's pin 1. It is at the end nearer the memory card slot, in the row away from the board.
3. Hold the HAT with its front toward you and the 40 pins along the top. Pin 1 is at the left end of the lower row.
4. Put the cable's marked wire at pin 1 on both ends.
5. Set the meter to beep, and touch pin 1 on both boards. It should beep.
6. Move to the HAT's pin 2, just above its pin 1. It must stay silent.
7. If either test fails, turn one plug around or change the cable. Then test again.
8. Pull both plugs off straight.

## 7. Fit the button

1. Take the lamp holder off the button.
2. Drop the button into the hole in the body's top. Turn its nut on from inside until it is snug.
3. Leave the lamp holder off, because its cable has to reach the HAT first.

## 8. Fill the front panel

![The back of the panel, with the speaker and the microphone board](pictures/panel-speaker-microphones.png)

1. Lay the panel face down on a soft cloth.
2. Put foam tape on the low ring around the speaker's grille.
3. Set the speaker on its four posts. The corner where its wires leave goes low, and nearest the HAT's posts.
4. Drive in four M3 x 8 mm screws until they are just snug. Longer ones could break through the front.
5. Put a small foam ring behind each of the two microphone holes, with its middle open.
6. Set the microphone board on its posts, with its plug facing you. Fasten it with four M2.5 screws.
7. Push in the microphone cable.

Wire the HAT while it is still loose:

1. Lay it beside the panel, front up, with its 40 pins toward the microphone board.
2. Push in the button cable's plug, then the microphone cable's plug beside it. Hold the plugs, not the wires.
3. Push the speaker's wires into the green terminals, red to + and black to −. Tighten their screws.
4. If a wire pulls tight, lengthen it by about 50 mm. Cover each joint with heat-shrink.

![The Voice HAT on its posts, with its cables](pictures/panel-voice-hat.png)

Then screw the HAT down:

1. Turn it over onto its four posts, so that its 40-pin socket faces you.
2. Bring the button's cable up between the two boards, and out over the HAT's top edge.
3. Look in from the side. No wire should lie between the HAT and a post.
4. Fasten it with four M2.5 screws.

## 9. Put the Pi on the rail

![The Pi's board on the rail, with the ribbon under it](pictures/rail-board.png)

1. Lay the ribbon across the rail, with its socket at the back. Seen from the front, it goes at the right end.
2. The marked wire goes toward the middle of the rail.
3. Lower the board over it, with its parts up and its ports at the back. Its two large holes go over the pegs.
4. Drop a spacer ring over each peg.
5. Drive two of the Pi 400's own screws through the board's front corners. Stop as soon as they are snug.

## 10. Screw on the cut plate

![The cut plate on the board](pictures/rail-plate.png)

1. Check that the gray pad covers the processor.
2. Lay the plate on, with its tongue between the USB sockets and the 40 pins.
3. Drive in the other two of the Pi 400's own screws, a little at a time each.

## 11. Test the heat

1. Leave the ribbon cable off the Pi, and set the rail on dry wood or cardboard.
2. Put in the memory card or USB drive, and plug in the Pi 400's own supply.
3. Over SSH, run `vcgencmd measure_temp` every few minutes, first idle and then busy.
4. [Compare it with our test](cutting-the-plate.md#test-the-heat).
5. Shut the Pi down, unplug it, and take the card or drive out. Let it cool.

## 12. Put it together

![The parts inside the case, seen from the end with the ribbon](pictures/inside.png)

1. Push the cable's socket straight onto the Pi's pins. The marked wire goes nearer the memory card slot.
2. The ribbon should leave the lower side of the plug, and curve under the board.
3. Slide the rail into the back of the body. Feed the cable's free plug in first, and out through the front.
4. Stop with the rail about 40 mm short of its place.
5. Hold the panel in front of the body. Reach in, and fit the lamp holder and its switch onto the button.
6. Press the button. The switch should click.
7. Push the ribbon's plug into the HAT, with the marked wire beside the PIN 1 arrow.
8. Check that all 40 pins went in, and that none is bent.
9. Tie the button cable's spare length in a loose loop. Keep every wire in front of the metal plate.
10. Click the panel into the body, as in step 5.
11. Push the rail in the last 40 mm, until its front stops under the body's two hooks.
12. Look in from the back with a light. The ribbon should curve softly, with no fold, and touch no metal.

## 13. Close it

![The case from below, with its two screw holes near the back](pictures/below.png)

1. Turn the case upside down on a soft cloth.
2. Drive two M3 x 8 mm screws into the back of the rail.
3. Press a rubber foot into the round pocket under each of the body's four feet.
4. Turn it the right way up. Check that the marked wire is at pin 1 on both plugs.
5. Look for pins outside a plug, pinched wires, and bare speaker wire.
6. Start the back cover's lip into the opening all the way round. Press near each bump until it clicks.

![The back of the finished case, with the opening for the plugs](pictures/back.png)

## 14. Turn it on

1. Put in the memory card or USB drive through the long opening. A card may need tweezers.
2. A USB drive goes in the middle USB port. It can be up to about 12 mm thick.
3. Plug in the Pi 400's own supply, and connect over SSH.
4. [Set up the voice assistant](../../README.md), if you haven't yet.
5. Repeat the heat test, now that the case is closed.

Ask someone qualified to check the finished build before you use it.
