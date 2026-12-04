<!---

This file is used to generate your project datasheet. Please fill in the information below and delete any unused
sections.

You can also include images in this folder and reference them in the markdown. Each image must be less than
512 kb in size, and the combined size of all images must be less than 1 MB.
-->

## How it works

An 8-channel, 10-bit PWM controller. A single shared comparator scans one channel per clock, so all eight outputs share one 10-bit counter and one prescaler.

* **PWM period** = `8192 x (PSC + 1)` clock cycles, so `f_pwm = f_clk / (8192 x (PSC + 1))`.
* **Duty** is a 10-bit value (0..1023). The output is high while `counter < duty`, so the on-time is `duty x 8 x (PSC + 1)` clocks. Duty 0 is always low; duty 1023 is 1023/1024 (never fully on).
* **PSC** is an 8-bit prescaler (0..255) and is **global**: all channels share one frequency.
* After reset all duties and the prescaler are 0, and the outputs are low until `EN` is raised.
* Duty can be changed while running; the new value takes effect from the next time that channel is scanned. Changing PSC while running restarts the prescaler count at once.

### Writing a register

Data is written with a 3-wire handshake, no clock needed from the user:

1. Put the value on `ui[7:0]`.
2. Put the channel on `CH[2:0]` and the register on `REG[1:0]`.
3. Raise `WR`, then lower it. (A slow push button is fine; bounce just repeats the same write.)

Keep `ui[7:0]`, `CH` and `REG` **stable until about 5 clock cycles after `WR` rises**. The chip synchronizes `WR` and samples the data a few clocks later.

| REG[1:0] | Writes                              | Data on ui[7:0]       |
|----------|-------------------------------------|-----------------------|
| `00`     | duty[7:0] of channel `CH`           | low 8 bits of duty    |
| `01`     | duty[9:8] of channel `CH`           | `ui[1:0]` = high bits |
| `10`     | prescaler (CH ignored)              | PSC value 0..255      |
| `11`     | unused                              | -                     |

A 10-bit duty takes two writes (REG `00`, then REG `01`). `EN` may be set at any time, and clearing it stops the outputs (all low) and resets the counters.

### Choosing PSC and duty

| Use | Clock | PSC | PWM freq | Duty |
|---|---|---|---|---|
| LED dimming | 50 MHz | 0 | 6.1 kHz | 0..1023 = 0..100% |
| Servo (50 Hz) | 50 MHz | 121 | 50.0 Hz | 1 ms ≈ 51, 1.5 ms ≈ 77, 2 ms ≈ 102 |
| Servo (50 Hz) | 10 MHz | 23 | 50.9 Hz | 1 ms ≈ 52, 1.5 ms ≈ 78, 2 ms ≈ 104 |

For other clocks: `PSC = round(f_clk / (8192 x f_pwm)) - 1`, and one duty count lasts `8 x (PSC + 1) / f_clk` seconds.

## How to test

1. Apply reset, with the clock running.
2. Set the prescaler: put `PSC` on `ui[7:0]`, `REG = 10`, press and release `WR`.
3. For each channel you want to use: put the low 8 bits on `ui[7:0]` with `REG = 00`, press `WR`. Then put the high bits (`ui[1:0]`) with `REG = 01`, press `WR`.
4. Raise `EN`. The PWM appears on `uo[7:0]`.

Example, channel 3 at 50% (duty 512): `ui=0x00 / CH=3 / REG=00` -> `WR`; then `ui=0x02 / CH=3 / REG=01` -> `WR`; then `EN=1`.

`uio[7]` outputs a one-clock pulse at the end of each PWM period, handy for a scope trigger.

## External hardware

* LED: series resistor (about 330 ohm for 3.3 V) from `uo[n]` to the LED.
* RGB LED: channels 0 to 2, one resistor per leg (invert the duty for common-anode parts).
* Servo (SG90 or similar): signal from a `uo` pin, **power from an external 5 V supply** (never from the chip's pins), with a common ground. Set PSC for 50 Hz.
