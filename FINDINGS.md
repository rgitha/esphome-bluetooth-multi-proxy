# Findings

Why a stock ESPHome Bluetooth proxy stops at a few connections, and what the multi-proxy changes. Intervals are in 1.25 ms units (6 = 7.5 ms, 53 = 66.25 ms).

## 1. Summary

ESPHome uses defaults for the connection intervals that are not great for scanning and for connecting the maximum possible devices. While the hardware itself can support up to 9 connections, the ESPHome layer on top reduces that to 2 or 3.

Connection intervals are a complicated subject, and hard to get right for every situation. However, ESPHome's defaults seem almost the opposite of what's needed to connect as many devices as possible. It uses interval combinations that the Bluetooth controller firmware on the ESP32-S3 rejects, it sets interval ranges that make clashes more likely, and its fast intervals stress the radio so much that it struggles to discover new devices with just 2–3 connections.

On top of all this, it uses one GATT client per connection, which limits it to 6, because the Bluetooth stack can't support more GATT clients than that.

Many forum explanations of why it can't support more than 3 connections point to RAM or CPU limits, but neither is the cause. Nor is the radio's capacity a hard limit. The limit of 3 was carried over from the old Arduino framework, which had also set 3 without a clear basis, and past experiments with more than 3 did run into problems. The multi-proxy changes these connection settings and the GATT client model based on extensive characterization and research, so all 9 connections can be used reliably, with reasonable speed concessions.

## 2. Background

- **A connection uses radio time even when idle.** Both sides meet at every connection
  interval, exchanging empty packets if there's nothing to send. Each connection costs
  **800 / interval** connection events per second:

  | Interval | Time | Events per second |
  |---|---|---|
  | 6 | 7.5 ms | 133 |
  | 9 | 11.25 ms | 89 |
  | 12 | 15 ms | 67 |
  | 53 | 66.25 ms | 15 |

  One 2.4 GHz radio is shared by Wi-Fi, scanning and every open connection.
- **ESPHome's intervals are fixed in code:**
  - **6 (7.5 ms)** for uncached connections, while services are discovered.
  - **7–9 (8.75–11.25 ms)** after discovery and for cached connections.
  - Nothing slower. No YAML option sets the interval. A client can change the interval after connecting
    with the proxy API's **bluetooth_set_connection_params**.
- **The layers involved:** ESPHome's **esp32_ble**, **bluetooth_connection** and
  **bluetooth_proxy**, then ESP-IDF's Bluedroid host, then the BLE controller (a closed
  binary).

Each setting, the layer that sets it and the layer that uses it, for stock ESPHome and each fix. E is the multi-proxy:

![Link-count and connection-interval settings from the integration to the radio, for stock ESPHome and fixes A to E](assets/settings-chain.png)

## 3. Slots

GATT client apps registered, read from the boot log:

| connection_slots | ESP32-S3 | ESP32 |
|---|---|---|
| 6 | 6 | 6 |
| 7 | 6 | 6 |
| 8 | 6 | 6 |
| 9 | 4 | 4 |

- **6 is the limit for apps.** Bluedroid has room for 8 (**GATT_MAX_APPS**) and uses 2
  itself. ESPHome registers one app per slot; each slot beyond 6 logs:

  ```
  bluetooth_connection is marked FAILED: Registration failed; if the error was
  ESP_GATT_NO_RESOURCES, reduce the connection slots
  ```

  The proxy still reports a failed slot as free. When a client picks the failed slot, the proxy answers
  **Connect rejected, GATT app not registered** at once.
- **9 slots actually result in 4 slots.** ESPHome sets **CONFIG_BT_ACL_CONNECTIONS** to slots + 1, commented
  "+1 for ADV/SCAN". At 9 slots the value is 10, and the build ignores the value:

  ```
  warning: user value 10 on the int symbol BT_ACL_CONNECTIONS ... ignored due to being
  outside the active range ([1, 9]) -- falling back on defaults
  ```

  This host setting sizes per-connection tables, not scanning, so the extra ACL connection isn't needed.
- **One shared app reaches 7 connections,** on both chips (only 7 devices were available).
- **Limits by layer:**

  | Setting | Layer | Range / default | ESPHome sets |
  |---|---|---|---|
  | **connection_slots / max_connections** | ESPHome | 1–9 / 3 | as configured |
  | GATT client apps | ESPHome → host | one per slot | — |
  | **GATT_MAX_APPS** | host | 8, 2 used internally | fixed |
  | **CONFIG_BT_ACL_CONNECTIONS** | host | 1–9 / 4 | slots + 1 |
  | **CONFIG_BTDM_CTRL_BLE_MAX_CONN** | ESP32 controller, connections only | 1–9 / 3 | slots |
  | **CONFIG_BT_CTRL_BLE_MAX_ACT** | ESP32-S3/C3 controller, connections + scanning + advertising | 1–10 / 6 | not set |

## 4. ESP32-S3 interval refusal

- **The refusal** happens within milliseconds and never goes on air:

  ```
  BT_HCI: opcode=0x200d, status= 0d: Rejected: Resources
  Connection open failed, status=133
  ```

  **0x200d** is LE Create Connection; **0x0d** is the controller refusing it. ESPHome then
  reports reason **0x100** and status 133.
- **The rule:** the controller refuses a new connection when its interval and an open
  connection's interval are harmonics, one dividing the other evenly (equal values count).
- **Given a range, the controller picks a clashing value.** 7–9 was refused next to 24 and 80
  (8 divides both), 6–9 next to 30 and 60. A range doesn't help; a fixed value does.

Connections reached, ESP-IDF 6.1.1, 7 devices. Each new connection opens at the **Open**
interval, then changes to the **Held interval**. **R3** = refused at connection 3; a bold
**7** = all devices linked; a plain number = stopped because the next device wasn't heard.

| Held interval | Open 6 | Open 7–9 | Open 6–9 | Open 12 |
|---|---|---|---|---|
| 6 | R3 | R5 | R4 | R4 |
| 9 | R4 | 3 | 3 | 3 |
| 11 | 6 | 6 | 6 | 6 |
| 13 | 6 | 6 | 4 | 4 |
| 17 | 5 | 6 | 6 | 6 |
| 23 | 6 | **7** | **7** | **7** |
| 24 | R3 | R3 | R4 | R5 |
| 30 | R3 | 5 | R3 | **7** |
| 50 | **7** | **7** | **7** | **7** |
| 53 | **7** | **7** | **7** | **7** |
| 55 | **7** | **7** | **7** | **7** |
| 60 | R3 | **7** | R2 | R6 |
| 72 | R3 | R4 | R3 | R5 |
| 80 | **7** | R2 | R3 | **7** |

- Every refusal was where the open interval (or the value picked from the range) and the held
  one are harmonics. No refusals happened with a hold of 11, 13, 17, 23, 50, 53 or 55. ESP-IDF 5.5.6 gave the same pattern.
- **Interval changes:** a change to under 11 fails while other connections are open (ESPHome's
  step to 7–9 after discovery logs **Conn param update failed, status=19**). Changes to 12 or
  more always applied, even to a harmonic.
- **Opening at the first value that clashes with nothing open** linked 7 of 7 within 6–12,
  with and without a hold of 53 or 55.
- **Consistent with [esphome/esphome#22859](https://github.com/esphome/esphome/issues/22859)**
  (ESP32-C3, same controller family).
- **CONFIG_BT_CTRL_BLE_MAX_ACT** 6 → 10 didn't change any of these results. The setting
  is a count of activities, and the count wasn't the limit in these tests.

## 5. Scan starvation

Both chips stop hearing advertisements as fast connections add up. Starvation shows most
on the ESP32, which never refuses a connection, so starvation is the ESP32's only limit.

- **Rows stop because the next device isn't heard.** With 4–6 connections at fast intervals,
  the proxy heard **0 advertisements in 1 s** from any device with the scanner running. The
  test devices advertise every 63–200 ms.
- **A wider scan window alone doesn't fix it.** ESPHome scans 30 ms of every 320 ms while
  connections are open; raising the scan window to 320 ms didn't help with fast connections open.

Connections reached on the ESP32, ESP-IDF 5.5.6, 7 devices, 320 ms scan window (same notation;
the ESP32 had no refusals):

| Held interval | Open 6 | Open 7–9 | Open 6–9 | Open 12 |
|---|---|---|---|---|
| 6 | 6 | **7** | **7** | 6 |
| 9 | 6 | 5 | 6 | **7** |
| 11 | **7** | **7** | **7** | **7** |
| 13 | **7** | 6 | **7** | **7** |
| 17 | **7** | **7** | **7** | 6 |
| 23 | **7** | **7** | **7** | **7** |
| 24 | 6 | **7** | **7** | **7** |
| 30 | 6 | 6 | **7** | **7** |
| 50 | **7** | 6 | **7** | 6 |
| 55 | **7** | 6 | **7** | 6 |
| 60 | **7** | **7** | **7** | **7** |
| 72 | **7** | **7** | **7** | **7** |
| 80 | **7** | 6 | **7** | **7** |

- **The fewer and slower the connections, the more advertisements are heard.** Stops cluster at the fast end.
  The stops at 50 and 55 didn't repeat: a rerun linked 7 of 7, and on ESP-IDF 6.1.1 holds of
  50 and 55 linked 7 of 7 in every row.
- **Related:** [esphome/esphome#18986](https://github.com/esphome/esphome/issues/18986)
  (ESP32): an established connection at 10–12.5 ms starves Wi-Fi.

## 6. A slow held interval

- **Held at 50 or 55, every device linked** in every row on both chips with ESP-IDF 6.1.1.
  Held at 53, every device linked in every row on the ESP32-S3 (not measured on the ESP32).
- **53 is prime,** so no opening interval from 6 to 12 divides it. 55 (5 × 11) clashes with
  11. The hold must be one value (min = max), since a range lets the S3 pick a clashing value.
- **Faster holds avoid refusals but not starvation:** holds of 11–23 never caused a refusal,
  but rows stopped short because the next device wasn't heard.
- **The cost:** an exchange on an established connection waits up to 66.25 ms instead of
  about 10 ms. Discovery isn't affected, since discovery stays fast.

## 7. What the multi-proxy changes

| Problem | Change |
|---|---|
| 6 apps at most | All slots share one GATT client app (High capacity) |
| 9 slots give 4 | **CONFIG_BT_ACL_CONNECTIONS** = 9, no +1 |
| S3 sized for 5 | **CONFIG_BT_CTRL_BLE_MAX_ACT** = 10 on the S3/C3 |
| Interval refusals | Each connection opens at the first value from 6 to 12 that clashes with no open connection, and is retried at the next one if refused |
| Interval refusals and starvation | Established connections are held at 53, a single value |
| Finding devices | 160 ms scan window while connections are open (ESPHome: 30 ms) |

- **Measured:** the slot limits, one shared app reaching 7 connections, opening at
  non-clashing values, 7 of 7 devices at a hold of 50 or 55 on both chips and 7 of 7 at a hold
  of 53 on the ESP32-S3. Through the multi-proxy itself, 7 devices stayed connected on an
  ESP32-S3.
- **Not yet measured:** 9 connections (only 7 devices were available), a 53 hold on the
  ESP32, and the 160 ms scan window with 9 connections open.

## 8. Where the default of 3 came from

- Arduino-ESP32 2.0.x shipped prebuilt with ESP-IDF's defaults:
  **BTDM_CTRL_BLE_MAX_CONN = 3** on the ESP32 and **BT_ACL_CONNECTIONS = 4** on the S3/C3.
- ESPHome adopted 3 in [esphome/esphome#3971](https://github.com/esphome/esphome/pull/3971)
  (2022, "There is a limit of 3 in the Arduino framework").
- [esphome/esphome#8303](https://github.com/esphome/esphome/pull/8303) (2025) allowed 1–9 on
  ESP-IDF and kept 3 as the default. The default of 3 was never a measured radio limit.

## 9. How it was measured

- A debug-only ESPHome component replaced the proxy while it ran. It connected to a list of
  peripherals the way the proxy does, opened each connection at a set interval, optionally
  changed it to a held interval, and added connections until one failed. Intervals were read
  back from the stack, so the tables show what the connections actually ran at.
- **Hardware:** an ESP32-WROOM-32 and an ESP32-S3 N16R8.
- **Versions:** ESPHome 2026.11.2 with ESP-IDF 5.5.6, and ESPHome 2026.12.0b2 with ESP-IDF
  6.1.1.
- **Peripherals:** 7 generic BLE peripherals. Five advertise about every 63 ms. Two advertise
  about every 200 ms and move themselves to 12 (15 ms) shortly after connecting.
- The test component, the YAMLs and the raw data are in
  [esphome-ble-conn-lab](https://github.com/rgitha/esphome-ble-conn-lab).

## 10. Related

- [esphome/esphome#22859](https://github.com/esphome/esphome/issues/22859): the same S3-family
  refusal on an ESP32-C3; closed as not planned.
- [esphome/esphome#18986](https://github.com/esphome/esphome/issues/18986): ESP32 Wi-Fi
  starvation with an established connection at 10–12.5 ms; open.
- [esphome/esphome#23518](https://github.com/esphome/esphome/pull/23518): retries at 7–9 after
  two failed connects at 6 (merged); the retry doesn't change established connections.
- [esphome/esphome#23548](https://github.com/esphome/esphome/pull/23548): BLE config
  validation (merged); still accepts 9 slots.
