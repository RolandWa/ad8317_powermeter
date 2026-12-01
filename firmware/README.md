# Firmware workspace (STM32F373RCTx)

Status: build, host-test and programming scaffold plus a CubeMX-generated HAL skeleton. There is no application firmware yet, and nothing here has been run on hardware (no PCB exists). The generated project compiles and links; it has never been flashed. Requirements: [Firmware_Requirements_RS_Emulation_Standalone.md](../doc/Firmware_Requirements_RS_Emulation_Standalone.md), sections 11.1 to 11.4.

## Layout

| Path | Purpose |
|---|---|
| `ad8317_powermeter.ioc` | CubeMX pin/peripheral source (CubeMX 6.18.1, FW_F3 V1.11.6) |
| `Core/`, `Drivers/`, `startup_stm32f373xc.s` | CubeMX output (HAL, CMSIS, `main.c`); edit only inside USER CODE blocks |
| `STM32F373RCTx_FLASH.ld` | Linker script: 256 KiB Flash at `0x08000000`, 32 KiB SRAM (used instead of the CubeMX one, see below) |
| `CMakeLists.txt`, `CMakePresets.json`, `cmake/` | Build: `debug`, `release`, `smoke` (Arm) and `native-test`, `native-coverage` (host) presets |
| `App/` | Application code, free of CubeMX files; `main.c` calls `appInit()` / `appPoll(HAL_GetTick())` from USER CODE blocks |
| `smoke/` | HAL-free image that proves toolchain, linker script and artifacts work |
| `tests/` | Unity tests run by CTest on the host, with hand-written fakes in `tests/fakes/` |
| `third_party/` | Vendored Unity and the record of the external STM32CubeF3 package (`third_party/README.md`) |
| `tools/build.ps1`, `tools/test.ps1`, `tools/cubemx_generate.ps1`, `tools/program.ps1` | Arm build, native tests, CubeMX regeneration, J-Link program/verify/probe-check |
| `../.vscode/tasks.json`, `../.vscode/launch.json` | VS Code tasks and Cortex-Debug J-Link profiles |

Build output goes to `C:\build\ad8317_fw\<preset>\` (outside OneDrive, no spaces): `.elf`, `.hex`, `.bin`, `.map` for the Arm presets.

## Tools

Default locations are used when the environment variable is not set.

| Tool | Default | Override |
|---|---|---|
| GNU Arm GCC 10.3 | `C:\MaximSDK\Tools\GNUTools\10.3\bin` | `ARM_GCC_BIN` |
| CMake, Ninja, CTest, host GCC and gcov 14.2 | `C:\msys64\ucrt64\bin` (added to PATH for the script session only) | `MSYS_UCRT_BIN` |
| STM32CubeMX 6.18.1 | `C:\Program Files\STMicroelectronics\STM32Cube\STM32CubeMX\STM32CubeMX.exe` | `CUBEMX_EXE` |
| SEGGER J-Link V9.60 | `C:\Program Files\SEGGER\JLink` | `JLINK_DIR` |

Use the MSDK compiler only; do not reuse MAX32672 startup files, linker scripts or libraries. Never call bare `jlink`: on this machine it resolves to the JDK linker.

## Native host tests (no hardware)

```
powershell -File tools\test.ps1              # configure, build, run CTest (preset native-test)
powershell -File tools\test.ps1 -Coverage    # same with gcov, prints line/branch coverage of App\*.c
powershell -File tools\test.ps1 -Filter app  # run only tests whose name matches a regex
```

The presets use the host GCC from `C:\msys64\ucrt64\bin`, build in `C:\build\ad8317_fw\native-test` (or `native-coverage`) and never link STM32 code. Production code under test is compiled from `App/` (and later portable modules); board access is replaced by fakes (`tests/fakes/fake_hal_tick.c` provides `HAL_GetTick`). Add a test with `fwAddUnitTest(test_name test_name.c)` in `tests/CMakeLists.txt`. VS Code tasks: `fw: native tests (Unity + CTest)` (default test task) and `fw: native tests with gcov coverage`.

## Arm build

1. `powershell -File tools\build.ps1 -Preset smoke` checks the toolchain without HAL.
2. `powershell -File tools\build.ps1 -Preset debug` (or `release`) builds the committed CubeMX output.
3. STM32CubeF3 V1.11.6 is needed only to regenerate (see `third_party/README.md`: clone outside the repo and link it into the CubeMX repository).

## Regenerating CubeMX output

`powershell -File tools\cubemx_generate.ps1` copies the `.ioc` and `Core/` (so USER CODE blocks survive) to `C:\build\ad8317_fw\cubemx_gen`, runs `STM32CubeMX -q <script>` (`config load`, `project name`, `project path`, `project toolchain Makefile`, `project generate`) and waits for the log to finish. CubeMX shows a `Warning: Code Generation` dialog (peripheral `[Clock]` not configured); click Yes, the script cannot answer it. Review the result, then rerun with `-Apply` to copy `Core/`, `Drivers/`, the startup file and the `.ioc` into `firmware/`.

The CubeMX `Makefile` and `STM32F373xx_FLASH.ld` are not used. The generated linker script fails to link with GNU Arm 10.3 (`non constant or forward reference address expression for section .ARM.extab`), so the equivalent hand-written script (same Flash/RAM layout, 0x800 stack, no heap) stays.

## Known open items in the generated project

- **Clock is a placeholder.** HSI 8 MHz is SYSCLK because the schematic has no HSE crystal yet; this is marked in `main.c` (USER CODE `Init`). The PLL runs from HSI only because CubeMX forces it for USB, so the USB clock is not 48 MHz. Do not use USB until the HSE decision is made and the clock tree is redone in CubeMX.
- **SDADC1** is configured headlessly: channel 6 (PB0, AIN6P), single-ended zero-reference input mode, gain 1, software-triggered regular conversion, one configuration (`Core/Src/sdadc.c`). This is only the starting point named in MCU-FW-02. The reference voltage is the CubeMX default `SDADC_VREF_EXT` and is not a decision: select it against the schematic, then verify mode, gain and scaling on hardware. PB2 (AIN4P, NTC) is mapped as an analog pin only; it has no conversion configured.
- The CubeMX run did not produce `syscalls.c` / `sysmem.c` (a path error in its log); the link uses `--specs=nosys.specs` and the code does not use malloc.

## Programming and debugging with J-Link

- Device name: `STM32F373RC` (not the "allow opt. bytes" variant, so option bytes are not touched). SWD at 1000 kHz.
- `tools\program.ps1 -CheckOnly` connects and prints VTref and core identity; it does not erase, program or reset. Run it before the first program.
- `tools\program.ps1 -Preset debug` loads the ELF, verifies against the BIN at `0x08000000`, resets and runs. No mass erase and no option-byte writes.
- Cortex-Debug profiles: launch (builds, downloads, runs to `main`) and attach (no reset, no download). Add an STM32F373 SVD file for register views.
- Only one debug client may own the probe at a time.

## Before connecting a probe

- J5 is a custom 2x5 1.27 mm header, not a Cortex cable. Connect only pin 1 (VTref), 2 (SWDIO), 3 (GND), 4 (SWCLK) and 10 (NRST); leave the rest open. Pin 9 can feed power; keep it open. SWO does not work (pin 6 goes to PA3).
- The board does not power itself yet (U6 enable is held low, VDDA depends on the MCU). Power it independently and do not rely on probe power. See sections 4 and 4.1 of the requirements.
- Final sleep-current and wake tests must be made with SWD disconnected and debug-in-low-power settings cleared.
