# Cut the Pi 400's metal plate

[Back to the case notes](README.md)

A metal plate inside the Pi 400 cools its processor. The whole plate is 263 mm wide, which is too wide for our cases.
Three straight cuts make it 209 mm wide. Both cases use the same cut plate.

We cut one plate to these lines, and it fits the board rail and the case.

![The plate's outline, with three red cutting lines and their sizes](pictures/plate-cutting-template.png)

**[Print the full-size template (PDF)](plate-cutting-template.pdf)**, on Letter or A4 paper, sideways.

## The three cuts

Measure from the middle of the two screw holes near the center of the plate. They are 70.5 mm apart.

| Cut | Where | Check |
|---|---|---|
| 1. Front | 39 mm ahead of the line through both screw holes | It passes between the window's two slots and the big center hole |
| 2. Far end | 69.75 mm out from the screw hole on that side | It passes between the window and the plate's end |
| 3. Network end | 68.75 mm out from the screw hole on that side | It carries the outer edge of the network socket's notch straight on |

These sizes came from a photo and a few measurements. They are good to about 2 mm, so check them on your own plate.

## What you need

- Safety glasses and work gloves
- A fine hacksaw with 32 teeth per inch, or a rotary tool with a metal cutting wheel
- Two clamps, and two strips of scrap wood
- A fine flat file
- A steel ruler and a fine marker
- Plastic wrap and tape
- A spare soft thermal pad, at least 15 x 15 mm, and as thick as the gray one

## Before you cut

You can't undo a cut, so do these first:

1. Print the [board rail](board-rail.3mf), and try it on the loose board with the whole plate.
2. Check that both pegs pass through the board, and line up with the plate's two middle screw holes.
3. Take the plate off the board. Work well away from the board, because one metal chip can short it.
4. Leave the gray pad on the plate. Cover it with plastic wrap and tape.

## Mark it

1. Print the template at 100%, or "actual size". Don't let the printer fit it to the page.
2. Measure the check line on the paper. If it isn't 100 mm long, print it again.
3. Lay the plate with the side that faced the board down.
4. Line up the paper with the plate's edges and its three front holes.
5. Mark the three lines. Take the paper off, and draw them along a ruler.
6. Measure each line from the screw holes, with the sizes in the table.

The screw holes sit in the plate's dipped middle, below the paper. So line up the edges first, and check the holes with a ruler.

## Cut it

1. Put on the glasses and gloves.
2. Clamp the plate flat between the two strips of wood, close to the front line.
3. Never clamp or press on the dipped middle. It has to stay flat to touch the processor.
4. Saw the front, about 1 mm outside the line.
5. Move the clamps, and saw both ends the same way. Hold each loose end, so that it doesn't bend.
6. File down to the lines. Then take the sharp edge off both faces and all the corners.

**Tin snips** curl the metal. Use them only for a rough first cut, at least 10 mm outside the line.

## Clean and check it

1. Brush and wash the plate with soapy water. Rinse it, and dry it fully.
2. Take off the plastic wrap. If the gray pad is torn or dirty, put the spare one in its place.
3. Lay the plate on the rail's two pegs. The dipped middle should lie flat.

![The cut plate, with its window on the right](pictures/cut-plate.png)

This picture is from the 3D design.

## Test the heat

A smaller plate gives off less heat, so test it before you close the case. On the open rail, we kept all four
cores busy for 20 minutes. The highest temperature was 67.6 °C, and the Pi didn't slow down.

- Run `vcgencmd measure_temp` every few minutes while the Pi is busy.
- Over 75 °C, stop. Check that the gray pad presses on the processor.
- Test it again in the closed case. We haven't done that yet.
