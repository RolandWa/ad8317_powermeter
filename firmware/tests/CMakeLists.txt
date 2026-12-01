# Host-native unit tests: Unity + CTest, no STM32 register-access code

set(FW_UNITY_DIR "${CMAKE_SOURCE_DIR}/third_party/unity")

if(FW_COVERAGE)
	set(_covFlags --coverage -O0 -g)
else()
	set(_covFlags -O0 -g)
endif()

add_library(unity STATIC "${FW_UNITY_DIR}/unity.c")
target_include_directories(unity PUBLIC "${FW_UNITY_DIR}")

# Production code under test, compiled for the host
add_library(fw_app STATIC "${CMAKE_SOURCE_DIR}/App/app.c")
target_include_directories(fw_app PUBLIC "${CMAKE_SOURCE_DIR}/App" "${CMAKE_BINARY_DIR}/generated")
target_compile_options(fw_app PRIVATE -Wall -Wextra ${_covFlags})
if(FW_COVERAGE)
	target_link_options(fw_app PUBLIC --coverage)
endif()

# Hand-written fakes for the board interfaces
add_library(fw_fakes STATIC fakes/fake_hal_tick.c)
target_include_directories(fw_fakes PUBLIC fakes)

function(fwAddUnitTest name)
	add_executable(${name} ${ARGN})
	target_link_libraries(${name} PRIVATE unity fw_app fw_fakes)
	target_compile_options(${name} PRIVATE -Wall -Wextra ${_covFlags})
	add_test(NAME ${name} COMMAND ${name})
endfunction()

fwAddUnitTest(test_app test_app.c)

if(FW_COVERAGE)
	get_filename_component(_hostCcDir "${CMAKE_C_COMPILER}" DIRECTORY)
	find_program(FW_GCOV gcov HINTS "${_hostCcDir}")
	if(NOT FW_GCOV)
		message(FATAL_ERROR "gcov not found; set MSYS_UCRT_BIN or put gcov on PATH.")
	endif()
	add_custom_target(coverage
		COMMAND "${CMAKE_COMMAND}"
			-DGCOV=${FW_GCOV}
			-DBIN_DIR=${CMAKE_BINARY_DIR}
			-DSRC_DIR=${CMAKE_SOURCE_DIR}
			-P "${CMAKE_SOURCE_DIR}/cmake/gcov_report.cmake"
		COMMENT "gcov report for App/*.c (run ctest first)"
		VERBATIM)
endif()
