"""Manual control of two motor axes for a telescope using an ESP32-WROOM-32.

Buttons active low: North/South control U2; East/West control U3.
One press starts motion toward that direction; the target STEP frequency
rises from 1 kHz with acceleration ramping. Each additional press of the same
button adds 1 kHz, up to 5 kHz maximum. The opposite button or both buttons
stop the axis after debounce. The next press selects a new direction.
Releasing the button does not stop the motor.

PWM accelerates by 900 Hz every 2 seconds; adjust speed and ramp to match
your mechanics. Start testing at low speed with no load.

VREF uses DAC GPIO25 and GPIO26; verify actual voltage before connecting motors,
as DAC and components may have tolerances.
"""

import time

from machine import DAC, PWM, Pin


START_FREQ_HZ = 100
SPEED_STEP_HZ = 1000
MAX_FREQ_HZ = 5000
ACCEL_TIME_MS = 2000
RAMP_UPDATE_MS = 50
PWM_DUTY_U16 = 32768
DIR_SETUP_MS = 25
BUTTON_DEBOUNCE_MS = 30
POLL_INTERVAL_MS = 2
VREF_DAC_VALUE = 32
MAX_DAC_VALUE = 40


class Button:
    def __init__(self, gpio):
        self.pin = Pin(gpio, Pin.IN)
        pressed = self.pin.value() == 0
        self.raw_pressed = pressed
        self.pressed = pressed
        self.changed_at = time.ticks_ms()

    def read(self, now):
        was_pressed = self.pressed
        raw_pressed = self.pin.value() == 0
        if raw_pressed != self.raw_pressed:
            self.raw_pressed = raw_pressed
            self.changed_at = now
        elif (raw_pressed != self.pressed
              and time.ticks_diff(now, self.changed_at)
              >= BUTTON_DEBOUNCE_MS):
            self.pressed = raw_pressed
        return self.pressed and not was_pressed


def _make_axis(enable_gpio, step_gpio, direction_gpio,
               forward_gpio, reverse_gpio):
    return {
        "enable": Pin(enable_gpio, Pin.OUT, value=1),
        "step": Pin(step_gpio, Pin.OUT, value=0),
        "direction": Pin(direction_gpio, Pin.OUT, value=0),
        "forward": Button(forward_gpio),
        "reverse": Button(reverse_gpio),
        "active_direction": None,
        "pwm": None,
        "start_at": None,
        "target_frequency": 0,
        "ramp_started_at": None,
        "ramp_start_frequency": None,
        "last_ramp_update": None,
        "frequency": None,
    }


def _stop_axis(axis):
    axis["enable"].value(1)
    if axis["pwm"] is not None:
        axis["pwm"].deinit()
        axis["pwm"] = None
    axis["step"].value(0)
    axis["active_direction"] = None
    axis["start_at"] = None
    axis["target_frequency"] = 0
    axis["ramp_started_at"] = None
    axis["ramp_start_frequency"] = None
    axis["last_ramp_update"] = None
    axis["frequency"] = None


def _update_axis(axis, now):
    forward_pressed = axis["forward"].read(now)
    reverse_pressed = axis["reverse"].read(now)

    if axis["forward"].pressed and axis["reverse"].pressed:
        _stop_axis(axis)
        return

    if forward_pressed or reverse_pressed:
        direction = 0 if forward_pressed else 1
        if axis["active_direction"] is None:
            axis["direction"].value(direction)
            axis["active_direction"] = direction
            axis["target_frequency"] = SPEED_STEP_HZ
            axis["enable"].value(0)
            axis["start_at"] = time.ticks_add(now, DIR_SETUP_MS)
        elif axis["active_direction"] != direction:
            _stop_axis(axis)
            return
        else:
            axis["target_frequency"] = min(
                axis["target_frequency"] + SPEED_STEP_HZ, MAX_FREQ_HZ
            )
            if axis["pwm"] is not None and axis["ramp_started_at"] is None:
                axis["ramp_started_at"] = now
                axis["ramp_start_frequency"] = axis["frequency"]

    if axis["active_direction"] is None:
        return

    if axis["pwm"] is None:
        if time.ticks_diff(now, axis["start_at"]) < 0:
            return
        axis["pwm"] = PWM(axis["step"], freq=START_FREQ_HZ, duty_u16=0)
        axis["pwm"].duty_u16(PWM_DUTY_U16)
        axis["ramp_started_at"] = now
        axis["ramp_start_frequency"] = START_FREQ_HZ
        axis["last_ramp_update"] = now
        axis["frequency"] = START_FREQ_HZ
        return

    if (axis["ramp_started_at"] is not None
            and time.ticks_diff(now, axis["last_ramp_update"]) >= RAMP_UPDATE_MS):
        elapsed = time.ticks_diff(now, axis["ramp_started_at"])
        frequency = min(
            axis["target_frequency"],
            axis["ramp_start_frequency"]
            + (SPEED_STEP_HZ - START_FREQ_HZ) * elapsed // ACCEL_TIME_MS
        )
        if frequency != axis["frequency"]:
            axis["pwm"].freq(frequency)
            axis["frequency"] = frequency
        axis["last_ramp_update"] = now
        if frequency == axis["target_frequency"]:
            axis["ramp_started_at"] = None


def run():
    axes = []
    try:
        # U2 (North/South): EN=IO16, STEP=IO23, DIR=IO22, N=IO13, S=IO14
        # Current wiring: STEP=IO22, DIR=IO23.
        axes.append(_make_axis(16, 22, 23, 13, 14))

        # U3 (East/West): EN=IO17, STEP=IO19, DIR=IO18, E=IO27, W=IO32
        axes.append(_make_axis(17, 19, 18, 27, 32))
        print("TelescopeTracker control: press frequencies from {} to {} Hz."
              .format(SPEED_STEP_HZ, MAX_FREQ_HZ))
        print("N/S: axis 1; E/W: axis 2. Opposite button stops the axis.")
        print("Motor continues running when button is released.")
        print("Ctrl+C to exit.")

        if not isinstance(VREF_DAC_VALUE, int) or not 0 <= VREF_DAC_VALUE <= MAX_DAC_VALUE:
            raise ValueError("VREF_DAC_VALUE must be an integer between 0 and {}"
                             .format(MAX_DAC_VALUE))
        dacs = (DAC(Pin(25)), DAC(Pin(26)))
        for dac in dacs:
            dac.write(VREF_DAC_VALUE)
        time.sleep_ms(5)

        while True:
            now = time.ticks_ms()
            for axis in axes:
                _update_axis(axis, now)
            time.sleep_ms(POLL_INTERVAL_MS)
    except KeyboardInterrupt:
        print("\nStop requested.")
    finally:
        for axis in axes:
            _stop_axis(axis)


run()
