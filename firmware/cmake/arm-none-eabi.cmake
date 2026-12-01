set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR arm)

if(DEFINED ENV{ARM_GCC_BIN})
	set(_armBin "$ENV{ARM_GCC_BIN}")
else()
	set(_armBin "C:/MaximSDK/Tools/GNUTools/10.3/bin")
endif()

find_program(ARM_GCC arm-none-eabi-gcc HINTS "${_armBin}" NO_DEFAULT_PATH)
find_program(ARM_GCC arm-none-eabi-gcc REQUIRED)
get_filename_component(_armDir "${ARM_GCC}" DIRECTORY)
find_program(ARM_OBJCOPY arm-none-eabi-objcopy HINTS "${_armDir}" NO_DEFAULT_PATH REQUIRED)
find_program(ARM_SIZE arm-none-eabi-size HINTS "${_armDir}" NO_DEFAULT_PATH REQUIRED)

set(CMAKE_C_COMPILER "${ARM_GCC}")
set(CMAKE_ASM_COMPILER "${ARM_GCC}")
set(CMAKE_OBJCOPY "${ARM_OBJCOPY}")
set(CMAKE_SIZE "${ARM_SIZE}")

set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)

# STM32F373 is a Cortex-M4F with single-precision FPU
set(_cpuFlags "-mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard")
set(CMAKE_C_FLAGS_INIT "${_cpuFlags}")
set(CMAKE_ASM_FLAGS_INIT "${_cpuFlags}")
set(CMAKE_EXE_LINKER_FLAGS_INIT "${_cpuFlags}")

set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
