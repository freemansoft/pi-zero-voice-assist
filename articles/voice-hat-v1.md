# Reviving a Google AIY Voice HAT v1

If you have a Google AIY Voice Kit in a drawer, get it out. The original board, the Voice HAT v1, still works on current Raspberry Pi OS.

I'm using mine for a [voice assistant](https://github.com/freemansoft/pi-zero-voice-assist) that listens and talks on the Pi itself. Here are the settings, the pins, and a bonus that comes with the board's I2S sound: it leaves the Pi's PWM hardware free for other uses.

![An open 3D-printed case from above. The Voice HAT sits on a Pi in the middle, with the speaker on its left. The lid beside it holds the green button and the microphone board](images/robot-head-inside.jpg)

This is mine, in a 3D-printed case. The Voice HAT is on top of the Pi, with the speaker to its left. The microphone board and the button are in the lid. The two blue servos are my own addition.

## What's on the board

The Voice HAT v1 sits on the Pi's 40-pin header. It isn't the later Voice Bonnet, which is a different board with different chips.

- **Speaker amplifier:** a chip on the HAT. It gets digital sound from the Pi over I2S, and drives an ordinary analog speaker that plugs into the board.
- **Two microphones:** on their own small board, which plugs into the HAT. Each one turns the analog sound that it picks up into digital data, and sends it to the Pi over I2S.
- **Arcade button with a light:** one GPIO pin each.
- **Headers for your own parts:** six for servos, four for small motors and the like, plus I2C, SPI and serial.

All of it is plain hardware that Linux can reach. The sound driver is already in Raspberry Pi OS, and the button and light work with `gpiozero`.

## Turn on the sound

I've done this on a Pi Zero 2 W, a Pi 3 and a Pi 400, with the 64-bit Lite version of Raspberry Pi OS (trixie). First, check that the Pi can see the board. The HAT has a small ID chip that the Pi reads when it starts:

```bash
cat /proc/device-tree/hat/product
```

You want to see `Google AIY audioHAT Board v1`. If the file isn't there, turn the Pi off, press the HAT down firmly on all 40 pins, and start it again.

Next, make a copy of `/boot/firmware/config.txt`, then edit it. Find this line and comment it out:

```text
#dtparam=audio=on
```

That turns off the Pi's own sound. Then add this at the end:

```text
[all]
dtoverlay=googlevoicehat-soundcard
```

The `dtoverlay` line loads the driver for the HAT's sound. The `[all]` makes it apply to every model, whatever section came before it in the file.

Reboot, then record five seconds and play them back:

```bash
arecord -D plughw:CARD=sndrpigooglevoi,DEV=0 -f S16_LE -r 16000 -c 1 -d 5 test.wav
aplay -D plughw:CARD=sndrpigooglevoi,DEV=0 test.wav
```

Keep the `plughw` part. The HAT only runs at 48 kHz, in 32-bit stereo, and `plughw` converts everything else for you. The HAT has no volume control either, so your program has to make its sound louder or quieter before playing it.

The recording will probably be very faint. More on that below.

## The bonus: I2S sound frees the Pi's PWM

The processor in a Pi 3 or a Pi Zero 2 W has two hardware PWM channels. PWM is a stream of pulses, and the length of each pulse sets a servo's angle or an LED's brightness. Making them in hardware keeps them perfectly regular, however busy the Pi is.

The catch is that the Pi's own analog sound is made with that same hardware. [Raspberry Pi's overlay notes](https://github.com/raspberrypi/firmware/blob/master/boot/overlays/README) say that it "uses both PWM channels", and to be careful about mixing the two.

The Voice HAT doesn't need that sound. The microphones and speaker are analog, but the sound travels between them and the Pi as digital data, over I2S. The microphones convert it on the way in, and the amplifier chip converts it back for the speaker. So when you comment out `dtparam=audio=on`, you aren't giving anything up for the HAT. You're getting two PWM channels back.

There's one trap. Each channel can come out on one of two pins on the 40-pin header, and the usual pair is taken:

| Channel | Default pin | Other pin | On the HAT |
|---|---|---|---|
| PWM0 | GPIO 18, used by the HAT's sound clock | **GPIO 12** | Servo header 4 |
| PWM1 | GPIO 19, used by the HAT's sound clock | **GPIO 13** | Servo header 2 |

Configure the PWM for the two open PWM-compatible pins in `config.txt`:

```text
dtoverlay=pwm-2chan,pin=12,func=4,pin2=13,func2=4
```

**Don't shorten that line to `dtoverlay=pwm-2chan`.** Without the pins it takes GPIO 18 and 19, and the HAT's sound stops.

Google had already wired GPIO 12 and 13 to servo headers. With that one line, you get two properly timed servos and I2S sound at the same time.

![Diagram: I2S carries sound between the Pi and the HAT on GPIO 18 to 21, and hardware PWM drives servo headers 4 and 2 on GPIO 12 and 13](images/sound-and-pwm.png)

## Why hardware PWM matters

You can also make servo pulses in software, on any pin. I tried both ways, with two small servos on a Pi 3:

| Signal | Servos | Result |
|---|---|---|
| Software PWM | One at a time, holding still | Both twitched, at a steady voltage |
| Software PWM | Both, holding still | Both twitched, and the Pi logged low voltage twice |
| Hardware PWM | One at a time, holding still | Neither twitched |
| Hardware PWM | Both, at speeds up to their fastest | No low voltage |

In software, the processor times the pulses in between its other work, so they come out uneven. I tested with the `lgpio` library, but `gpiozero`'s `Servo` and `AngularServo` time their pulses in software here too.

I saw the same thing on the button's light. It's on GPIO 25, which has no hardware PWM. When I dimmed it, it flickered while the Pi was busy making speech. So my program doesn't dim it while it's speaking.

## Move a servo from the command line

Once that `pwm-2chan` line is in `config.txt` and you've rebooted, you can try a servo without writing any code. With one on servo header 4, turn on its channel:

```bash
echo 0 > /sys/class/pwm/pwmchip0/export
```

Then move the servo to the middle of its range and hold it there:

```bash
cd /sys/class/pwm/pwmchip0/pwm0
echo 20000000 > period
echo 1500000 > duty_cycle
echo 1 > enable
```

The numbers are nanoseconds: a pulse of 1.5 ms, every 20 ms. Change `duty_cycle` to move the servo. Mine went from 600000 to 2400000. Write `0` to `enable` to let go. For header 2, export `1` and use `pwm1`.

![Timing diagram: pulses of 0.6, 1.5 and 2.4 ms, each repeated every 20 ms, for one end, the middle and the other end](images/servo-pulses.png)

## Pin map

Everything the HAT uses, and everything it leaves for you:

| GPIO | What it's for | Free? |
|---|---|---|
| 18, 19 | Sound clocks | No |
| 20 | Sound in, from the microphones | No |
| 21 | Sound out, to the amplifier | No |
| 16 | Turns the amplifier on and off | No |
| 23 | Button | No |
| 25 | Button light | No |
| 0, 1 | ID chip | No |
| 12, 13 | Servo headers 4 and 2, with hardware PWM | Yes |
| 26, 6, 5, 24 | Servo headers 0, 1, 3 and 5 | Yes |
| 4, 17, 27, 22 | Driver headers 0, 1, 2 and 3 | Yes |
| 2, 3 | I2C | Yes |
| 7, 8, 9, 10, 11 | SPI | Yes |
| 14, 15 | Serial port | Yes |

[PHOTO: a close-up of the servo and driver headers, with their labels]

The two kinds of three-pin header look alike, but they do different jobs. These limits are from [Google's guide](https://aiyprojects.withgoogle.com/voice-v1/), not my own tests:

| | Servo headers | Driver headers |
|---|---|---|
| Pins | GPIO, 5 V, ground | GPIO, 5 V, switched ground |
| Limit | 25 mA on the GPIO | 1 A at most. A resettable fuse holds 0.5 A |
| Good for | A servo's signal, or an LED | A small 5 V motor, fan or relay |

On a driver header, connect your part between 5 V and the switched ground. Turning on the GPIO runs it.

## The microphones are very quiet

Normal speech averages about -51 dB in my recordings, which is very faint. My program boosts each one, up to 40 times, before trying to recognize any words.

Quiet isn't the same as bad, though. I read out the same 10 phrases twice from 8 feet away, once facing the box and once facing away. Out of those 20, the speech recognizer got 17 right with the HAT, and 19 with a USB microphone. On my other Pi, after a small fix to the program, the HAT got 19 and the USB microphone got 14. That's one voice and one room, but the HAT held its own.

One tip if you record from it: don't use a fixed volume to decide when someone has stopped talking. Compare with how loud the room is instead.

## Power

The servo and driver headers share the Pi's 5 V. Google's guide warns that several servos, or one big load, can pull it down far enough to restart the Pi.

The voltage did drop on mine. When I moved the servos while the Pi was preparing to speak, it logged low voltage in two of three tries. Moving them after it finished speaking fixed that. You can check yours with:

```bash
journalctl -k -b | grep -i voltage
```

Google's guide also says that the HAT has terminals for a second 5 V supply. It must not be above 5 V, unless you cut jumper JP1 first. After that, it feeds only the driver headers. I haven't tried either.

## What I haven't tested

- **I2C** through the HAT.
- **SPI** through the HAT.
- **Serial** through the HAT.
- **NeoPixels.** They'd need care, because two of the usual ways to drive them use the PWM channels or the HAT's sound.

## Final thoughts

One board gives you an amplifier, two microphones, a big lit button and two good PWM outputs. You can use those for two servos, or for NeoPixels, or for anything else that needs precise timing.

Mine now sits inside a robot head that wiggles its antennas when I ask it to. That's [another article](LINK-TO-ROBOT-HEAD-ARTICLE).

The [hardware page](https://github.com/freemansoft/pi-zero-voice-assist/blob/main/docs/hardware-tools.md) in my GitHub repository has a wiring diagram and all the test results. The [setup script](https://github.com/freemansoft/pi-zero-voice-assist/blob/main/scripts/install-system.sh) there makes these changes for you. It only sets up the servo pins on a Pi with 1 GB of memory or more, because my program doesn't offer the wiggling on smaller ones.
