"""Pruebas basicas para la placa TelescopeTracker (ESP32-WROOM-32).

En Thonny: abre este archivo y pulsa Ejecutar, o usa:
    import hardware_test
    hardware_test.run()

Conecta la placa por USB y alimenta la logica con la bateria de 6 V o con
D1 instalado (D1 es opcional en el esquema). Abre la consola serie para ver
los resultados. La prueba TMC genera pulsos STEP breves: ejecutala solo sin
motores conectados. No se cambian las salidas DAC.
"""

import sys
import time

from machine import ADC, Pin


BUTTONS = (
    ("Norte", 13),
    ("Sur", 14),
    ("Este", 27),
    ("Oeste", 32),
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
        print("AVISO: {} (GPIO{}) ya esta activo; sueltalo y repite la prueba."
              .format(name, gpio))
        return False

    print("Pulsa {} (GPIO{})...".format(name, gpio))
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < BUTTON_TIMEOUT_MS:
        if pin.value() == 0:
            time.sleep_ms(30)
            if pin.value() == 0:
                print("OK: {} detectado.".format(name))
                return True
        time.sleep_ms(10)

    print("AVISO: no se detecto {} dentro del tiempo.".format(name))
    return False


def _read_hemisphere():
    north = Pin(33, Pin.IN).value()
    south = Pin(35, Pin.IN).value()
    return north, south


def _test_hemisphere_selector():
    initial = _read_hemisphere()
    print("Selector hemisferio: Norte(GPIO33)={}, Sur(GPIO35)={}"
          .format(initial[0], initial[1]))

    if sum(initial) != 1:
        print("AVISO: se esperaba exactamente una posicion activa.")
        return False

    print("Cambia SW5 de posicion para comprobar el selector...")
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < SELECTOR_TIMEOUT_MS:
        current = _read_hemisphere()
        if current != initial and sum(current) == 1:
            print("OK: selector cambiado a Norte={}, Sur={}."
                  .format(current[0], current[1]))
            return True
        time.sleep_ms(20)

    print("AVISO: no se detecto el cambio de posicion.")
    return False


def _read_battery_voltage(samples):
    adc = ADC(Pin(36))
    adc.atten(ADC.ATTN_11DB)

    raw = 0
    for _ in range(samples):
        raw += adc.read()
        time.sleep_ms(5)
    raw = raw / samples
    # Divisor del esquema: 100 kOhm arriba y 47 kOhm a GND.
    battery_v = raw * 3.3 / 4095 * (147 / 47)
    return raw, battery_v


def _test_battery_sense(raw, battery_v):
    print("VBAT_SENSE GPIO36: ADC={:.0f}/4095, VBAT aprox.={:.2f} V"
          .format(raw, battery_v))

    if battery_v < 0.15:
        print("OK: sin tension de bateria en la entrada.")
        return True
    if 4.5 <= battery_v <= 7.5:
        print("OK: tension compatible con la entrada nominal de 6 V.")
        return True

    print("AVISO: tension fuera de los rangos esperados; revisa alimentacion.")
    return False


def _pulse_steps(step_pin, count):
    for _ in range(count):
        step_pin.value(1)
        time.sleep_ms(5)
        step_pin.value(0)
        time.sleep_ms(5)


def _test_tmc_driver(name, enable_gpio, step_gpio, direction_gpio):
    print("Probando {} (EN={}, STEP={}, DIR={})..."
          .format(name, enable_gpio, step_gpio, direction_gpio))

    # EN es activo bajo y tiene un pull-up de 10 kOhm en el esquema.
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

    print("OK: secuencia de control enviada a {} (sin respuesta de estado)."
          .format(name))
    return True


def _test_tmc_drivers(battery_voltage):
    print("Los TMC2209 del esquema no tienen UART ni DIAG conectados;")
    print("se comprobaran EN, DIR y STEP, pero no se pueden leer fallos internos.")

    if not 4.5 <= battery_voltage <= 7.5:
        print("AVISO: prueba TMC omitida; conecta la alimentacion nominal de 6 V.")
        return [(name, False) for name, _, _, _ in TMC_DRIVERS]

    results = []
    for name, enable_gpio, step_gpio, direction_gpio in TMC_DRIVERS:
        result = _test_tmc_driver(
            name, enable_gpio, step_gpio, direction_gpio
        )
        results.append((name, result))
    return results


def run():
    print("\n=== TelescopeTracker: test basico de placa ===")
    print("Plataforma: {}".format(sys.platform))
    print("MicroPython: {}".format(sys.version))
    print("GPIO de botones: activos a nivel bajo; pulsalos cuando se indique.")
    print("No conectes motores durante la prueba de los TMC.")

    results = []
    battery_raw, battery_voltage = _read_battery_voltage(16)
    battery_ok = _test_battery_sense(battery_raw, battery_voltage)
    results.append(("VBAT_SENSE", battery_ok))
    results.extend(_test_tmc_drivers(battery_voltage))

    for name, gpio in BUTTONS:
        results.append((name, _wait_for_active_low(name, gpio)))

    results.append(("Selector hemisferio", _test_hemisphere_selector()))

    off_state = Pin(34, Pin.IN).value()
    print("Entrada Off (GPIO34): nivel={} (solo informativo).".format(off_state))

    passed = sum(1 for _, result in results if result)
    warnings = len(results) - passed
    print("\n=== Resultado: {} OK, {} aviso(s) ==="
          .format(passed, warnings))
    print("La prueba TMC solo envia senales; el esquema no permite leer")
    print("el estado interno de los drivers.")
