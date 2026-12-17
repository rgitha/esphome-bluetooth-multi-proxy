# Bluetooth multi-proxy for ESPHome

An ESPHome Bluetooth proxy built for many simultaneous connections. It keeps up to **9 devices connected at once**, where the original ESPHome proxy struggles to connect 3. Devices stay connected reliably, with RAM and CPU to spare. It works on both ESP32 and ESP32-S3 boards, with or without PSRAM.

The multi-proxy is a fork of ESPHome's own Bluetooth proxy, with a few changes. You set it up as a new proxy, from a short YAML file based on the example below.

Here is a screenshot of one proxy holding 7 connections right now:

<img width="812" height="611" alt="BT-Multiproxy-7conn-ss" src="https://github.com/user-attachments/assets/359f7721-71de-41ff-9d59-01431771172d" />

## Features

- **Up to 9 reliable connections** on an ESP32 or ESP32-S3.
- **No refused connections on the ESP32-S3** when several devices are connected.
- **Device discovery works** while other devices are connected.
- **A choice of three setups** from Home Assistant, including ESPHome's original one.

Once a connection is established, its latency is raised to about 66 ms, to make room for 9 devices; the original ESPHome proxy raises it only to about 10 ms. This latency works fine for most devices, which don't need large amounts of data or millisecond responses, and that's what BLE devices are designed for. If you need less than 66 ms, choose the **ESPHome original** preset, which allows up to 3 connections.

## Install

Create a new YAML file for the proxy, based on this complete example for an ESP32. Don't add the package to an existing Bluetooth proxy's YAML: the package brings its own Bluetooth components, buttons and settings.

```yaml
substitutions:
  name: bt-multi-proxy
  friendly_name: BT Multi Proxy

esphome:
  name: ${name}
  friendly_name: ${friendly_name}

esp32:
  board: esp32dev
  framework:
    type: esp-idf

packages:
  multi_proxy: github://rgitha/esphome-bluetooth-multi-proxy/multi_proxy.yaml@release

api:
  encryption:
    key: !secret api_encryption_key

wifi:
  ssid: !secret wifi_ssid
  password: !secret wifi_password

ota:
  - platform: esphome

logger:
```

For an ESP32-S3, use **board: esp32-s3-devkitc-1** (or your own board). The ESP32 and ESP32-S3 examples are both in [examples](examples).

Install the YAML on the proxy as usual.

The package sets up all the components and UI elements the Bluetooth proxy needs.

### Updates

The package line never needs changing. The multi-proxy follows ESPHome releases by itself: each new ESPHome release is tested within a day, and the multi-proxy picks the right code for the ESPHome version that compiles the proxy. ESPHome versions from 2026.12 are supported, up to the last 24 months.

A proxy keeps running its current firmware whatever happens to ESPHome; these messages only appear when the proxy is compiled:

- **"The multi-proxy supports ESPHome ... This is ESPHome ...":** the ESPHome version compiling the proxy isn't supported yet, or is too old. Support for a new ESPHome release is usually added within a day; if it hasn't been, check the repo's issues.
- **"ESPHome ... breaks the multi-proxy":** that ESPHome release is known not to work with the multi-proxy yet, and a fix is being worked on. Stay on the ESPHome release the message names until the fix is out.

To test changes as soon as they're published, start from the YAMLs in [examples/test](examples/test); they fetch from GitHub on every compile.

## Settings

### Preset BLE Config

On the proxy's page in Home Assistant, under **Configuration**:

| Preset | Connections | Use it when |
|---|---|---|
| **High capacity (9 slots)** | up to 9 | The default. Most devices connected. Latency of up to 66 ms is fine. |
| **Compatible (6 slots)** | up to 6 | A device misbehaves on High capacity, or you notice odd issues. It works like High capacity, but without the shared GATT app, which limits connections to 6. |
| **ESPHome original (3 slots)** | up to 3 | You want ESPHome's own behaviour. |

The number of connections changes after a restart (use the **Restart** button). Every other setting changes straight away.

### Hidden settings

The hidden settings are for troubleshooting and experiments only. Home Assistant hides these
settings by default; enable them on the proxy's page if you need them:

- **High capacity GATT app:** whether all connections share one connection slot in the
  Bluetooth stack, which is what allows more than 6.
- **Slots:** how many connections the proxy offers: up to 9, or up to 6 with the High capacity
  GATT app switch off.
- **Hold interval:** how often a connected device and the proxy exchange packets once the
  device is set up, in 1.25 ms steps. A Hold interval of 0 sets the timing to ESPHome's stock
  setting. Other valid values are 6 to 100 (7.5 ms to 125 ms); a value of 1 to 5 is changed
  to 6.
- **Adaptive opening interval:** opens each new connection at a timing that doesn't clash
  with the connections already open.
- **Scan window:** how long the proxy listens for devices in each 320 ms while connections
  are open.

Each hidden setting shows its current value. The High capacity GATT app and Slots settings take effect after a restart. Selecting a preset sets every hidden setting back to the preset's values.

### Diagnostics

- **Current BLE config:** the preset the proxy is running now. Current BLE config shows **Custom** when a hidden setting in use differs from every preset.
- **Slots enabled:** the number of connections the proxy offers now.
- **Slots used:** the number of connections open right now.
- Current BLE config and Slots enabled can differ from the settings until the proxy restarts after a change to the High capacity GATT app or Slots.
- **Restart needed:** Yes when a change to the High capacity GATT app or Slots is waiting for a restart.

### Buttons

**Restart** and **Safe Mode Boot**. **Factory reset** and **Shutdown** are hidden by default to prevent accidental presses, but can be enabled and used when required.

## Good to know

- **ESP-IDF only.** The Arduino framework isn't supported.
- **Tested on the ESP32 and ESP32-S3.** Other chips may work but haven't been tested.
- **An integration can ask for its own timing** for its devices' connections, and the proxy follows the integration's timing. Faster timing can make new connections fail more often, so fewer devices may connect reliably.

## Why it works

See [FINDINGS.md](FINDINGS.md) for the measurements behind the changes.

## Problems

Open an issue using the template and attach logs.

## License

ESPHome's license: GPLv3 for the C++ code and MIT for the rest. See [LICENSE](LICENSE).
