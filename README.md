# TelescopeTracker

Proyecto de control manual de dos ejes para un telescopio, con una placa
ESP32-WROOM-32, dos controladores TMC2209 y firmware MicroPython.

## Contenido

- [`sw/motor_control.py`](sw/motor_control.py): control de los motores.
- [`sw/hardware_test.py`](sw/hardware_test.py): pruebas básicas de la placa.
- [`hw/telescopetracker/`](hw/telescopetracker/): esquema y PCB de KiCad,
  bibliotecas, lista de materiales, modelos y archivos de fabricación.
- [`hw/telescope.svg`](hw/telescope.svg): dibujo del telescopio.
- [`telescopetracker.pdf`](telescopetracker.pdf): documentación en PDF.

La tabla de huellas de KiCad contiene una ruta local absoluta; si se abre el
proyecto en otro equipo, hay que revisar y configurar la biblioteca `local`.

## Control de los motores

Los botones Norte/Sur controlan un eje y Este/Oeste el otro. Una pulsación
inicia el movimiento en el sentido elegido; soltar el botón **no lo detiene**.
Cada nueva pulsación del mismo botón aumenta la frecuencia STEP objetivo en
1 kHz, hasta un máximo de 5 kHz. El botón contrario, o ambos botones del eje,
lo detienen. Una nueva pulsación selecciona el siguiente sentido.

Los pulsos se generan por PWM, con una rampa de aceleración. Las frecuencias
y la rampa se pueden ajustar mediante las constantes de `motor_control.py`.
La frecuencia STEP no equivale necesariamente a la velocidad del motor: esta
depende del motor, el micropaso y la transmisión.

### Pines usados por el control

| Eje | EN | STEP | DIR | Botones |
| --- | --- | --- | --- | --- |
| U2 Norte/Sur | GPIO16 | GPIO22 | GPIO23 | GPIO13 / GPIO14 |
| U3 Este/Oeste | GPIO17 | GPIO19 | GPIO18 | GPIO27 / GPIO32 |

El programa configura VREF mediante los DAC GPIO25 y GPIO26. Comprueba el
cableado y el esquema de tu placa antes de usarlo: las asignaciones STEP/DIR
de `hardware_test.py` no coinciden con las de `motor_control.py`.

**Seguridad:** comprueba la tensión VREF real antes de conectar los motores.
Empieza con velocidad baja y sin carga, ajusta la rampa a la mecánica y ten
presente que el motor continúa funcionando al soltar el botón.

## Instalación y arranque

1. Instala MicroPython para ESP32 y conecta la placa a Thonny.
2. Guarda `sw/motor_control.py` en el sistema de archivos del ESP32 como
   `motor_control.py`.
3. Para ejecutarlo manualmente, abre el archivo en Thonny y pulsa Ejecutar.
   Usa Ctrl+C en la consola para detener el programa.
4. Para arrancarlo automáticamente al encender o reiniciar el ESP32, guarda
   también un archivo `main.py` en el ESP32 con este contenido:

   ```python
   import motor_control
   ```

## Prueba de la placa

Ejecuta `sw/hardware_test.py` en el ESP32 y después llama a
`hardware_test.run()` desde la consola, o impórtalo y llama a `run()`.
La prueba de los TMC genera pulsos STEP: ejecútala **sin motores conectados**.
Las pruebas envían señales, pero no pueden leer el estado interno de los
controladores. Consulta la advertencia anterior sobre los pines STEP/DIR.

## Licencia

No se ha especificado una licencia para el proyecto.
