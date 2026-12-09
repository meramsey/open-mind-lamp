# Hardware discovery and configuration

## Primary sources consulted

1. [Waveshare ESP32-S3-Matrix wiki](https://www.waveshare.com/wiki/ESP32-S3-Matrix)
   (page identifies WS2812B in FAQ, 8×8, GPIO14 examples, 4 MB flash and thermal warning).
2. [Official schematic PDF](https://files.waveshare.com/wiki/ESP32-S3-Matrix/ESP32-S3-Matrix-Sch.pdf).
3. [Official demo archive](https://files.waveshare.com/wiki/ESP32-S3-Matrix/ESP32-S3-Matrix-Demo.zip):
   `Color/WS_Matrix.h`, `Color/WS_Matrix.cpp`, `Font/WS_Flow.cpp`, `Game/WS_QMI8658.cpp`.
4. [ESP32-S3 datasheet](https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf).
5. [ESP-IDF 6.1 RNG requirements](https://docs.espressif.com/projects/esp-idf/en/v6.1/esp32s3/api-reference/system/random.html).
6. [ESP-IDF 6.1 release](https://github.com/espressif/esp-idf/releases/tag/v6.1).

Official source documents were checked during implementation on 2026-10-15. USB
identity reports the connected chip, not the PCB model/revision.

## Confirmed design from official documents

| Item | Configuration / evidence |
|---|---|
| MCU | Schematic U66: ESP32-S3FH4R2; dual LX7, 4 MB embedded quad flash, 2 MB PSRAM |
| LEDs | 64 × WS2812B-0807 on schematic; one-wire 800 kHz family protocol |
| Data | GPIO14 → onboard transistor interface → LED_DIN; no unrelated board mapping assumed |
| Color order | Font/HTTP demo uses GRB; Color demo uses RGB. **Conflicting official evidence**; default GRB, selectable RGB, physical RGB calibration required |
| Geometry | Font demo: top-right origin, progressive columns; conceptual index `(7-x)*8+y`, coordinates top-left. Pixel diagnostic uses chain indices 0–63, so it does not depend on geometry |
| USB | USB-C direct GPIO19 D−, GPIO20 D+; native USB Serial/JTAG; no CH340 required |
| Buttons | BOOT GPIO0 (active low), RESET on CHIP_PU; never drive these as LED data |
| IMU | QMI8658C, I²C SDA GPIO11 / SCL GPIO12, interrupts GPIO10 / GPIO13; separate from GPIO14 |
| Power | USB VBUS nominal 5 V; onboard regulated 3.3 V logic and 5 V LEDs; GPIO signals remain 3.3 V |
| Other | IMU is left uninitialized to avoid an unnecessary dependency; no external ADC is used |

Use the matrix-specific schematic/demo where generic manufacturer screenshots
show other products. The available schematic does not identify the physical PCB
revision. Record the board marking as printed or `unmarked`.

## Actual host discovery

- Native USB VID/PID **303a:1001**, `/dev/ttyACM0`.
- Read-only esptool probe: ESP32-S3 QFN56 **silicon revision v0.2**, 40 MHz crystal,
  embedded 4 MB XMC flash, 2 MB AP_3v3 PSRAM, USB-Serial/JTAG mode.
- Host user has an explicit read/write ACL on the tty; group `dialout` membership
  is not currently needed for the active desktop session.
- The silicon revision is v0.2; the PCB revision is unmarked. Saved RGB/GRB
  ordering and gains were confirmed on firmware 0.2.0 and remain authoritative.

The Solo subsequently passed bounded dev.6 startup, Wi-Fi, retained-record export,
RNG/LED and mode checks with its existing calibration. The official v0.3.0 build
adds the mobile-first dashboard and is packaged without operating either board.
Optical/current/temperature, USB stability and two-board qualification remain in
[validation](validation.md); the enclosure geometry remains `1.0-fit-prototype`.

## ESP-IDF profile

Native target `esp32s3`, 4 MB DIO flash at 40 MHz,
USB Serial/JTAG console, no mandatory PSRAM, custom partition layout. The firmware
checks chip model and flash size before GPIO initialization. The flasher asks for
physical model/revision.

The LED driver is Espressif `led_strip` 3.0.3, RMT with DMA at 10 MHz timing resolution.
DMA avoids Wi-Fi interrupt starvation of software-fed LED pulses.

## Power and calibration

Default PWM scale is 0.08; settings cap at 0.125 and each channel at 32/255. At
that ceiling, a 60 mA/full-white estimate gives about 482 mA for LEDs alone, plus
the MCU/radio and quiescent LED current. Use a regulated 5 V supply with headroom
and a short cable. Measure current and temperature at intended brightness in the
final enclosure before prolonged use; the firmware has no thermal cutoff.

Use the [guided calibration procedure](color-calibration.md): three primary
observations under the saved order, then red/green/blue/white/yellow/cyan/magenta
verification under the proposed order. Every test uses unity gains and 2% PWM
(5/255 at an active channel); seven matches plus explicit Save are required.
Both RGB and GRB are supported because the official examples conflict. USB identity
does not determine channel order. Saved calibration remains active until changed.

Optional normal-operation RGB gains are each 0.25–2, default 1, applied after
gamma and physical brightness before rounding/clamping to 32/255. Pixel mode
indices 0–63 verify continuity/orientation. Raw acquisition/statistics are separate.

See [validation](validation.md) for the exact remaining acceptance procedure.
