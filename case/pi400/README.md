# Raspberry Pi 400 voice device cases

[Back to the README](../../README.md)

These are design notes for two 3D-printed cases. Each holds a Raspberry Pi 400's board, out of its keyboard.
They say what we need, what we decided and what is left to test. The sizes live in the design files.

**To build one:** follow [Build the Voice HAT version](build-voice-hat.md). Both cases need
[a cut metal plate](cutting-the-plate.md), and that page has a full-size template to print.

**Status on December 29, 2026:** both designs are drawn. We have assembled an earlier Voice HAT case, which
used screws. Nobody has assembled either of the versions with clips yet.

| | Voice HAT version | ReSpeaker version |
|---|---|---|
| Source files | [voice-hat](voice-hat) | [respeaker](respeaker) |
| Name of the online design | Pi 400 Voice HAT device | Pi 400 voice device |
| Voice board | Google Voice HAT v1, with its microphone board | Seeed ReSpeaker 2-Mics HAT v2.0 |
| Speaker | The 3 inch one from the Google kit | Adafruit 5986 |
| Button | The kit's lit arcade button, on top | A printed cap on the front |
| Size, without feet | 236 x 126 x 92 mm, and 48 mm high at the back | 236 x 120 x 48 mm |
| State | We are building this one first | Waits for measurements |

## What the case must do

- Hold the Pi 400's board flat, with its ports at the back.
- Keep a straight back, with nothing sticking out.
- Face someone who sits at a table. The front leans back 8 degrees.
- Clip together. Use screws only where a clip would hold badly.
- Hide the screws that are left. The feet keep their heads off the table.
- Fit a printer with a 256 mm bed, such as the Bambu Lab P2S, and need no supports.
- Leave room for a USB drive in the middle USB port, because our Pi starts from one.
- Let warm air out above the metal plate, and cool air in through the floor.

## How it goes together

The Pi's board and its metal plate screw onto the board rail. The rail slides into the body from the back.

| Part | What holds it |
|---|---|
| Front panel | Four tabs at the top and four at the bottom, which click into grooves in the body |
| Back cover | A lip with four bumps. A coin in the notch below opens it |
| Board rail | Two hooks on the body's floor at the front, and two M3 x 8 mm screws at the back |
| Speaker | Four M3 x 8 mm screws |
| Pi board and metal plate | Four of the Pi 400's own screws, with a spacer ring on each peg |
| Voice HAT version's boards | Eight M2.5 x 6 mm screws with low heads |
| ReSpeaker | Two M2.5 x 6 mm screws with low heads, and two clips |

Both versions use the same board rail, spacer rings and cut metal plate.

## Decisions, and why

- **Board lies flat.** The board is thin, so the case can be low.
- **Metal plate is cut.** The whole plate is 263 mm wide, too wide for the case and the printer.
  [How to cut it](cutting-the-plate.md)
- **Ribbon cable runs straight.** It is hard to bend, so the voice board lines up with the Pi's 40 pins.
- **Cable is an extension, 170 mm between its connectors.** A cable with two sockets and a pin strip swaps the rows. That can put 5 V on a 3.3 V pin.
- **Rail keeps two screws.** Without them, a tug on a plug could pull the back cover off.
- **Bodies print face down.** Standing on its back end, the Voice HAT body's roof leaned out by 40 degrees. Now it leans in by 32.
- **Clips follow the AdaBot head.** Its lid has a small bump that overlaps a ridge in the wall by about 0.5 mm.
- **Back cover grips deeper than that.** Its bumps reach 0.65 mm into grooves 0.75 mm deep. The cover can then shift only about 0.1 mm.
- **Front has a pattern of six-sided holes.** They go through only at the speaker. Many small round holes made the print slow.
- **Speaker screws stay short.** Longer ones could break through the front.
- **Rail and rings are PETG.** They hold the warm metal plate, so PLA could soften.

## What we measured

| What | Size |
|---|---|
| Whole metal plate | 263 mm wide, and 106 mm deep at the middle |
| Plate's front holes | 120 mm apart |
| Ribbon, between its connectors | 170 mm |
| Microphone board's cable | 122 mm |
| Arcade button's cable | 200 mm |
| Kit speaker | About 78 mm square and 26 mm deep, with 110 mm wires |
| Arcade button | Body about 25 mm across and 32 mm long, or 50 mm with its wires |
| Arcade button's nut | 34.5 mm across its flange |
| Room for the Voice HAT's front plugs | About 18 mm. The design leaves 20 mm |

We checked the Pi board's sizes against two cases on Printables:
[197432](https://www.printables.com/model/197432-pi-400-motherboard-case) and
[145634](https://www.printables.com/model/145634-rpi-400-motherboard-case). This folder has no files from them.

## What we have tested

- **Board rail:** we printed it in PETG, and it fits the board. Our print lacks the two holes for the board's front corners. A 2.1 mm drill can add them.
- **Cut plate:** we cut one to the lines on [the template](plate-cutting-template.pdf), and it fits.
- **Heat, with the cut plate on the open rail:** all four cores were busy for 20 minutes. The highest temperature was 67.6 °C, and the Pi didn't slow down.
- **Older front panel:** we printed one with the hexagon pattern. It doesn't fit the new body.
- **Tab test:** all three pieces fell out, so it proved nothing. The bracket bends too easily, and nothing holds the foot of a piece. We kept 0.7 mm.
- **In the design tool only:** the parts don't overlap, and no part needs supports.

## Still to do

Both versions:

- [ ] Print the back cover, then try the plugs and the USB drive. A drive up to about 12 mm thick should fit.
- [ ] Print the body. Slide the bare rail under its hooks, and line up its two rear screw holes.
- [ ] Print the front panel, and try its clips in the body before any electronics go in.
- [ ] Repeat the heat test in the closed case. Under 70 °C is good. Over 75 °C, stop and check the plate's gray pad.
- [ ] Ask someone qualified to check the finished build before you use it.

ReSpeaker version only:

- [ ] Measure the board's button, from the front of the board. The design assumes 5 mm.
- [ ] Measure the tallest other part on its front. The design allows about 6 mm.
- [ ] Check that the speaker's plug fits the board's socket.
- [ ] Add the ReSpeaker's sound, button and lights to the program. It doesn't support this board yet.

## Clips

Change these sizes if a click is too loose or too stiff. You can then reprint just that part.

| Clip | Size to change | Part | Now | Range |
|---|---|---|---|---|
| Panel, top | `tab_catch` | Front panel | 0.7 mm | 0.4 to 0.9 mm |
| Panel, bottom | `low_catch` | Front panel | 0.5 mm | 0.3 to 0.65 mm |
| Back cover | `catch` | Back cover | 0.65 mm | 0.3 to 0.65 mm |

The design tool simulated the force to close and open each part, in newtons. Ten newtons is about 1 kg.
We haven't tested the clips on a real panel, cover or body.

| Part | Tight print | Usual print | Loose print |
|---|---|---|---|
| Voice HAT panel | 98 in, 120 out | 44 in, 60 out | 12 in, 17 out |
| ReSpeaker panel | 35 in, 45 out | 19 in, 27 out | 8 in, 11 out |
| Voice HAT cover | 62 in, 64 out | 38 in, 38 out | 10 in, 13 out |
| ReSpeaker cover | 29 in, 49 out | 16 in, 25 out | 7 in, 11 out |

The panel's figures are for setting the bottom in first, then tilting the top home. The tool gave no figure for
pushing it straight in.

## Files to print

These match the design files as of December 28, 2026.

| Part | Voice HAT | ReSpeaker |
|---|---|---|
| Body | [voice-hat-body-clips.3mf](voice-hat-body-clips.3mf) | [respeaker-body-clips.3mf](respeaker-body-clips.3mf) |
| Front panel | [voice-hat-front-panel-clips.3mf](voice-hat-front-panel-clips.3mf) | [respeaker-front-panel-clips.3mf](respeaker-front-panel-clips.3mf) |
| Back cover | [voice-hat-back-cover-clips-065.3mf](voice-hat-back-cover-clips-065.3mf) | [respeaker-back-cover-clips-065.3mf](respeaker-back-cover-clips-065.3mf) |
| Board rail | [board-rail.3mf](board-rail.3mf) | The same file |
| Two spacer rings | [spacer-rings.3mf](spacer-rings.3mf) | The same file |

- The two back covers have the same shape, so you can print either one.
- The ReSpeaker version also needs a button cap and a light bar. They have no files yet.
- Measure the ReSpeaker's button before you print its front panel.
- These files don't follow a change to the design. Export them again after each one.

## Print settings

We used Bambu Studio's standard 0.20 mm profile for the P2S, with a 0.4 mm nozzle and no supports. The times
and weights are the slicer's estimates.

| Part | Filament | Walls | Infill | Side on the bed | Voice HAT | ReSpeaker |
|---|---|---|---|---|---|---|
| Body | PETG | 3 | 15% | Front edge | 6 h 42 min, 235 g | 6 h 19 min, 189 g |
| Front panel | PLA | 3 | 20% | Front | 2 h 30 min, 61 g | 1 h 14 min, 29 g |
| Back cover | PETG | 3 | 20% | Outside | 1 h 2 min, 30 g | 1 h 2 min, 30 g |
| Board rail | PETG | 4 | 40% | Bottom | 1 h 9 min, 27 g | The same part |
| Two spacer rings | PETG | 3 | 100% | Bottom | 10 min, under 1 g | The same parts |

- Set a 5 mm outer brim for the bodies. The 3MF files don't include it.
- Give the spacer rings a small brim too.
- The design files list PLA for the body and back cover. We changed the exported files to PETG.
- Print the body, front panel and back cover as a set. Files from before December 28, 2026 don't fit them.

## How to change a design

Each folder holds the text source of one design. `main.asm.txt` puts the parts together. Each `.part.txt` file
is one part, with its adjustable sizes and the reasons for them. Lines that start with `// rough:` mark guesses.

1. Ask Claude to open the design by its name in the table at the top. It is a 3D Builds artifact on claude.ai.
2. Point Claude at this page, and say what to change.
3. If the online design is gone, ask for a new 3D Builds design from the folder's files.
4. Export new 3MF files from the design's Build it tab. Set the body and back cover to PETG.
5. Copy the changed source files and 3MF files here, and update this page.
6. Update the build page, the cutting page and their pictures. The cutting template is a drawing of its own.

We rebuilt both designs from copies of these folders, and their checks for overlapping parts passed. The
folders leave out the `.mesh.txt` files, which the design tool makes again.
