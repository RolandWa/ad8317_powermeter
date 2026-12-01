# R&S NRP sensors: USB-C, SCPI, and emulator implementation reference

Research date: 2026-10-23.

## 1. Scope and main conclusions

This is an emulator-oriented synthesis of the three supplied manuals, not a claim that a replacement sensor has been implemented or validated. Command names, numeric limits, and protocol identifiers are factual reference data. Explanations and implementation recommendations below are summarized independently.

**Main conclusions:**

1. **USB-C does not define the instrument protocol.** For the modern sensors, use SCPI over USB Test and Measurement Class (USBTMC). A virtual COM port carrying SCPI is not a USBTMC instrument.
2. **NRP-Z21 and NRP18S are different compatibility targets.** The older NRP-Z sensors use the NRP driver/protocol path. The newer sensors support USBTMC and an NRP legacy compatibility path. Do not combine an NRP-Z21 identity with an assumed modern USBTMC transport and expect vendor applications to work.
3. **USB recognition has several layers:** electrical attachment, USB enumeration, driver binding, VISA resource discovery, SCPI identification, and application-specific acceptance. VID/PID and `*IDN?` alone are insufficient.
4. **The manuals do not provide a complete USB clone specification.** Exact descriptors, endpoint addresses, legacy wire format, driver initialization exchanges, and vendor-application probing need additional evidence.
5. **For a new implementation, prefer a clearly identified USBTMC sensor with an authorized VID/PID and an NRP-compatible SCPI subset.** Exact vendor-device impersonation is a separate, substantially larger interoperability task.

### Sources

| Label | Supplied manual | Most relevant locations |
|---|---|---|
| A | [NRPxS(N), revision 26](NRPxSN_UserManual_en_26.pdf) | USB setup p.19; replacement of NRP-Z sensors pp.62-63; commands pp.64-148; examples pp.149-156; USB protocols and IDs pp.157-159; status pp.161-175; command index pp.187-191 |
| B | [NRP18S-xx, revision 17](NRP18S-xx_UserManual_en_17.pdf) | USB setup p.19; replacement pp.39-40; commands pp.41-119; examples pp.120-127; USB protocols and IDs pp.128-129; status pp.129-144; command index pp.154-158 |
| C | [NRP-Z11/Z21/Z31/Z41/Z61/Z211/Z221, revision 09](NRP-Z11_Z21_Z31_Z41_Z61_Z211_Z221_Manual_en_09.pdf) | PC control pp.1.2-1.5; remote-control fundamentals p.5.1; commands pp.6.1-6.30; command summary pp.6.31-6.34 |

Page references are the **printed manual pages**, not extracted-text line numbers. In A and B the PDF page numbers match the printed numbers. C uses chapter-based numbering; for example, printed p.6.2 is PDF page 42.

The companion [complete command locator](NRP_SCPI_Command_Catalog.csv) contains:

- A: 221 indexed command entries.
- B: 208 indexed command entries.
- C: 69 command entries from Table 6-8.
- Total: **498 manual-specific entries**, not 498 unique commands and not an expanded count of all aliases or query forms.

Columns identify the manual, command spelling, printed page, physical PDF page, and relative PDF link. The catalog locates the authoritative parameter descriptions; it is not a machine-readable implementation schema. Optional nodes and suffix placeholders are preserved. Three identified legacy summary-table page errors have been corrected against the detailed descriptions.

## 2. Which sensor family to emulate

| Target | Host-facing approach documented | Implications |
|---|---|---|
| NRP-Z11/Z21/etc. | NRP Toolkit USB drivers; VXI plug-and-play driver recommended; older `NrpControl.dll` mentioned | SCPI-like command descriptions do not establish that raw ASCII USBTMC is the underlying transport. C does not specify enough to implement the legacy USB wire protocol. |
| NRP8S/18S/33S/etc. and SN variants | USBTMC plus NRP legacy compatibility | Best documented path for a new SCPI-over-USB implementation. SN models additionally have network features. |
| NRP18S-10/-20/-25 | USBTMC plus NRP legacy compatibility | Separate attenuator-equipped model family with different product IDs. Do not confuse NRP18S with NRP18S-10. |

A, pp.62-63, lists NRP18S/NRP18SN as replacements for NRP-Z21. It warns that driver/software/firmware updates can be required. Power-up and enumeration can take 4-5 s for NRP-Z sensors and up to 8 s for newer sensors.

**Recommendation for this project:** implement a modern-style continuous-average SCPI personality first, without claiming full NRP-Z21 compatibility. Only choose exact NRP-Z21 emulation if an existing host application requires it and a real device/driver trace is available.

## 3. USB-C setup and PC software

### 3.1 Connection

A and B, p.19:

- Sensor to PC USB-A: R&S NRP-ZKU cable.
- Sensor to PC USB-C: R&S NRP-ZKC cable.
- Install a VISA implementation for the USBTMC path.
- The VISA installation supplies the USBTMC driver; a separate NRP-specific driver is not required for this path.
- R&S NRP-Toolkit supplies the drivers and applications needed for the NRP legacy path.
- A data-capable cable and a host port are required; charging-only cables are insufficient.

The sensor-side connector on the real instruments is not simply a USB-C receptacle. The cable adapts the sensor's host interface to the PC connector. Replacing that arrangement with a USB-C receptacle on the STM32 does not require reproducing the proprietary connector, but it does require a correct USB device implementation.

### 3.2 USB-C implementation considerations

These are general engineering requirements, not descriptor values supplied by the R&S manuals:

- Configure the board as a USB peripheral/UFP, with the correct CC termination on each CC pin for a USB-C receptacle.
- Support both cable orientations, and route USB 2.0 D+/D- correctly.
- Supply and detect VBUS appropriately for a battery-powered device.
- Advertise bus/self-powered state and current consumption truthfully. A charging circuit must also respect the available USB current.
- USB Power Delivery is not inherently needed for a USB 2.0 data instrument operating from the permitted 5 V supply arrangement.
- SuperSpeed signaling is not required merely because the connector is USB-C.
- USB full-speed can support a USBTMC implementation. It does not imply the throughput of a commercial NRP sensor.

This document does not verify the existing PCB's USB-C power or signal circuitry.

### 3.3 Expected Windows/VISA experience

For the recommended USBTMC implementation:

1. Windows enumerates the USB device.
2. A compatible USBTMC/VISA driver binds to its instrument interface.
3. The VISA resource manager discovers an instrument resource.
4. The application opens it and exchanges SCPI.

A USBTMC instrument should not require a COM port. Device Manager category and friendly name depend on the installed driver; do not make a particular display name an acceptance requirement.

VISA resource syntax:

```text
USB[board]::<vendor ID>::<product ID>::<serial number>[::INSTR]
```

Examples from the manuals:

```text
USB0::0x0AAD::0x00E2::100001::INSTR
USB0::0x0AAD::0x0148::100001::INSTR
```

The serial number here is used by USB/VISA discovery. It is distinct from, but should be consistent with, the serial number returned by SCPI identification.

## 4. Documented USB identities

R&S vendor ID: **0x0AAD**. Sources: A, p.158; B, p.129.

| Model | USB product ID |
|---|---|
| NRP8S | `0x00E2` |
| NRP8SN | `0x0137` |
| NRP18S | `0x0138` |
| NRP18SN | `0x0139` |
| NRP33S | `0x0145` |
| NRP33SN | `0x0146` |
| NRP33SN-V | `0x0168` |
| NRP40S | `0x015F` |
| NRP40SN | `0x0160` |
| NRP50S | `0x0161` |
| NRP50SN | `0x0162` |
| NRP67S | `0x024A` |
| NRP67SN | `0x024B` |
| NRP67SN-V | `0x026A` |
| NRP90S, model 02 or 03 | `0x024C` |
| NRP90SN | `0x026B` |
| NRP18S-10 | `0x0148` |
| NRP18S-20 | `0x014A` |
| NRP18S-25 | `0x014C` |

**NRP-Z21:** C does not provide a verified VID/PID/descriptor tuple. The project's existing `0x00A1` claim is not established by these manuals.

Subsequent external-source verification identifies **NRP-Z21 as VID `0x0AAD`, PID `0x0003`**:

- [RadiMation NRP-Z driver documentation](https://wiki.radimation.com/wiki/index.php/RohdeSchwarzNRPZSeriesPowermeters) explicitly maps NRP-Z21 to `0x0003` and documents an instrument descriptor of the form `USB::<vendor ID>::<product ID>::<serial number>`.
- [USB ID database listing](https://hwaddress.com/usb/0aad/) independently lists `0aad:0003` as NRP-Z21. It lists `0x0095` as NRP-Z86, not NRP-Z21.

These are external secondary sources, not a descriptor capture or an addition to the supplied manuals. They establish the model-to-ID mapping, but not the complete device/interface classes, endpoints, or protocol. A string such as `USB0::0x0AAD::0x0003::<serial>::INSTR` must be checked against the resource actually exposed by the installed driver/VISA integration; it does not establish USBTMC support.

The user's example address is not evidence of ownership of an NRP-Z21. The laboratory inventory therefore remains unchanged.

Claims that both device and interface class are `0xFF`, that a particular VISA Passport is supplied, or that SCPI is tunneled unchanged over USB still require descriptor and driver/SDK evidence. USBTMC uses interface class `0xFE` and subclass `0x03`; `bDeviceClass = 0xFE` alone is not its defining test. The supplied sources also do not establish the manufacturer's reason for choosing the legacy protocol.

Do not appropriate a manufacturer's VID/PID for a distributed product. Use identifiers you are authorized to use. A class-compliant device with its own VID/PID can be discovered by generic VISA software, but vendor software may filter it out. Even using a vendor VID/PID would not prove compatibility.

### 4.1 Descriptor blueprint for a new device

The following values are **USB class-standard guidance**, not a capture of an actual NRP descriptor:

| Item | Requirement / design choice |
|---|---|
| Device VID/PID | Authorized identity; stable across reboots |
| Manufacturer/product strings | Clearly identify the actual device/emulator |
| USB serial string | Stable, unique per unit; do not make every unit `100001` |
| Instrument interface class | `0xFE`, application-specific |
| Instrument interface subclass | `0x03`, test and measurement |
| Interface protocol | `0x00` for base USBTMC; `0x01` for USBTMC-USB488 |
| Endpoint zero | Standard enumeration and class control requests |
| Bulk OUT | Commands and host-to-device USBTMC messages |
| Bulk IN | Device response messages |
| Interrupt IN | As required by the selected USB488 capabilities, especially SRQ; keep descriptors and capability flags consistent |
| Full-speed bulk maximum packet size | Typically 64 bytes in the proposed implementation; this is not a documented R&S endpoint capture |

Class/subclass/protocol belong to the **interface descriptor**. Do not blindly place them in the device descriptor of a composite device. Endpoint numbers, configuration layout, `bcdDevice`, string contents, and exact R&S capabilities are not specified by these manuals.

If a USB profile is changed, detach and re-enumerate; changing descriptor variables in RAM does not update an already-enumerated host session.

## 5. USBTMC transport: more than an ASCII parser

Architecture:

```text
PC application
  -> VISA
    -> USBTMC driver
      -> USB control/bulk transfers
        -> USBTMC message handling
          -> SCPI parser and response queue
            -> measurement state machine
              -> simulated source or AD8317 acquisition/calibration
```

An ordinary PC application cannot turn a normal USB host port into a USB peripheral just by returning an identification string. Physical USB emulation needs device-capable hardware, such as the project's STM32, or a suitable USB gadget controller. A TCP/software simulator is useful for SCPI tests but does not validate USB enumeration.

### 5.1 Bulk-message behavior

USBTMC uses a 12-byte message header:

- Message ID.
- Nonzero transaction tag and its bitwise inverse.
- Reserved byte.
- Little-endian transfer size.
- Message-specific attributes and remaining fields.

Important transactions:

1. Host sends `DEV_DEP_MSG_OUT` (message ID 1) with SCPI payload.
2. A query causes the SCPI layer to prepare response data.
3. Host sends `REQUEST_DEV_DEP_MSG_IN` (message ID 2) to request response bytes.
4. Device returns `DEV_DEP_MSG_IN` (message ID 2) with response payload and appropriate end-of-message indication.

Do not send unframed ASCII straight to a bulk endpoint. Conversely, do not expose USBTMC headers to the SCPI parser. Handle transfer-size bounds, matching tags, end-of-message, four-byte message alignment/padding, and fragmented messages. Padding is not SCPI data. In an IN request the transfer size is the requested maximum, not a following payload length.

The exact attribute fields differ between message types. For example, a request can carry a termination-character setting. Use the specification or a mature stack rather than treating all header tails as reserved zeros.

### 5.2 Control requests and recovery

Implement the mandatory class requests for the chosen USBTMC version, including capability discovery and the required abort/clear procedures. Relevant request families include:

- `GET_CAPABILITIES`
- `INITIATE_ABORT_BULK_OUT`, `CHECK_ABORT_BULK_OUT_STATUS`
- `INITIATE_ABORT_BULK_IN`, `CHECK_ABORT_BULK_IN_STATUS`
- `INITIATE_CLEAR`, `CHECK_CLEAR_STATUS`
- Standard endpoint halt clearing/recovery
- USB488 status-byte/trigger/remote-local behavior when advertised

VISA clear, USBTMC transport clear, SCPI `*CLS`, and SCPI `*RST` are different operations. Keep their effects separate.

Reuse an existing USBTMC class implementation if compatible with the MCU and USB stack. TinyUSB has a USBTMC device class and example. Its capability flags, descriptors, callbacks, and implemented behavior must agree. This research does not establish whether TinyUSB is the best fit for the project's current firmware.

External implementation references:

- [USB-IF Test & Measurement Class specification](https://www.usb.org/document-library/test-measurement-class-specification)
- [TinyUSB USBTMC device-class reference](https://docs.tinyusb.org/en/latest/reference/class/usbtmc.html)
- [TinyUSB USBTMC device example](https://docs.tinyusb.org/en/latest/examples/device/usbtmc.html)

## 6. SCPI parsing and response rules

Source conventions: A, pp.64-65; B, pp.41-42; C, p.6.1. General SCPI parser rules below supplement the instrument-specific descriptions.

- Uppercase letters in a documented mnemonic define its short form; lowercase letters extend its long form. Support valid short and long forms case-insensitively, not arbitrary prefix matching.
- `SENSe:FREQuency 1e9` and `SENS:FREQ 1e9` express the same setting.
- Square brackets denote optional nodes; do not transmit the brackets.
- `<Sensor>` and `<Channel>` are suffix placeholders, not literal input.
- Modern sensing and fetching commands use sensor suffix 1. Zero-calibration documentation allows channel suffixes 1-4 where channels exist; do not advertise nonexistent channels.
- A trailing `?` requests a response. Most settings have query forms unless documented as event-only or setting-only.
- Accept documented quoted string parameters, numeric exponents, booleans, units, and SI prefixes.
- Parse semicolon-separated program-message units and SCPI relative paths correctly. A leading `:` restarts from the root. Do not split semicolons or commas inside quoted strings or binary blocks.
- Use LF for ordinary text response termination. Handle transport end-of-message independently of text LF and USB packet boundaries.
- Do not assume one USB packet equals one complete SCPI message.
- Use locale-independent numbers: decimal point, not decimal comma.
- Ordinary setting/event commands do **not** produce `OK` replies. An unsolicited reply desynchronizes subsequent queries.
- Unsupported commands, invalid values, unavailable functions, and malformed blocks need explicit SCPI error handling, not fabricated measurements or unconditional success.
- `MIN`/`MAX` limit queries matter: A's examples use `BUFF:SIZE? MAX`. Implement the forms actually advertised by the selected command schema.

### 6.1 Common commands

Modern command set, A pp.65-69 and B pp.42-46:

| Command | Interaction / purpose |
|---|---|
| `*IDN?` | Identification string: manufacturer, model, serial, firmware |
| `*RST` | Reset to the documented defaults; not a factory-calibration erase |
| `*CLS` | Clear status/event/error information; A says enable and transition masks are retained |
| `*TRG` | Trigger only while waiting for trigger with source `BUS` |
| `*TST?` | Run self-test; zero means success |
| `*OPC` / `*OPC?` | Set ESR operation-complete when preceding work finishes / wait and return `1` |
| `*WAI` | Prevent subsequent execution until preceding work is finished |
| `*ESR?` / `*ESE[?]` | Read-and-clear standard events / configure event enable mask |
| `*STB?` / `*SRE[?]` | Read status byte / configure service-request enable |
| `*SAV n` / `*RCL n` | Save/recall state slots 0-9 |
| `*OPT?` | Installed options |
| `*IST?` / `*PRE[?]` | Individual status / parallel-poll enable mask |

C documents only `*IDN?`, `*RST`, `*TRG`, and `*TST?` in its common-command section. Do not assume the modern set exists on the legacy transport.

C gives the legacy identification structure:

```text
ROHDE&SCHWARZ,NRP-Z21,<serial number>,<firmware version>
```

The modern manuals describe the fields but do not establish the exact manufacturer/model punctuation for every firmware. Capture an actual response if exact string matching matters.

## 7. Measurement command interactions

### 7.1 State machine

Sources: A, pp.73-81; B, pp.50-58; C, pp.6.26-6.27.

```text
IDLE
  -- INIT / INIT:IMM --> WAITING_FOR_TRIGGER
  -- INIT:CONT ON ---> WAITING_FOR_TRIGGER

WAITING_FOR_TRIGGER
  -- accepted trigger --> MEASURING

MEASURING
  -- partial acquisition --> averaging / repetition as configured
  -- result complete --> publish result and update status
       -> WAITING_FOR_TRIGGER if further results or continuous mode required
       -> IDLE otherwise
```

`INIT` arms/starts the configured operation; it does not change a BUS trigger to immediate. `TRIG:SOUR IMM` eliminates the wait for a trigger event. A single initiated sequence can produce multiple results through `TRIG:COUN`.

Important distinctions:

- `SENS:FUNC "POW:AVG"` chooses the continuous-average **measurement function**. It does not enable endless measurement.
- `INIT:CONT ON` enables continuous **initiation**.
- `FETC?` retrieves measurement results. It is not documented as an instruction to take a fresh ADC snapshot.
- `INIT:CONT OFF` ends continuous initiation and returns to idle.
- `ABOR` during a single operation returns to idle.
- `ABOR` during continuous initiation re-enters waiting-for-trigger and can immediately restart. Use `INIT:CONT OFF` when a definite stop is required.
- `TRIG:IMM` is a generic trigger override while armed, independent of the selected source and trigger delay. It is not equivalent to `*TRG`.

### 7.2 Function, measurand, and result query

| Configuration | Meaning / interaction |
|---|---|
| `SENS:FUNC "POW:AVG"` | Continuous average |
| `SENS:FUNC "POW:BURS:AVG"` | Burst average |
| `SENS:FUNC "POW:TSL:AVG"` | Timeslot average |
| `SENS:FUNC "XTIM:POW"` | Power versus time / trace |
| `CALC:FEED "POW:AVER"` | Select average measurand for fetch; configure before initiation |
| Other `CALC:FEED` choices | Peak/random measurands or corresponding trace forms; A pp.71-72 gives mode-dependent choices |
| `SENS:AUX NONE / MINM / RNDM` | Select auxiliary trace measurands; changes the structured trace-data response |
| `FETC?` | Last valid result of the selected measurand |
| `FETC:ARR?` | Buffered continuous-average result |
| `FETC:POW:BURS?` | Burst result |
| `FETC:POW:TSL?` | Timeslot result |
| `SENS:TRAC:DATA?` | Structured trace data, including enabled auxiliary data |

`READ?` and `MEAS?` are **not listed** in the supplied command indexes. Do not promise them as R&S commands on the basis of these manuals. If offered as project extensions, document their semantics separately.

### 7.3 Frequency and corrections

Sources: A, pp.102-110; B, pp.78-87; C, pp.6.9-6.17.

| Command | Documented modern behavior / limits |
|---|---|
| `SENS:FREQ <Hz>` | Select frequency-response correction; reset 50 MHz; model-dependent maximum |
| `SENS:CORR:OFFS <dB>` | Fixed correction, -200 to +200 dB; reset 0 dB |
| `SENS:CORR:OFFS:STAT ON/OFF` | Enable correction; reset OFF |
| `SENS:CORR:DCYC <percent>` | Duty-cycle correction parameter, 0.001-100%; reset 1% |
| `SENS:CORR:DCYC:STAT ON/OFF` | Enable duty correction; reset OFF; continuous-average mode |
| `SENS:CORR:SPD:LIST?` | Enumerate loaded S-parameter correction datasets |
| `SENS:CORR:SPD:SEL <n>` | Select dataset 1-1999; default can be calibration-dependent |
| `SENS:CORR:SPD:STAT ON/OFF` | Enable selected dataset; default can be calibration-dependent |
| `SENS:SGAM:MAGN <value>` | Source reflection magnitude, 0-1; reset 0 |
| `SENS:SGAM:PHAS <degrees>` | Source reflection phase, -360 to +360; reset 0 |
| `SENS:SGAM:CORR:STAT ON/OFF` | Enable mismatch correction; reset OFF |
| `SENS:IGAM:MAGN? / PHAS? / EUNC?` | Input reflection and uncertainty information at the configured frequency |

The sensor does not discover RF frequency from the applied signal. Set the carrier frequency, or the center frequency of a broadband signal, before measuring.

For a simple fixed-loss/duty-correction implementation, the intended reference-plane relationships are:

```text
P_corrected_W = P_sensor_W * 10^(offset_dB/10)       if offset enabled
P_pulse_W     = P_average_W / (duty_percent/100)    if duty correction enabled
P_dBm        = 10 * log10(P_W / 0.001)
```

Positive offset compensates an attenuator before the sensor; negative offset compensates an amplifier. Enabling offset is separate from setting its value.

S-parameter and gamma correction are not reducible to those simple equations. Dataset selection, calibration, source reflection, and the effective measurement reference plane interact. After loading user calibration data, repeat S-parameter dataset selection and enable commands (A, p.128).

The supplied R&S manuals do not establish `CALC:GAIN` as their offset command.

### 7.4 Averaging, aperture, and throughput

Modern limits/defaults below are from A, pp.88-102. The catalog points to B's corresponding descriptions; C has different limits.

| Command | Range / reset / interaction |
|---|---|
| `SENS:AVER:STAT` | ON/OFF; reset ON |
| `SENS:AVER:COUN` | 1-65536; reset 4 |
| `SENS:AVER:COUN:AUTO` | ON/OFF/ONCE; reset ON; OFF retains the previously determined factor, so set the desired count explicitly |
| `SENS:AVER:COUN:AUTO:TYPE` | RESolution or NSRatio; reset RES |
| `...:RES` | 1-4; reset 3 |
| `...:NSR` | 0.0001-1 dB; reset 0.01 dB |
| `...:MTIM` | 0.01-999.99 s; reset 4 s; relevant to noise-ratio averaging |
| `...:SLOT` | 1-128, and must identify a configured timeslot; reset 1 |
| `SENS:AVER:TCON REP/MOV` | Reset REP; controls when results become available |
| `SENS:AVER:RES` | Clear previous averaging history; does not eliminate settling time |
| `SENS:POW:AVG:APER` | 8 us-2 s in A; reset 20 ms; lower end relates to fast unchopped operation |
| `SENS:POW:AVG:SMO:STAT` | Smoothing ON/OFF; reset OFF |
| `SENS:POW:AVG:FAST` | Reset OFF; ON disables chopping and enforces average count 1 |

`REP` publishes a completed average after the required acquisitions. `MOV` can publish intermediate/moving averages; early values have higher noise until the averaging window fills.

For the normal chopped continuous-average mode, A gives:

```text
measurement_time = 2 * average_count * aperture
                 + (2 * average_count - 1) * 100 us
```

For fast unchopped mode:

```text
measurement_time = aperture
```

A and B discuss up to 100,000 results/s in the fast mode. This is a commercial-sensor capability, **not** an established AD8317/STM32 system capability. Smoothing is also not the same operation as increasing average count.

### 7.5 Trigger configuration

Sources: A, pp.82-87; B, pp.59-64.

| Command | Modern range / reset / interaction |
|---|---|
| `TRIG:SOUR` | HOLD, IMM, INT, BUS, EXT1/EXTernal1, EXT2/EXTernal2; reset IMM |
| `TRIG:COUN` | 1-8192; reset 1; number of results in an initiated sequence, not averaging factor |
| `TRIG:SLOP` | Positive/negative; reset positive |
| `TRIG:LEV` | 1e-7-0.2 W in A and B; reset 1e-6 W; active for internal source |
| `TRIG:LEV:UNIT` | W, DBM, DBUV; reset W; applies to bare trigger-level numbers |
| `TRIG:DEL` | -5 to +10 s; reset 0 |
| `TRIG:DEL:AUTO` | Reset OFF; automatically accounts for settling; explicit longer delay takes precedence |
| `TRIG:DTIM` | 0-10 s; reset 0; dropout qualification before retriggering |
| `TRIG:HOLD` | 0-10 s; reset 0; ignore triggers during holdoff |
| `TRIG:HYST` | 0-10 dB; reset 0 |
| `TRIG:ATR:STAT` | Reset OFF; automatic artificial trigger, documented with trace-mode restrictions |
| `TRIG:ATR:DEL` | 0.1-5 s; reset 0.3 s |
| `TRIG:ATR:EXEC?` | Count results triggered artificially |
| `TRIG:EXT2:IMP` | HIGH about 10 kohm / LOW 50 ohm; reset HIGH |
| `TRIG:SEND:PORT / STAT` | Select external trigger output and enable sender; reset EXT1/OFF |
| `TRIG:SYNC:PORT / STAT` | Select synchronization output and enable synchronization; reset EXT1/OFF |

Level and correction settings interact: A states the trigger threshold is referenced to enabled S-parameter/offset correction data. Do not implement a completely independent uncorrected comparator while claiming identical behavior.

HOLD needs `TRIG:IMM`. BUS normally uses `*TRG` after initiation. External trigger selection needs actual trigger hardware or an explicit simulated event source.

### 7.6 Buffered acquisition

Source: A, pp.122-124 and 152-154.

| Command | Behavior |
|---|---|
| `SENS:POW:AVG:BUFF:SIZE` | 1-8192; reset 1 |
| `SENS:POW:AVG:BUFF:STAT` | Enable buffering; reset OFF |
| `SENS:POW:AVG:BUFF:CLE` | Clear stored results |
| `SENS:POW:AVG:BUFF:COUN?` | Current result count |
| `SENS:POW:AVG:BUFF:DATA?` | Read available data even if the buffer is not full |
| `FETC:ARR?` | Fetch buffered continuous-average results |

Short forms such as `BUFF:SIZE`, `SENS:BUFF:SIZE`, and fully qualified forms are documented through optional nodes.

Set trigger count and buffer size consistently. A typical N-result acquisition uses `TRIG:COUN N`, `BUFF:SIZE N`, buffering enabled, then one `INIT`. A's p.123 distinguishes `BUFF:DATA?` from a fetch that returns buffered results only when the buffer is full. Buffer-draining, concurrent-reading, and overrun edge cases should be checked against the intended firmware/application; do not infer an arbitrary ring-buffer policy from the size parameter.

### 7.7 Burst, timeslot, and trace features

| Feature / commands | Required behavior and key modern settings |
|---|---|
| Burst `SENS:POW:BURS:DTOL` | End-of-burst dropout tolerance; A range 0-0.3 s, reset 1 us |
| `SENS:POW:BURS:LENG?` | Measured burst duration |
| Timeslot `SENS:POW:TSL:AVG:COUN` | 1-128 slots; reset 8 |
| `...:WIDT` | Slot width 10 us-0.1 s; reset 1 ms |
| `...:EXCL:MID:OFFS:TIME` / `...:MID:TIME` / `...:MID:STAT` | Per-slot excluded interior interval; offset/length 0-0.1 s, reset 0/0/OFF |
| `SENS:TIM:EXCL:STAR / STOP` | Exclude beginning/end intervals in burst or timeslot measurement; A range 0-1 s, reset 0 |
| `SENS:TRAC:POIN` | 1-100000 points; reset 260 |
| `SENS:TRAC:TIME` | 10 us-3 s; reset 10 ms |
| `SENS:TRAC:OFFS:TIME` | Offset trace time origin; allowed range depends on trigger delay; reset 0 |
| `SENS:TRAC:AVER:COUN / STAT / TCON` | Trace averaging 1-65536, reset 4/ON/REP |
| `SENS:TRAC:REAL` | Reset OFF; ON bypasses trace averaging settings |
| `SENS:TRAC:MPW?` | Query attainable time resolution |

Trace time divided by point count determines requested point interval; it does not prove the acquisition hardware can resolve that interval. Timeslot boundaries must be aligned using trigger delay. Invalid start/end exclusions can make measurement impossible and create a static error. A separately documents that oversized *interior* slot exclusion can produce 0 W without an error; do not conflate those cases.

## 8. Units and exact output shapes

Sources: A, pp.120-126; B, pp.97-103.

| Command | Values / reset |
|---|---|
| `UNIT:POW` | W, DBM, DBUV; **reset W** |
| `FORM:DATA` | ASCii with optional precision 0-12, or REAL,32 / REAL,64; reset ASCii,0 |
| `FORM:BORD` | NORMal = **little-endian**, SWAPped = big-endian; reset NORMal |
| `FORM:SREG` | ASCII, HEX, OCT, BIN; reset ASCII; changes `*STB?` output format |

The byte-order meaning above is specific to these manuals; do not substitute a generic assumption that NORMal always means big-endian.

Example conversion:

```text
-15.42 dBm = approximately 2.8708e-5 W
```

After reset, a result for this power is in watts, not `-15.42`. Only after `UNIT:POW DBM` should the logarithmic value be returned. Define valid handling of zero/negative corrected linear readings; do not pass them blindly to `log10` or fabricate a finite dBm value.

Ordinary ASCII arrays use comma-separated numeric values. Binary numeric arrays use IEEE 488.2 definite-length blocks:

```text
#<digit-count><payload-byte-count><payload><LF>
```

For three REAL,32 values, the payload is 12 bytes and the header is `#212`. The byte count excludes the block header and the trailing LF. Binary payloads may contain LF, semicolon, NUL, and comma bytes; read by length, not delimiters.

### 8.1 Structured trace response is a different format

`SENS:TRAC:DATA?` has a definite-length outer block. Within its payload each measurand section contains:

1. A three-byte type such as `AVG`, `MIN`, `MAX`, or `RND`.
2. The data type marker `f`.
3. One ASCII digit giving the number of digits in the following sample count.
4. That ASCII sample count.
5. That many four-byte IEEE754 **little-endian** samples.

For example, the section prefix for 100 average samples is `AVGf3100`, followed by 400 sample bytes. Auxiliary measurands append further sections. Do not treat this as just a naked REAL,32 array or assume that `FORM:BORD` changes this explicitly specified internal format.

## 9. Zeroing, calibration, and persistent configuration

Sources: A, pp.127-131; B, pp.104-108; C, pp.6.3-6.4.

| Command | Behavior |
|---|---|
| `CAL1:ZERO:AUTO ONCE` | Perform zero calibration; modern command's only accepted action parameter is ONCE |
| `CAL1:ZERO:AUTO?` | OFF when no zero operation is in progress |
| `CAL:DATA[?]` / `CAL:DATA:LENG?` | Factory calibration block transfer / byte length |
| `CAL:USER:DATA[?]` / `CAL:USER:DATA:LENG?` | User calibration data transfer / byte length |
| `*SAV n` / `*RCL n` | Configuration snapshots; do not confuse with calibration storage |

Modern zeroing is synchronous and can take more than 8 s. Remove RF input first. While zeroing runs, other communications can time out. Use a suitably long timeout and do not poll aggressively during the operation. Afterwards inspect `SYST:SERR?`; A gives 0 for success and -240 for zero-calibration failure.

The legacy zero command shows OFF/ON/ONCE in its syntax. C says both ON and ONCE perform zeroing, whereas OFF is ignored. Its query is documented as returning `1 (= OFF)`, an unusual encoding that should be confirmed with the actual legacy driver rather than normalized by assumption. Reset does not erase its current zero offsets.

Neither factory calibration block contents nor a commercial sensor's calibration algorithms are specified sufficiently to reproduce them. A project's calibration EEPROM format need not imitate that opaque format. Reject unsupported commercial calibration/firmware blocks explicitly rather than applying them to project storage.

## 10. Errors, synchronization, and status

### 10.1 Error queues

Source: A, pp.143-148.

| Query | Effect |
|---|---|
| `SYST:ERR?` | Pop oldest SCPI communication error, returning code and description |
| `SYST:ERR:ALL?` | Return and remove all unread communication errors |
| `SYST:ERR:CODE?` / `CODE:ALL?` | Equivalent error-code-only forms |
| `SYST:ERR:COUN?` | Current communication-error count |
| `SYST:SERR?` | Static errors from conflicting/impossible operating settings |
| `SYST:SERR:LIST?` / `LIST:ALL?` | Read recorded static-error changes |
| `STAT:QUE?` | Status queue interface; see the selected manual |

An empty error queue is represented by zero/no-error, for example `0,"No error"`. Preserve FIFO behavior and do not silently return success for unsupported commands.

For a new SCPI implementation, standard error categories such as undefined header, data out of range, execution error, and query error should feed the appropriate event/status bits. Exact queue depth, overflow policy, and every error string need capture or a fuller command schema if byte-exact compatibility is required.

### 10.2 Registers and events

The catalog includes all listed register commands. The main families are:

- `STAT:DEV`
- `STAT:QUES`, with POWer, CALibration, and WINDow subregisters
- `STAT:OPER`, with CALibrating, MEASuring, TRIGger, SENSe, LLFail, and ULFail subregisters
- Common event/status registers `*ESR`, `*ESE`, `*STB`, `*SRE`

For the relevant families:

- `COND?` reports current conditions; reading does not clear them.
- `EVEN?` reports latched transitions; reading clears the event latch.
- `PTR` and `NTR` select positive/negative transitions.
- `ENAB` selects which events contribute to the parent's summary.
- `STAT:PRES` restores the documented status-register setup.

Important bits from A:

| Register | Bit | Meaning |
|---|---|---|
| `STAT:OPER:MEAS:COND?` | 1, mask 2 | Measurement running |
| `STAT:OPER:TRIG:COND?` | 1, mask 2 | Waiting for trigger |
| `STAT:OPER:CAL:COND?` | 1, mask 2 | Calibrating |
| `STAT:DEV:COND?` | 7, mask 128 | Legacy interface owns settings |
| `STAT:DEV:COND?` | 8, mask 256 | Reference PLL locked |
| ESR | 0 | Operation complete |
| ESR | 2 / 3 / 4 / 5 / 7 | Query / device-dependent / execution / command error / power on |
| STB | 2 / 3 / 4 / 5 / 6 / 7 | Error queue / questionable / message available / ESB / request summary / operation summary |

Measurement-complete event detection used by the manual:

```text
STAT:OPER:MEAS:NTR 2
STAT:OPER:MEAS:PTR 0
STAT:OPER:MEAS:EVEN?      [read once to clear old events]
INIT
... trigger and wait ...
STAT:OPER:MEAS:EVEN?      [completion detected when result & 2 is nonzero]
```

Configure and clear event latches **before** initiating a very fast measurement to avoid losing its completion transition. A constant `0` for every status query can cause real host software to wait forever even if numeric fetch works.

`*OPC?` is not a synonym for "some ADC data exists." It waits for preceding operations to complete and returns 1. Do not put a blocking completion query ahead of the BUS trigger needed to complete that operation. USB488 transport-trigger support and SCPI `*TRG` are also separate surfaces.

### 10.3 Modern legacy-interface locking

A, p.164, and B, p.133, describe a priority rule: after the NRP legacy interface issues a setting, other SCPI channels become query-only. A setting through another channel produces:

```text
-200,"Execution error; sensor in LEGACY mode"
```

Closing the legacy connection releases that mode. Merely opening a VISA connection does not document a way to switch the USB protocol. No `SYST:COMM:USB:PROT` selection command is established by the supplied manuals.

## 11. Remaining command families and host feature discovery

The full names and page locations are in the catalog. These surfaces matter beyond a minimal numeric power reading:

| Family | Purpose / dependency |
|---|---|
| `SENS:RANG`, `RANG:AUTO`, `RANG:CLEV` | Three-path selection in modern descriptions; reset 2/ON/0 dB; crossover offset -20 to 0 dB |
| `SENS:ROSC:SOUR` | Internal/external/host reference; boots internal but `*RST` retains source selection |
| `SYST:HELP:HEAD?` | Supported command headers |
| `SYST:HELP:SYNT? '<command>'` | Parameter syntax for one command |
| `SYST:HELP:SYNT:ALL?` | Implemented command/parameter information as block data |
| `SYST:PAR?` | XML command information, including defaults, min/max, parameters and limits where available |
| `SYST:PAR:DELT?` | XML information for settings differing from reset defaults |
| `SYST:LANG` | Documented language SCPI |
| `SYST:VERS?` | SCPI language version, example 1999.0; not firmware version |
| `SYST:INFO?`, `SYST:INFO:SUPP?` | Sensor/support information |
| `SYST:DFPR?`, `SYST:DFPR:HIST:COUN?`, `...:ENTR?` | Device-footprint and history information; structured metadata |
| `SYST:SENS:NAME` | Sensor name |
| `SYST:LED:COL`, `SYST:LED:MODE` | Status-display configuration |
| `SYST:RUT`, `SYST:SUT` | Result and status update timing; legacy-only effectiveness is documented |
| `SYST:MINP?`, `SYST:MINP:UNIT`, `SYST:TLEV?` | Minimum power and level/limit information |
| `SYST:TRAN:BEG`, `SYST:TRAN:END` | Bracket a series of configuration changes; C explicitly defers conflicting-parameter limit checks until END |
| `TEST:SENS? [item]` | Detailed self-test, distinct from scalar `*TST?` |
| `SYST:PRES`, `SYST:INIT` | Preset/initialize; see caveats below |
| `SYST:REB`, `SYST:REST` | Reboot / restart firmware |
| `SYST:FWUP`, `SYST:FWUP:STAT?` | Firmware-block update and status; not safe to pretend to support on custom hardware |
| `SYST:COMM:NETW:*` | Network configuration/status; applies to network-capable models |
| `SYST:SEC:PASS:SEC`, `SYST:SEC:PASS:USER` | Security/user password management on the applicable models |
| Legacy `SENS:SAMP` | FREQ1/FREQ2 sampling selection; do not automatically add it to a modern personality |

In the supplied indexes, B's 208 commands are a subset of A's 221. The additional 13 are 11 network-configuration commands and 2 password commands. This comparison is of command headers, not proof that every shared header has identical parameter limits or firmware behavior.

**Special behavior / manual ambiguities:**

- A's `*RST` description calls it equivalent to preset, but the detailed `SYST:PRES` description says continuous initiation, average termination control, and trace average count are retained by preset. Implement the detailed selected-command behavior; do not assume every reset-like command is identical.
- `SYST:INIT` is documented to output a complete list of supported commands/parameters in addition to initialization. It is an exception to the ordinary no-reply rule for settings/events; exact serialization needs verification.
- The legacy summary table has inconsistent page references in places, including trace averaging/offset and transaction begin. Read the detailed description when a locator seems off.
- Exact XML/block contents for feature discovery are not supplied as a complete per-model schema. Capture them rather than inventing them.

### 11.1 Best way to obtain a real device's exact supported schema

On a modern sensor, with only one control application connected:

```text
*IDN?
SYST:VERS?
SYST:HELP:HEAD?
SYST:HELP:SYNT:ALL?
SYST:PAR?
SYST:HELP:SYNT? 'sens:aver:coun'
```

Store block responses as raw bytes using length-aware reads. Record model, firmware version, and USB descriptors alongside them. These queries are particularly useful because firmware and model differences cannot be resolved from a shared manual alone.

## 12. Example interactions

The following are independent, original example sequences based on the documented commands. They are reference transactions, not hardware-tested scripts.

### 12.1 One continuous-average result in dBm

Send each setting without expecting a reply:

```text
*RST
*CLS
SENS:FUNC "POW:AVG"
SENS:FREQ 1e9
UNIT:POW DBM
FORM:DATA ASC
SENS:AVER:COUN:AUTO OFF
SENS:AVER:COUN 4
TRIG:SOUR IMM
INIT:CONT OFF
INIT
```

Then query:

```text
FETC?
```

Wait for the valid result. For a deterministic simulated -15.42 dBm source, the text response could be `-1.542000E+01` followed by LF; exact digits depend on the configured formatter.

Finally:

```text
SYST:ERR?
```

Expected when successful: zero/no-error. This does not test USB framing if run only against a TCP simulator.

### 12.2 BUS-triggered result

After configuring the function, frequency, units, and averaging:

```text
INIT:CONT OFF
TRIG:SOUR BUS
INIT
*TRG
FETC?
```

Do not issue `*TRG` before arming. Do not place a blocking `FETC?` or completion query before the trigger if the command channel cannot execute the trigger while that query is pending.

### 12.3 External 30 dB attenuator

```text
SENS:CORR:OFFS 30
SENS:CORR:OFFS:STAT ON
```

The reading is now referenced to the attenuator input. Do not add the same external attenuation again in host software.

### 12.4 Four buffered results

```text
INIT:CONT OFF
TRIG:SOUR IMM
SENS:BUFF:SIZE 4
SENS:BUFF:STAT ON
TRIG:COUN 4
FORM:DATA REAL,32
FORM:BORD NORM
INIT
FETC:ARR?
```

Decode the four floats as little-endian, using the returned block length. For BUS operation, use the measurement-complete event handshake and trigger each required acquisition/result as described by the manual's buffered example; do not assume a burst of back-to-back trigger commands will be accepted while the sensor is measuring.

### 12.5 Continuous acquisition

```text
TRIG:SOUR IMM
INIT:CONT ON
```

Retrieve results using the chosen scalar/buffer policy. Stop with:

```text
INIT:CONT OFF
```

Do not use `ABOR` alone as the continuous-stop implementation.

## 13. Legacy versus modern limits: do not mix personalities

| Setting | Legacy C | Modern A |
|---|---|---|
| Average count | 1-65536 | 1-65536 |
| Average aperture | 10 us-0.3 s | 8 us-2 s, with fast-mode qualification |
| Continuous-average buffer size | 1-1024 | 1-8192 |
| Trace average count | 1-8192; C describes rounding to a power of two | 1-65536 |
| Trace points | 1-1024; reset 100 | 1-100000; reset 260 |
| Trace duration | 100 us-0.3 s | 10 us-3 s |
| Burst dropout tolerance | 0-3 ms; reset 100 us | 0-0.3 s; reset 1 us |
| Start/end excluded intervals | Start 0-0.1 s; stop 0-3 ms | Both 0-1 s |
| Trigger count | Up to 2^31 as printed in C | 1-8192 |
| Zero action | ON or ONCE zeroes; OFF ignored | ONCE action; OFF query result |
| Standard result fetch/unit/format interfaces | Modern `FETC`/`UNIT`/`FORM` interfaces not listed | Explicitly documented |

C's results can appear asynchronously through its toolkit interface. The absence of a modern fetch command in C must not be "fixed" by assuming the legacy USB device speaks the modern protocol.

C also defines trace point intervals using trace length divided by `N-1`, whereas A describes division into as many intervals as trace points. Preserve the chosen personality's time-axis convention and confirm endpoint/sample timing with an actual trace capture.

## 14. Gaps and corrections in the current project DRD

Relevant existing text: [Micro RF Power Meter DRD, sections 4-5](../Micro_RF_Power_Meter_DRD.md).

| Current assumption | Research finding / needed correction |
|---|---|
| NRP-Z21 with PID `0x00A1` and USBTMC | PID not verified by supplied manuals; NRP-Z21 transport is not established as USBTMC. Select a coherent target. |
| Replacing VID/PID/product strings gives native integration | Driver binding, actual protocol, schema, and application probing also matter. |
| `*RST`, `SENS:FREQ`, `CALC:GAIN` return `OK` | Ordinary SCPI settings/events do not return acknowledgments. `CALC:GAIN` is not established as the R&S offset command. |
| `READ?` and `FETC?` both start an ADC snapshot | `READ?` is not listed; `FETC?` retrieves an initiated measurement result. |
| Fetch always returns dBm | Modern reset unit is W. Honor `UNIT:POW`. |
| Reset restores an external 30 dB user correction | Modern offset resets to 0 dB and disabled. Keep immutable board calibration separate from user reference-plane offset. |
| Exact vendor identity is enough for vendor software | Legacy initialization, discovery metadata, errors, timing, and possibly proprietary requests still need testing. |

The supplied PDFs are R&S documents. They do **not** verify the DRD's Keysight U2000A VID/PID, transport assumptions, command behavior, or BenchVue compatibility.

No firmware or DRD behavior has been changed as part of this research.

## 15. Recommended implementation boundaries

### First milestone: generic VISA-compatible continuous-average sensor

Implement:

- Authorized identity and correct USBTMC enumeration/transport/recovery.
- `*IDN?`, `*RST`, `*CLS`, `*OPC[?]`, `*WAI`, `*TST?`.
- `SENS:FREQ[?]`, `SENS:FUNC[?]` with only supported functions advertised.
- `UNIT:POW[?]`, `FORM:DATA[?]`; add binary/border support if advertised.
- `SENS:CORR:OFFS[?]`, `SENS:CORR:OFFS:STAT[?]`.
- Averaging settings matching the implemented acquisition path.
- `INIT[:IMM]`, `INIT:CONT[?]`, `ABOR`, `TRIG:SOUR[?]`, `*TRG`, `TRIG:IMM`.
- `FETC?` with real result-valid state.
- Error FIFO, completion events, and status behavior sufficient for selected host clients.
- Zeroing with a clearly defined project-specific analog/calibration implementation.

Keep transport, parser, measurement scheduler, calibration, and result formatting separate. Use linear power for power-domain averaging/conversion when that is what the selected measurement function requires.

Do not simulate peak/trace capabilities by relabeling slow average readings. An AD8317 log detector is not a drop-in replacement for a commercial multipath diode sensor's bandwidth, waveform response, pulse timing, accuracy, or calibration. A synthetic software mode can provide those shapes for host testing, but it must be distinguished from hardware measurements.

### Later milestones

1. Buffering and throughput under realistic USB full-speed constraints.
2. Full status/SRQ integration.
3. Trace/burst/timeslot support only where the acquisition hardware or explicit simulator supports it.
4. Device metadata/schema needed by the actual intended host application.
5. Legacy NRP emulation only if required and supported by driver/wire-protocol evidence.

## 16. Evidence still required for exact compatibility

| Missing detail | How to obtain it |
|---|---|
| Exact device/configuration/interface/endpoint/string descriptors | USBView or a descriptor dump from the target device, including all configurations |
| USB488 capability bits and class responses | USB capture plus `GET_CAPABILITIES`; compare with the class specification |
| Actual NRP-Z21 VID/PID and driver binding | Real-device hardware IDs, relevant installed driver INF, official SDK documentation |
| Legacy USB packet protocol | Official NRP Toolkit SDK/protocol material, or authorized USB captures of a real sensor |
| Required startup commands and metadata | Capture the intended host application's device-open sequence |
| Model/firmware-specific command limits and defaults | `SYST:PAR?`, help/syntax queries, and direct set/query tests |
| Exact result-ready/timeout/buffer-drain behavior | Scripted acquisitions against the target firmware |
| Exact binary/trace payloads and error details | Save raw responses and compare byte-for-byte |
| Vendor application acceptance | End-to-end test with that application; generic VISA success is not a proxy |

Suggested capture tools on Windows: USBView for descriptors and USBPcap/Wireshark for USB transactions. Keep captures local and avoid collecting unrelated USB traffic.

If no real sensor is available, the achievable claim is **documented SCPI-subset compatibility over USBTMC**, not a verified drop-in replacement for a particular R&S device.

## 17. Verification checklist

Before claiming compatibility, verify:

1. Both USB-C orientations enumerate using a data cable; USB-A-to-C and USB-C-to-C work where intended.
2. Driver binds without a COM-port dependency; VISA discovers the expected `USB...::INSTR` resource.
3. Serial is unique and survives reboot; unplug/replug and multiple units work.
4. Repeated `*IDN?` exchanges return exactly one reply each.
5. Settings generate no unsolicited text; a following query is not answered by stale `OK`.
6. Fragmented SCPI messages and host-sized response reads work independently of USB packet boundaries.
7. USBTMC capability, abort, clear, endpoint recovery, and advertised USB488 operations work.
8. Short/long/mixed-case commands, optional nodes, suffixes, quoted parameters, semicolon paths, units, numeric boundaries, and invalid inputs are tested.
9. Reset defaults match the chosen personality, including W, ASCII, disabled user offset, immediate trigger, and disabled continuous initiation.
10. Fetch does not initiate acquisition; BUS waits for a trigger; HOLD requires the appropriate override.
11. Continuous stop, abort, trigger count, averaging factor, and moving/repeat publication behave distinctly.
12. Event registers clear on read while condition registers do not; completion polling does not hang.
13. Units and offsets are correct numerically; the same attenuation is not applied twice.
14. Binary byte counts, endianness, outer blocks, and structured trace sections match the advertised formats.
15. Missing triggers, zeroing delays, errors, output-queue misuse, and read timeouts recover without deadlock.
16. Unsupported calibration/update files are rejected, not applied or falsely acknowledged as successful.
17. The actual intended application can discover, configure, trigger, and read the device.

### Research validation performed

- Extracted and searched all three supplied PDFs locally.
- Read the USB/setup, remote-control, measurement-interaction, result-format, status, and relevant legacy command sections.
- Generated a complete manual-specific command locator and checked its entry counts, duplicate command keys, and page mappings.
- Compared the two modern indexes: 208 shared headers and 13 additional headers in A.
- Cross-checked general USBTMC implementation guidance against USB-IF and TinyUSB resources.

No real sensor, descriptor capture, USB device firmware, or vendor-application session was exercised. Example transactions and proposed emulator behavior remain implementation/acceptance-test guidance, not test results.
