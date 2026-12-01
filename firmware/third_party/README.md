# Third-party code

## Unity (vendored, used by the native host tests)

| Item | Value |
|---|---|
| Project | ThrowTheSwitch Unity test framework, https://github.com/ThrowTheSwitch/Unity |
| Release tag | `v2.6.1` |
| Commit | `cbcd08fa7de711053a3deec6339ee89cad5d2697` |
| License | MIT (`unity/LICENSE.txt`) |
| Vendored files | `unity/unity.c`, `unity/unity.h`, `unity/unity_internals.h`, `unity/LICENSE.txt` (unmodified) |

Update procedure: `git clone --depth 1 --branch <tag> https://github.com/ThrowTheSwitch/Unity.git <empty dir outside the repo>`, check `git rev-parse HEAD`, copy the three source files and `LICENSE.txt`, then update this table and run `tools\test.ps1`.

## STM32CubeF3 (external, not committed)

The HAL/CMSIS sources under `firmware/Drivers/` are copied from this package by STM32CubeMX; the package itself stays outside the repository.

| Item | Value |
|---|---|
| Project | https://github.com/STMicroelectronics/STM32CubeF3 (shallow clone with submodules) |
| Release tag | `v1.11.6` (STM32Cube FW_F3 V1.11.6, the version referenced by `ad8317_powermeter.ioc`) |
| Commit | `663d2baae3604244f90ed80d0d757df17e36ada9` |
| Default location | `C:\STM32Cube\STM32CubeF3-1.11.6` |
| CubeMX link | Directory junction `%USERPROFILE%\STM32Cube\Repository\STM32Cube_FW_F3_V1.11.6` pointing to the clone, so CubeMX finds the package without downloading it |
| Licenses | STM32F3 HAL: BSD-3-Clause; CMSIS and CMSIS device headers: Apache-2.0 (see `Drivers/CMSIS/LICENSE.txt` and the package `LICENSE.md`) |

Re-create the clone and the junction:

```
git clone --depth 1 --branch v1.11.6 --recurse-submodules --shallow-submodules https://github.com/STMicroelectronics/STM32CubeF3.git C:\STM32Cube\STM32CubeF3-1.11.6
cmd /c mklink /J "%USERPROFILE%\STM32Cube\Repository\STM32Cube_FW_F3_V1.11.6" C:\STM32Cube\STM32CubeF3-1.11.6
```

Treat the clone as untrusted input: do not run scripts from inside it.
