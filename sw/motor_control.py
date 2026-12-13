"""Control manual de los dos canales TelescopeTracker con los TMC2209.

Botones activos a nivel bajo: Norte/Sur controlan U2; Este/Oeste controlan U3.
Una pulsacion arranca el eje hacia ese lado, con una rampa hasta 1000 Hz.
Cada nueva pulsacion del mismo boton suma 1000 Hz, hasta 5000 Hz. El boton
contrario, o ambos botones a la vez, paran el eje tras el antirrebote.
La siguiente pulsacion elige de nuevo el sentido. Soltar no para el motor.
El PWM acelera 900 Hz cada 2 segundos; ajustar la velocidad y la rampa
a la mecanica.
Comenzar las pruebas con una velocidad baja y sin carga.
VREF usa los DAC GPIO25 y GPIO26; comprobar la tension real antes de conectar
los motores, ya que el DAC y los componentes pueden tener tolerancias.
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
        # U2 (Norte/Sur): EN=IO16, STEP=IO23, DIR=IO22, N=IO13, S=IO14
        # Cableado actual: STEP=IO22, DIR=IO23.
        axes.append(_make_axis(16, 22, 23, 13, 14))

        # U3 (Este/Oeste): EN=IO17, STEP=IO19, DIR=IO18, E=IO27, W=IO32
        axes.append(_make_axis(17, 19, 18, 27, 32))
        print("Control TelescopeTracker: pulsaciones de {} a {} Hz."
              .format(SPEED_STEP_HZ, MAX_FREQ_HZ))
        print("N/S: canal 1; E/O: canal 2. Boton contrario: parada.")
        print("El motor sigue funcionando al soltar el boton.")
        print("Ctrl+C para salir.")

        if not isinstance(VREF_DAC_VALUE, int) or not 0 <= VREF_DAC_VALUE <= MAX_DAC_VALUE:
            raise ValueError("VREF_DAC_VALUE debe ser un entero entre 0 y {}"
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
        print("\nParada solicitada.")
    finally:
        for axis in axes:
            _stop_axis(axis)


run()
