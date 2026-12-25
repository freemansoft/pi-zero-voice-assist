# Example tools for hardware you add

[Back to the README](../README.md)

**These five tools are not in the program.** They need parts that you connect yourself, and
have not been tried with real parts. The [tools table](../README.md#tools) lists what is
already there.

The page has two parts:

- **[On the Voice HAT v1](#on-the-voice-hat-v1)** covers its pins, headers and power.
- **[On any Raspberry Pi](#on-any-raspberry-pi)** has the settings and the example code. The pin numbers
  there suit the HAT, so another board may need different ones.

| Example | Part to connect | Say, for example |
|---|---|---|
| [`set_relay`](#digital-output-a-relay) | A relay that switches a fan | "Turn the fan on" |
| [`set_lamp`](#pwm-a-dimmable-led) | An LED | "Set the lamp to 30 percent" |
| [`get_door`](#digital-input-a-door-switch) | A door switch | "Is the door open?" |
| [`get_room_temperature`](#i2c-a-temperature-sensor) | A TMP102 or LM75 sensor | "How warm is it in here?" |
| [`get_knob`](#spi-an-analogue-knob) | A knob, on an MCP3008 chip | "Where is the knob set?" |

To add one:

1. Connect the part to a free pin. The [HAT's are listed here](#pins).
2. For I2C or SPI, [turn it on](#what-to-turn-on-in-the-pis-settings) and reboot.
3. Copy the example's parts into `voice/tools.py`. The comments say where each goes. Indent
   the method like the others in the `Tools` class.
4. Run `scripts/deploy.sh --restart zap@sparky`.

[Add a tool](../README.md#add-a-tool) explains how tools work.

- **These need an AI service** to understand you. To do without, [add a way of asking](../README.md#add-a-way-of-asking).
- **The tests load `voice/tools.py` too.** With these in it, they may only work on a Pi.

## On the Voice HAT v1

This is Google's first Voice HAT. The later Voice Bonnet is a different board.

### Pins

| GPIO | Use |
|---|---|
| 16, 18, 19, 20, 21 | **Taken:** sound (amplifier switch and I2S) |
| 23, 25 | **Taken:** button and its LED |
| 0, 1 | **Taken:** the HAT's ID chip |
| 26, 6, 13, 5, 12, 24 | Free: [servo headers](#servo-and-driver-headers) 0 to 5 |
| 4, 17, 27, 22 | Free: [driver headers](#servo-and-driver-headers) 0 to 3 |
| 2, 3 | Free: I2C |
| 7, 8, 9, 10, 11 | Free: SPI |
| 14, 15 | Free: serial port |

### Servo and driver headers

These details are from [Google's guide to the HAT](https://aiyprojects.withgoogle.com/voice-v1/). They have not been tried here.

| | Servo headers | Driver headers |
|---|---|---|
| Pins on each | GPIO, 5 V and ground | GPIO, 5 V and a switched ground |
| On the HAT | A 220 ohm resistor to the GPIO | A transistor, which the GPIO turns on |
| Limit | 25 mA on the GPIO | 1 A at most. A fuse on the 5 V pin holds 0.5 A |
| Suits | A servo's signal wire, or an LED | A small 5 V fan, motor or relay |

- **There is no servo chip.** The Pi makes the signal, and gpiozero does that in software. A
  servo may jitter.
- **On a driver header,** connect the part to 5 V and the switched ground. Turning the
  GPIO on runs the part.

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
| PWM with gpiozero | None: it is done in software | |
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
self.lamp = PWMLED(12)  # the HAT's servo header 4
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
