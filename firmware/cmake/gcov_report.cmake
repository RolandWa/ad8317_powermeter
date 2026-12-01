# Usage: cmake -DGCOV=<gcov> -DBIN_DIR=<build> -DSRC_DIR=<firmware> -P gcov_report.cmake
file(GLOB_RECURSE _gcnoFiles "${BIN_DIR}/tests/CMakeFiles/fw_app.dir/*.gcno")
if(NOT _gcnoFiles)
	message(FATAL_ERROR "No .gcno files under '${BIN_DIR}'; configure with the native-coverage preset.")
endif()
foreach(_gcno IN LISTS _gcnoFiles)
	get_filename_component(_dir "${_gcno}" DIRECTORY)
	execute_process(
		COMMAND "${GCOV}" --branch-probabilities --object-directory "${_dir}" "${_gcno}"
		WORKING_DIRECTORY "${BIN_DIR}"
		OUTPUT_VARIABLE _out
		RESULT_VARIABLE _rc)
	if(NOT _rc EQUAL 0)
		message(FATAL_ERROR "gcov failed (${_rc})")
	endif()
	# keep only the project sources, not system headers
	string(REGEX MATCHALL "File '[^']*/App/[^']*'\n[^\n]*\n[^\n]*\n[^\n]*\n[^\n]*" _blocks "${_out}")
	foreach(_b IN LISTS _blocks)
		message("${_b}")
	endforeach()
endforeach()
message(STATUS "Annotated .gcov files are in '${BIN_DIR}'")
