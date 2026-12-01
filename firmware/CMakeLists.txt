cmake_minimum_required(VERSION 3.25)

option(FW_SMOKE "Build the HAL-free toolchain smoke test instead of the application" OFF)
option(FW_NATIVE_TEST "Build the host-native unit tests (no ARM toolchain, no STM32 code)" OFF)
option(FW_COVERAGE "Instrument the native tests with gcov (FW_NATIVE_TEST only)" OFF)

if(FW_NATIVE_TEST)
	set(_fwLangs C)
else()
	set(_fwLangs C ASM)
endif()
project(ad8317_powermeter VERSION 0.1.0 LANGUAGES ${_fwLangs})

set(FW_LINKER_SCRIPT "${CMAKE_SOURCE_DIR}/STM32F373RCTx_FLASH.ld")
set(FW_STARTUP "${CMAKE_SOURCE_DIR}/startup_stm32f373xc.s")

# single version source: project() VERSION above plus the git description
find_package(Git QUIET)
set(FW_GIT_DESCRIBE "nogit")
if(GIT_FOUND)
	execute_process(
		COMMAND "${GIT_EXECUTABLE}" describe --always --dirty --abbrev=8
		WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}"
		OUTPUT_VARIABLE _gitOut
		OUTPUT_STRIP_TRAILING_WHITESPACE
		ERROR_QUIET
		RESULT_VARIABLE _gitRc)
	if(_gitRc EQUAL 0 AND NOT "${_gitOut}" STREQUAL "")
		set(FW_GIT_DESCRIBE "${_gitOut}")
	endif()
endif()
configure_file(cmake/fw_version.h.in "${CMAKE_BINARY_DIR}/generated/fw_version.h" @ONLY)

if(FW_NATIVE_TEST)
	enable_testing()
	add_subdirectory(tests)
	return()
endif()

if(FW_SMOKE)
	set(FW_SOURCES smoke/smoke_main.c smoke/smoke_startup.c)
	set(FW_INCLUDES "${CMAKE_BINARY_DIR}/generated")
	set(FW_DEFINES "")
else()
	if(NOT EXISTS "${CMAKE_SOURCE_DIR}/Core/Src/main.c")
		message(FATAL_ERROR
			"No CubeMX output found (Core/Src/main.c missing). Open ad8317_powermeter.ioc in STM32CubeMX, "
			"set Toolchain/IDE = Makefile with 'Copy all used libraries', generate code into firmware/, "
			"then configure again. Use the 'smoke' preset to verify the toolchain without CubeMX.")
	endif()
	if(NOT EXISTS "${FW_STARTUP}")
		message(FATAL_ERROR "startup_stm32f373xc.s missing; regenerate the CubeMX project.")
	endif()
	file(GLOB FW_CORE_SOURCES CONFIGURE_DEPENDS "${CMAKE_SOURCE_DIR}/Core/Src/*.c")
	file(GLOB FW_HAL_SOURCES CONFIGURE_DEPENDS "${CMAKE_SOURCE_DIR}/Drivers/STM32F3xx_HAL_Driver/Src/*.c")
	list(FILTER FW_HAL_SOURCES EXCLUDE REGEX "_template\\.c$")
	# vendor HAL is not ours to fix; keep warnings for Core/ and App/
	set_source_files_properties(${FW_HAL_SOURCES} PROPERTIES COMPILE_OPTIONS "-Wno-unused-parameter")
	file(GLOB FW_APP_SOURCES CONFIGURE_DEPENDS "${CMAKE_SOURCE_DIR}/App/*.c")
	set(FW_SOURCES ${FW_CORE_SOURCES} ${FW_HAL_SOURCES} ${FW_APP_SOURCES} "${FW_STARTUP}")
	set(FW_INCLUDES
		"${CMAKE_BINARY_DIR}/generated"
		"${CMAKE_SOURCE_DIR}/Core/Inc"
		"${CMAKE_SOURCE_DIR}/App"
		"${CMAKE_SOURCE_DIR}/Drivers/STM32F3xx_HAL_Driver/Inc"
		"${CMAKE_SOURCE_DIR}/Drivers/STM32F3xx_HAL_Driver/Inc/Legacy"
		"${CMAKE_SOURCE_DIR}/Drivers/CMSIS/Device/ST/STM32F3xx/Include"
		"${CMAKE_SOURCE_DIR}/Drivers/CMSIS/Include")
	set(FW_DEFINES USE_HAL_DRIVER STM32F373xC)
endif()

add_executable(${PROJECT_NAME}.elf ${FW_SOURCES})
target_include_directories(${PROJECT_NAME}.elf PRIVATE ${FW_INCLUDES})
target_compile_definitions(${PROJECT_NAME}.elf PRIVATE ${FW_DEFINES})

set(CMAKE_C_FLAGS_DEBUG "-Og -g3")
set(CMAKE_C_FLAGS_RELEASE "-Os -g")
target_compile_options(${PROJECT_NAME}.elf PRIVATE
	-Wall -Wextra -ffunction-sections -fdata-sections -fno-common)
target_link_options(${PROJECT_NAME}.elf PRIVATE
	-T${FW_LINKER_SCRIPT}
	-Wl,-Map=${CMAKE_BINARY_DIR}/${PROJECT_NAME}.map
	-Wl,--gc-sections
	-Wl,--print-memory-usage
	--specs=nano.specs
	--specs=nosys.specs)
set_target_properties(${PROJECT_NAME}.elf PROPERTIES LINK_DEPENDS "${FW_LINKER_SCRIPT}")

add_custom_command(TARGET ${PROJECT_NAME}.elf POST_BUILD
	COMMAND "${CMAKE_OBJCOPY}" -O ihex "$<TARGET_FILE:${PROJECT_NAME}.elf>" "${CMAKE_BINARY_DIR}/${PROJECT_NAME}.hex"
	COMMAND "${CMAKE_OBJCOPY}" -O binary "$<TARGET_FILE:${PROJECT_NAME}.elf>" "${CMAKE_BINARY_DIR}/${PROJECT_NAME}.bin"
	COMMAND "${CMAKE_SIZE}" "$<TARGET_FILE:${PROJECT_NAME}.elf>"
	VERBATIM)
