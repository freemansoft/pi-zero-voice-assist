# Hardware you add

[Back to the README](../README.md)

This page covers parts that you connect yourself:

- **[Moving ears](#moving-ears)** are in the program. They need two servos.
- **[On the Voice HAT v1](#on-the-voice-hat-v1)** covers its pins, headers, servos and power.
- **[On any Raspberry Pi](#on-any-raspberry-pi)** has the settings and the example code. The pin numbers
  there suit the HAT, so another board may need different ones.

**The five tools below are not in the program.** We haven't tried them with real parts. The
[tools table](../README.md#tools) lists what is already there.

| Example | Part to connect | Say, for example |
|---|---|---|
| [`set_relay`](#digital-output-a-relay) | A relay that switches a fan | "Turn the fan on" |
| [`set_lamp`](#pwm-a-dimmable-led) | An LED | "Set the lamp to 30 percent" |
| [`get_door`](#digital-input-a-door-switch) | A door switch | "Is the door open?" |
| [`get_room_temperature`](#i2c-a-temperature-sensor) | A TMP102 or LM75 sensor | "How warm is it in here?" |
| [`get_knob`](#spi-an-analogue-knob) | A knob, on an MCP3008 chip | "Where is the knob set?" |

To add one:

1. Connect the part to a free pin. [This table](#pins) lists the HAT's.
2. For I2C or SPI, [turn it on](#what-to-turn-on-in-the-pis-settings) and reboot.
3. Copy the example's parts into `voice/tools.py`. The comments say where each goes. Indent
   the method like the others in the `Tools` class.
4. Run `scripts/deploy-program.sh --restart zap@sparky`.

[Add a tool](../README.md#add-a-tool) explains how tools work.

- **These need an AI service** to understand you. To do without, [add a way of asking](../README.md#add-a-way-of-asking).
- **The tests load `voice/tools.py` too.** With these in it, they may only work on a Pi.

## On the Voice HAT v1

This is Google's first Voice HAT. The later Voice Bonnet is a different board.

### What connects to what

The numbers are GPIOs. Everything on the left reaches the Pi through the HAT.

```mermaid
flowchart LR
    speaker(["Speaker"])
    subgraph i2s["I2S sound"]
        mics["2 microphones<br/>ICS-43432<br/>on their own board"]
        clocks["Clocks, shared by<br/>the microphones<br/>and amplifier"]
        amp["Amplifier<br/>MAX98357A<br/>on the HAT"]
    end
    subgraph assembly["Button assembly"]
        button["Arcade button"]
        led["Light"]
    end
    cpu["Raspberry Pi<br/>CPU"]
    subgraph hat["Voice HAT"]
        id["ID chip"]
        subgraph headers["Headers"]
            i2c["I2C"]
            spi["SPI"]
            uart["UART (serial)"]
            servo["Servo"]
            driver["Driver"]
        end
    end
    speaker --- amp
    mics -->|"sound in: 20"| cpu
    clocks ---|"clocks out: 18, 19"| cpu
    amp ---|"sound out: 21<br/>on or off: 16"| cpu
    button -->|"presses in: 23"| cpu
    led ---|"on or off: 25"| cpu
    cpu <-->|"0, 1"| id
    cpu <-->|"2, 3"| i2c
    cpu <-->|"7, 8, 9, 10, 11"| spi
    cpu <-->|"14, 15"| uart
    cpu <-->|"5, 6, 12, 13, 24, 26"| servo
    cpu <-->|"4, 17, 22, 27"| driver
```

- **The I2C, SPI, UART, servo and driver headers** are free for parts that you add.
- **The HAT sits on the Pi's 40-pin header.** The microphone board, button assembly and speaker each
  plug into the HAT.
- **I2S** is how digital sound travels to and from the Pi. The microphones and amplifier share the
  clocks, which the Pi makes. Each has its own pin for sound.
- **The amplifier is a chip on the HAT.** It turns digital sound into a signal for the speaker.
- **The ID chip** is a small memory that says which board this is. The Pi reads it at boot.
  `scripts/install-system.sh` checks it, and warns you if the HAT is missing. The assistant doesn't use it.
- **The sound pins** are from [pinout.xyz](https://pinout.xyz/pinout/voice_hat). The chip names are from
  [Google's documentation](https://aiyprojects.readthedocs.io/en/latest/voice.html).

### Pins

| GPIO | Use |
|---|---|
| 16, 18, 19, 20, 21 | **Taken:** sound (amplifier switch and I2S) |
| 23, 25 | **Taken:** button and its LED |
| 0, 1 | **Taken:** the HAT's ID chip |
| 26, 6, 5, 24 | Free: [servo headers](#servo-and-driver-headers) 0, 1, 3 and 5 |
| 13, 12 | Free: servo headers 2 and 4. With 1 GB of memory or more, set up for [hardware PWM](#servos-and-hardware-pwm). Used by the [ears](#moving-ears) |
| 4, 17, 27, 22 | Free: [driver headers](#servo-and-driver-headers) 0 to 3 |
| 2, 3 | Free: I2C |
| 7, 8, 9, 10, 11 | Free: SPI |
| 14, 15 | Free: serial port (UART) |

To see what the ID chip says, run this on the Pi. The answer is "Google AIY audioHAT Board v1":

```bash
cat /proc/device-tree/hat/product
```

### Servo and driver headers

These details are from [Google's guide to the HAT](https://aiyprojects.withgoogle.com/voice-v1/). We have only tried
servo headers 2 and 4.

| | Servo headers | Driver headers |
|---|---|---|
| Pins on each | GPIO, 5 V and ground | GPIO, 5 V and a switched ground |
| On the HAT | A 220 ohm resistor to the GPIO | A transistor, which the GPIO turns on |
| Limit | 25 mA on the GPIO | 1 A at most. A fuse on the 5 V pin holds 0.5 A |
| Suits | A servo's signal wire, or an LED | A small 5 V fan, motor or relay |

- **There is no servo chip.** The Pi makes the signal, with
  [hardware PWM](#servos-and-hardware-pwm).
- **On a driver header,** connect the part to 5 V and the switched ground. Turning the
  GPIO on runs the part.

### Servos and hardware PWM

PWM is a stream of pulses. Their length sets a servo's angle or an LED's brightness.

| You want | Use |
|---|---|
| One or two servos | Hardware PWM on GPIO 12 and 13 |
| Three or more servos | An I2C servo board, such as a PCA9685. It makes its own signals. We haven't tried one |

**Don't use software PWM for a servo.** The Pi's processor times those pulses, so they are uneven.
gpiozero's `Servo` and `AngularServo` work that way here.

We tried these on 25 December 2026, with a Pi 3 and two small servos:

| Signal | Servos | Result |
|---|---|---|
| Software PWM | One at a time, holding still | Both twitched. The voltage was steady |
| Software PWM | Both, holding still | Both twitched, and the Pi logged low voltage twice |
| Hardware PWM | One at a time, holding still | Neither twitched |
| Hardware PWM | Both, at speeds up to their fastest | No low voltage |
| Hardware PWM | Both, while Piper spoke | No low voltage, but the program had already loaded Piper |

- **The software test used `lgpio`,** not gpiozero.
- **The servos moved** nothing but their own horns.
- **We added printed antennas** on 26 December. "Wiggle your ears" worked.
  [The check](#check-the-ears) saw no low voltage, with one ear or both.
- **We haven't tested** moving while it turns speech into text.

The Pi has two channels. Each can use one of two pins:

| Channel | Free pin | HAT header | Other pin |
|---|---|---|---|
| PWM0 | 12 | Servo 4 | 18, taken by the sound clocks |
| PWM1 | 13 | Servo 2 | 19, taken by the sound clocks |

1. Turn on hardware PWM. `scripts/install-system.sh` does this on a Pi with 1 GB of memory or more. It adds
   a line to `/boot/firmware/config.txt`, which needs a reboot. Without the pins, the line stops the HAT's sound:

   ```text
   dtoverlay=pwm-2chan,pin=12,func=4,pin2=13,func2=4
   ```

2. On the Pi, turn on channel 0. Channel 1 is the same, with `1` and `pwm1`:

   ```bash
   echo 0 > /sys/class/pwm/pwmchip0/export
   ```

3. Set the time between pulses and their length, in nanoseconds. This is the middle of a servo's range:

   ```bash
   cd /sys/class/pwm/pwmchip0/pwm0 && echo 20000000 > period && echo 1500000 > duty_cycle && echo 1 > enable
   ```

4. To move the servo, change `duty_cycle`. The ones tried here went from 600000 to 2400000.
5. To let go of it, turn off the signal:

   ```bash
   echo 0 > /sys/class/pwm/pwmchip0/pwm0/enable
   ```

**Two servos that face opposite ways** need opposite pulses to move together. If one gets 2.4 ms, give the
other 0.6 ms.

**The Pi's own analogue sound uses PWM too.** `scripts/install-system.sh` turns that sound off, so both channels are
free.

### Moving ears

Say "Wiggle your ears". It says "Watch my ears." Then both ears go back and forward twice, and stop
in the middle. The code is in `voice/ears.py`. A [3D-printed head](../case/adabot/README.md) holds the servos.

| Position | Servo 4 (GPIO 12) | Servo 2 (GPIO 13) |
|---|---|---|
| About a quarter turn back | 2.4 ms | 0.6 ms |
| Middle | 1.5 ms | 1.5 ms |
| About a quarter turn forward | 0.6 ms | 2.4 ms |

- **It needs a Pi with 1 GB of memory or more.** On a smaller one, the Pi doesn't tell the AI service about ears.
- **The servos face opposite ways.** If yours don't, change `DIRECTIONS`.
- **Each ear goes half as far** as those limits. `WIGGLE` has where they go, and `QUARTER_S` how fast.
- **The signal is only on while they move.** So they are quiet the rest of the time.
- **They wait for the reply to end.** Moving them while Piper got ready pulled the voltage too low.
  That happened in two of three requests, on a Pi 3.
  See [how we tested that](#check-the-power-while-it-speaks).
- **It can't tell if servos are connected.** Without hardware PWM or enough memory, it says "My ears can't move."

### Check the ears

`scripts/check_ears.py` moves the servos without the rest of the program. Use it while you build a head.

1. Copy it to the Pi with `scripts/deploy-program.sh`.
2. Before you fit the [servo antenna mount adapters](../case/adabot/README.md#files), hold both servos in the middle:

   ```bash
   ssh -t zap@sparky "python3 voice/check_ears.py center"
   ```

3. Fit the adapters, then press Enter to turn the signal off.
4. Move the ear on servo header 4, then the one on header 2. Each goes back first:

   ```bash
   ssh -t zap@sparky "python3 voice/check_ears.py 4"
   ```

   ```bash
   ssh -t zap@sparky "python3 voice/check_ears.py 2"
   ```

5. Move both together:

   ```bash
   ssh -t zap@sparky "python3 voice/check_ears.py both"
   ```

- **After each move, it says if the voltage went too low.**
- **If both ears go forward first,** swap the two plugs, or change `DIRECTIONS`.
- **It can't tell if a servo is connected.** Watch the ears.
- **All four commands worked** on 26 December 2026. That was on a Pi 3, with the antennas on.

### Check the power while it speaks

`check_ears.py` moves the ears while the Pi is quiet. A real request also uses the processor and the speaker.
So test your power supply with real requests too:

1. Restart the Pi, and wait until it is ready.
2. Say the wake phrase, then "Wiggle your ears". Let the ears stop.
3. Do that five times or more. Low voltage doesn't happen every time.
4. Look for low voltage in the system's log:

   ```bash
   ssh zap@sparky "journalctl -k -b --no-pager | grep -i voltage"
   ```

- **If it prints nothing,** the voltage was not too low.
- **"Undervoltage detected!"** means that it was. Use a better supply, or a second one for the servos.
- **To see what caused it,** compare the times with `journalctl -u voice`.

This is how we chose the ears' timing, on 25 December 2026. We used a Pi 3, with no antennas on:

| Test | When the ears moved | Low voltage |
|---|---|---|
| Silent, at 1, 0.5 and 0.25 seconds for a quarter turn, then full speed | On their own | None in 454 readings |
| One long reply, with Piper loaded first | While it spoke, at 0.25 seconds for a quarter turn | None in 220 readings |
| Three real requests | At once, while Piper got ready | In two of the three |
| "Watch my ears", spoken three times by a script | After it spoke | None in 398 readings |
| Three real requests | After the reply | None |

- **The first, second and fourth tests** were short scripts. They read `vcgencmd get_throttled` more than 10 times a second.
- **For the real requests,** we checked the system's log, as above.
- **Only real requests showed the problem.** The scripts had already loaded Piper.
- **The real requests with antennas on** worked, but we didn't check their log.

### NeoPixels

We haven't tried this. NeoPixels need exact timing, which the Pi can make in three ways:

| Way | GPIO | Conflicts with |
|---|---|---|
| SPI | 10 | Other SPI parts, such as a screen |
| PWM | 12 or 13 | Hardware PWM for servos, on both channels |
| PCM | 21 | The HAT's sound |

- **Use SPI,** unless you have another SPI part. The hardware sends its bits at a steady speed.
  Three of them make the long or short pulse for each NeoPixel bit.
- **NeoPixels can't tell whose data it is.** They would show a screen's data as random colors.
- **Many need a 5 V signal.** A level shifter turns the Pi's 3.3 V into that.
- **A long strip** needs its own 5 V supply.

### Power

- **The headers share the Pi's 5 V.** Several servos, or one big load, can restart the Pi.
- **The HAT has terminals for a second supply.** It must not be above 5 V.
- **Cutting jumper JP1** separates the two supplies. The second one then feeds only the driver headers,
  and can be above 5 V.

## On any Raspberry Pi

- GPIO pins are 3.3 V. **Never connect 5 V to one.**
- Give each LED a resistor. 330 ohms is typical.
- Never run a motor or relay straight from a GPIO pin. Use a transistor or relay module. The
  HAT's driver headers have a transistor.

### What to turn on in the Pi's settings

| For | Setting | `/boot/firmware/config.txt` |
|---|---|---|
| Digital input and output | None | |
| PWM with gpiozero | None: software does it | |
| Hardware PWM | `scripts/install-system.sh` [sets it up](#servos-and-hardware-pwm), with 1 GB of memory or more | `dtoverlay=pwm-2chan,…` |
| I2C | `sudo raspi-config nonint do_i2c 0` | `dtparam=i2c_arm=on` |
| SPI | `sudo raspi-config nonint do_spi 0` | `dtparam=spi=on` |

- I2C and SPI are off by default. The commands change `config.txt` for you. Reboot
  afterwards.
- Your account can probably use all of them already.
- To list I2C parts, run `sudo apt install i2c-tools`, then `i2cdetect -y 1`.
- Don't add `dtoverlay=pwm-2chan` without choosing pins. Its default pins, 18 and 19, carry
  the HAT's sound. Many other sound boards use them too.

### Digital output: a relay

```python
# At the top of the file
from gpiozero import OutputDevice
# At the end of Tools.__init__
self.relay = OutputDevice(17)  # the HAT's driver header 1
# In DECLARATIONS
{"name": "set_relay", "description": "Turn the fan on or off.",
 "parameters": {"type": "object", "required": ["on"],
                "properties": {"on": {"type": "boolean"}}}},
# At the end of the Tools class
def set_relay(self, on):
    if not isinstance(on, bool):
        raise ValueError("on must be true or false")
    self.relay.value = on
    return f"The fan is {'on' if on else 'off'}."
```

### PWM: a dimmable LED

```python
# At the top of the file
from gpiozero import PWMLED
# At the end of Tools.__init__
self.lamp = PWMLED(6)  # the HAT's servo header 1
# In DECLARATIONS
{"name": "set_lamp", "description": "Set the lamp's brightness.",
 "parameters": {"type": "object", "required": ["percent"],
                "properties": {"percent": {"type": "integer",
                                           "description": "0 is off, 100 is full"}}}},
# At the end of the Tools class
def set_lamp(self, percent):
    percent = whole_number(percent, "percent", 0, 100)
    self.lamp.value = percent / 100
    return f"The lamp is at {percent} percent." if percent else "The lamp is off."
```

### Digital input: a door switch

```python
# At the top of the file
from gpiozero import Button
# At the end of Tools.__init__
self.door = Button(24, pull_up=True)  # the HAT's servo header 5: switch between pin and ground
# In DECLARATIONS
{"name": "get_door", "description": "Find out if the door is open or closed."},
# At the end of the Tools class
def get_door(self):
    return f"The door is {'closed' if self.door.is_pressed else 'open'}."
```

### I2C: a temperature sensor

This is for a TMP102 or LM75 at its usual address, 0x48. Turn on I2C first. It adds nothing
to `Tools.__init__`. If `smbus2` is missing, run `sudo apt install python3-smbus2`.

```python
# At the top of the file
from smbus2 import SMBus
# In DECLARATIONS
{"name": "get_room_temperature", "description": "Get the room temperature from the sensor."},
# At the end of the Tools class
def get_room_temperature(self):
    with SMBus(1) as bus:
        high, low = bus.read_i2c_block_data(0x48, 0x00, 2)
    value = (high << 8 | low) >> 4
    if value & 0x800:  # negative temperatures
        value -= 0x1000
    return {"celsius": round(value * 0.0625, 1)}
```

If the sensor is missing, the AI service tells you that it couldn't read it. For most other sensors,
use a ready-made driver. CircuitPython ones run on the Pi through Adafruit Blinka. Install
them in the program's own environment, `voice/venv`.

### SPI: an analogue knob

This is for a potentiometer on channel 0 of an MCP3008. Turn on SPI first.

```python
# At the top of the file
from gpiozero import MCP3008
# At the end of Tools.__init__
self.knob = MCP3008(channel=0)
# In DECLARATIONS
{"name": "get_knob", "description": "Get the position of the knob, in percent."},
# At the end of the Tools class
def get_knob(self):
    return f"The knob is at {round(self.knob.value * 100)} percent."
```
