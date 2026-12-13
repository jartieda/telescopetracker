"""Basic diagnostics for the TelescopeTracker board (ESP32-WROOM-32).

In Thonny: open this file and press Run, or:
    import hardware_test
    hardware_test.run()

Connect the board via USB and power the logic with the 6V battery or with
D1 installed (D1 is optional in the schematic). Check the serial console for
results. The TMC test generates brief STEP pulses: run it only without motors
connected. DAC outputs are not modified.
"""

import sys
import time

from machine import ADC, Pin


BUTTONS = (
    ("North", 13),
    ("South", 14),
    ("East", 27),
    ("West", 32),
)

BUTTON_TIMEOUT_MS = 8000
SELECTOR_TIMEOUT_MS = 8000

TMC_DRIVERS = (
    ("U2", 16, 22, 23),
    ("U3", 17, 18, 19),
)


def _wait_for_active_low(name, gpio):
    pin = Pin(gpio, Pin.IN)
    if pin.value() == 0:
        print("WARNING: {} (GPIO{}) is already active; release it and retry."
              .format(name, gpio))
        return False

    print("Press {} (GPIO{})...".format(name, gpio))
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < BUTTON_TIMEOUT_MS:
        if pin.value() == 0:
            time.sleep_ms(30)
            if pin.value() == 0:
                print("OK: {} detected.".format(name))
                return True
        time.sleep_ms(10)

    print("WARNING: {} not detected within timeout.".format(name))
    return False


def _read_hemisphere():
    north = Pin(33, Pin.IN).value()
    south = Pin(35, Pin.IN).value()
    return north, south


def _test_hemisphere_selector():
    initial = _read_hemisphere()
    print("Hemisphere selector: North(GPIO33)={}, South(GPIO35)={}"
          .format(initial[0], initial[1]))

    if sum(initial) != 1:
        print("WARNING: expected exactly one active position.")
        return False

    print("Switch SW5 position to test the selector...")
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < SELECTOR_TIMEOUT_MS:
        current = _read_hemisphere()
        if current != initial and sum(current) == 1:
            print("OK: selector changed to North={}, South={}."
                  .format(current[0], current[1]))
            return True
        time.sleep_ms(20)

    print("WARNING: position change not detected.")
    return False


def _read_battery_voltage(samples):
    adc = ADC(Pin(36))
    adc.atten(ADC.ATTN_11DB)

    raw = 0
    for _ in range(samples):
        raw += adc.read()
        time.sleep_ms(5)
    raw = raw / samples
    # Voltage divider from schematic: 100 kOhm to supply, 47 kOhm to GND.
    battery_v = raw * 3.3 / 4095 * (147 / 47)
    return raw, battery_v


def _test_battery_sense(raw, battery_v):
    print("VBAT_SENSE GPIO36: ADC={:.0f}/4095, VBAT approx.={:.2f} V"
          .format(raw, battery_v))

    if battery_v < 0.15:
        print("OK: no battery voltage detected on input.")
        return True
    if 4.5 <= battery_v <= 7.5:
        print("OK: voltage compatible with nominal 6V input.")
        return True

    print("WARNING: voltage outside expected ranges; check power supply.")
    return False


def _pulse_steps(step_pin, count):
    for _ in range(count):
        step_pin.value(1)
        time.sleep_ms(5)
        step_pin.value(0)
        time.sleep_ms(5)


def _test_tmc_driver(name, enable_gpio, step_gpio, direction_gpio):
    print("Testing {} (EN={}, STEP={}, DIR={})..."
          .format(name, enable_gpio, step_gpio, direction_gpio))

    # EN is active low with 10 kOhm pull-up on the schematic.
    enable = Pin(enable_gpio, Pin.OUT, value=1)
    step = Pin(step_gpio, Pin.OUT, value=0)
    direction = Pin(direction_gpio, Pin.OUT, value=0)

    try:
        for direction_value in (0, 1):
            step.value(0)
            direction.value(direction_value)
            time.sleep_ms(2)
            enable.value(0)
            _pulse_steps(step, 8)
            enable.value(1)
            time.sleep_ms(2)
    finally:
        step.value(0)
        enable.value(1)

    print("OK: control sequence sent to {} (no driver status feedback)."
          .format(name))
    return True


def _test_tmc_drivers(battery_voltage):
    print("The TMC2209 drivers on this schematic have no UART or DIAG;")
    print("EN, DIR, and STEP will be checked, but internal faults cannot be read.")

    if not 4.5 <= battery_voltage <= 7.5:
        print("WARNING: TMC test skipped; connect nominal 6V power.")
        return [(name, False) for name, _, _, _ in TMC_DRIVERS]

    results = []
    for name, enable_gpio, step_gpio, direction_gpio in TMC_DRIVERS:
        result = _test_tmc_driver(
            name, enable_gpio, step_gpio, direction_gpio
        )
        results.append((name, result))
    return results


def run():
    print("\n=== TelescopeTracker: board diagnostics ===")
    print("Platform: {}".format(sys.platform))
    print("MicroPython: {}".format(sys.version))
    print("Button GPIO: active low; press when prompted.")
    print("Do not connect motors during TMC test.")

    results = []
    battery_raw, battery_voltage = _read_battery_voltage(16)
    battery_ok = _test_battery_sense(battery_raw, battery_voltage)
    results.append(("VBAT_SENSE", battery_ok))
    results.extend(_test_tmc_drivers(battery_voltage))

    for name, gpio in BUTTONS:
        results.append((name, _wait_for_active_low(name, gpio)))

    results.append(("Hemisphere selector", _test_hemisphere_selector()))

    off_state = Pin(34, Pin.IN).value()
    print("Off input (GPIO34): level={} (informational only).".format(off_state))

    passed = sum(1 for _, result in results if result)
    warnings = len(results) - passed
    print("\n=== Result: {} OK, {} warning(s) ==="
          .format(passed, warnings))
    print("The TMC test only sends signals; the schematic does not allow reading")
    print("the internal state of the driver chips.")
