# TelescopeTracker

Two-axis manual control system for a telescope using an ESP32-WROOM-32 board,
two TMC2209 stepper drivers, and MicroPython firmware.

## Contents

- [`sw/motor_control.py`](sw/motor_control.py): Motor control logic.
- [`sw/hardware_test.py`](sw/hardware_test.py): Basic board diagnostics.
- [`hw/telescopetracker/`](hw/telescopetracker/): KiCad schematic, PCB layout,
  component libraries, bill of materials, 3D models, and manufacturing files.
- [`hw/telescope.svg`](hw/telescope.svg): Telescope drawing.
- [`telescopetracker.pdf`](telescopetracker.pdf): PDF documentation.

The KiCad footprint table contains an absolute local path. When opening the
project on another machine, verify and reconfigure the `local` library.

## Motor Control

The North/South buttons control one axis; East/West control the other. A single
press starts motion in the chosen direction; releasing the button **does not stop it**.
Each additional press of the same button increases the target STEP frequency by
1 kHz, up to a maximum of 5 kHz. The opposite button, or both buttons together,
stop the axis. The next press selects a new direction.

Pulses are generated via PWM with acceleration ramping. Frequencies and ramp
parameters can be adjusted via constants in `motor_control.py`. STEP frequency
does not directly translate to motor speed; actual speed depends on the motor,
microstepping setting, and transmission ratio.

### Control Pins

| Axis | EN | STEP | DIR | Buttons |
| --- | --- | --- | --- | --- |
| U2 North/South | GPIO16 | GPIO22 | GPIO23 | GPIO13 / GPIO14 |
| U3 East/West | GPIO17 | GPIO19 | GPIO18 | GPIO27 / GPIO32 |

The program configures VREF via DAC pins GPIO25 and GPIO26. Check the wiring
and schematic before use: the STEP/DIR assignments in `hardware_test.py` differ
from those in `motor_control.py`.

**Safety:** Verify actual VREF voltage before connecting motors. Start at low
speed with no load, adjust ramp parameters to your mechanics, and be aware that
the motor continues running when you release the button.

## Installation and Startup

1. Install MicroPython for ESP32 and connect the board to Thonny.
2. Save `sw/motor_control.py` to the ESP32 filesystem as `motor_control.py`.
3. To run manually, open the file in Thonny and press Run. Use Ctrl+C in the
   console to stop.
4. To auto-run on ESP32 power-up or reset, also save a `main.py` file to the
   ESP32 with this content:

   ```python
   import motor_control
   ```

## Board Diagnostics

Run `sw/hardware_test.py` on the ESP32, then call `hardware_test.run()` from
the console, or import it and call `run()`. The TMC test generates STEP pulses:
run it **without motors connected**. Tests send signals but cannot read the
internal state of the driver chips. See the safety note above regarding STEP/DIR
pin assignments.

## License

No license has been specified for this project.
