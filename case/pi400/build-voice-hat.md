# Build the Voice HAT version

[Back to the case notes](README.md)

![The finished case, with a red front and a button on top](pictures/front.png)

**Untested design.** Try every clip before you add electronics.

The pictures don't show the screws.

## Parts

- Raspberry Pi 400, its power supply, and a memory card or USB drive
- Google AIY Voice Kit v1: Voice HAT, microphone board, speaker, arcade button and cables
- 40-pin extension cable, socket to pins, 150 to 170 mm between connectors, such as Adafruit 4823
- 6 M3 x 8 mm pan head screws for plastic
- 8 M2.5 x 6 mm screws for plastic, heads up to 1.8 mm high
- 4 stick-on rubber feet, 12.7 mm across
- 3 small cable ties
- Thin foam tape
- Spare soft thermal pad, at least 15 x 15 mm, as thick as the gray one in the Pi 400

## Tools

- Small Phillips screwdriver
- Plastic pry tool or guitar pick
- Multimeter that beeps
- The [tools for cutting the plate](cutting-the-plate.md#tools)

## 1. Check the ribbon cable

1. Measure the ribbon between its connectors. It must be 150 to 170 mm.
2. Check that the ribbon leaves both plugs at a right angle to the pins.

**Warning:** don't use a cable with two sockets and a pin strip. It can put 5 V on a 3.3 V pin.

## 2. Take the Pi 400 apart

1. Turn on SSH.
2. Shut down, unplug everything, and take out the memory card.
3. Slide the pry tool around the seam to free the clips.
4. Open the keyboard ribbon's latch, then lift the keyboard away.
5. Touch bare grounded metal. Hold the board only by its edges.
6. Remove the small screws from the metal plate. Keep four.
7. Lift the plate straight up. If the gray pad sticks, twist gently. Don't pry against the chips.

## 3. Print the parts

[Get the files](README.md#files-to-print) and the [print settings](README.md#print-settings).

1. Print the board rail in PETG.
2. Set the board and the uncut plate on the rail. Both pegs must pass through the board and line up with the plate's two middle screw holes.
3. Print two spacer rings in PETG.
4. Print the body in PETG, face down, with a 5 mm outer brim. Trim the brim off cleanly.
5. Print the back cover in PETG.
6. Put the button and microphone plugs in the Voice HAT. Measure from the front of the HAT to the top of the wires. Stop if it's more than 18 mm.
7. Print the front panel in PLA.

## 4. Cut the metal plate

Follow [Cut the Pi 400's metal plate](cutting-the-plate.md), then come back here.

## 5. Try the clips

1. Tilt the panel's top toward you. Set its four bottom tabs into the grooves in the floor.
2. Press along the top edge until all four tabs click.
3. Push the top outward from inside to remove the panel.
4. Press on the back cover until it clicks.
5. Twist a coin in the notch in its lower edge to open it.

Too loose or too stiff? [Change that clip's size](README.md#clips) and print that part again.

## 6. Check pin 1

**Keep the power off until step 11.**

1. Push the cable's socket onto the Pi, and its pins into the loose Voice HAT.
2. Put the marked wire at pin 1 on both ends:

- **Pi:** the end nearer the memory card slot, in the row away from the board.
- **Voice HAT:** front toward you, 40 pins along the top, left end of the lower row.

Then test it with the meter:

1. Touch pin 1 on both boards. The meter must beep.
2. Touch the Pi's pin 1 and the HAT's pin 2, just above its pin 1. The meter must stay silent.
3. If either test fails, turn one plug around or change the cable, and test again.
4. Pull both plugs off straight.

## 7. Fit the button

1. Take the lamp holder off the button. Set it aside until step 12.
2. Drop the button into the hole in the body.
3. Tighten its nut from inside until snug.

## 8. Fill the front panel

![The back of the panel, with the speaker and the microphone board](pictures/panel-speaker-microphones.png)

1. Lay the panel face down on a soft cloth.
2. Put foam tape on the ring around the speaker's grille.
3. Set the speaker on its four posts, with its wires low and nearest the HAT's posts.
4. Drive in four M3 x 8 mm screws until snug. **Longer screws can break through the front.**
5. Put a foam ring behind each microphone hole. Leave its middle open.
6. Fasten the microphone board with four M2.5 screws, plug facing you.
7. Push in the microphone cable.
8. Lay the Voice HAT beside the panel, front up, 40 pins toward the microphone board.
9. Push in the button cable, then the microphone cable.
10. Connect the speaker wires to the green terminals: red to +, black to −.

![The Voice HAT on its posts, with its cables](pictures/panel-voice-hat.png)

11. Turn the HAT over onto its four posts, with the 40-pin socket facing you.
12. Run the button cable up between the two boards and over the HAT's top edge.
13. Check that no wire is trapped between the HAT and a post.
14. Fasten the HAT with four M2.5 screws.

## 9. Mount the Pi

![The Pi's board on the rail, with the ribbon under it](pictures/rail-board.png)

1. Lay the ribbon across the rail's right end, seen from the front. Its socket goes at the back, and its marked wire toward the middle.
2. Lower the board onto the pegs, parts up, ports at the back.
3. Drop a spacer ring over each peg.
4. Drive two of the Pi 400's screws into the front corners. Stop when snug.

## 10. Mount the plate

![The cut plate on the board](pictures/rail-plate.png)

1. Check that the gray pad covers the processor.
2. Lay on the plate, with its tongue between the USB sockets and the 40 pins.
3. Drive in the other two Pi 400 screws, a little at a time each.

## 11. Test the heat

1. Leave the ribbon cable off the Pi. Set the rail on dry wood or cardboard.
2. Put in the memory card or USB drive, and plug in the power.
3. Keep the Pi busy for 20 minutes. Run `vcgencmd measure_temp` over SSH every few minutes.
4. Over 75 °C, stop and check that the gray pad presses on the processor.
5. Shut down, unplug, take out the card or drive, and let it cool.

## 12. Put it together

![The parts inside the case, seen from the end with the ribbon](pictures/inside.png)

1. Push the cable's socket onto the Pi, marked wire nearer the memory card slot. The ribbon must curve under the board.
2. Feed the cable's free plug through the body from back to front.
3. Slide in the rail. Stop 40 mm short.
4. Hold the panel in front of the body. Fit the lamp holder and switch onto the button.
5. Press the button. The switch must click.
6. Push the ribbon's plug into the HAT, marked wire beside the PIN 1 arrow. Check that all 40 pins went in.
7. Tie up the spare button cable. Keep every wire in front of the metal plate.
8. Click in the panel: bottom tabs first, then the top.
9. Push the rail in until it stops under the body's two hooks.
10. Look in from the back with a light. The ribbon must have no fold and touch no metal.

## 13. Close it

![The case from below, with its two screw holes near the back](pictures/below.png)

1. Turn the case upside down on a soft cloth.
2. Drive two M3 x 8 mm screws into the back of the rail.
3. Press a rubber foot into each round pocket.
4. Turn it over. Check that the marked wire is at pin 1 on both plugs.
5. Check for pinched wires, bare speaker wire, and pins outside a plug.
6. Press on the back cover until it clicks.

![The back of the finished case, with the opening for the plugs](pictures/back.png)

## 14. Turn it on

1. Put in the memory card with tweezers, or a USB drive in the middle USB port.
2. Plug in the Pi 400's power supply, and connect over SSH.
3. [Install the voice assistant](../../README.md).
4. Repeat the heat test with the case closed.
5. Have someone qualified check the build before you use it.
