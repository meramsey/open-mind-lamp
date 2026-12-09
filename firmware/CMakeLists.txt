cmake_minimum_required(VERSION 3.16)
set(IDF_TARGET esp32s3)
file(STRINGS "../VERSION" PROJECT_VER)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(open-mind-lamp)

# Every target build checks the optimized ELF; a native test pass is not a stack budget.
idf_build_get_property(oml_elf EXECUTABLE)
idf_build_get_property(oml_python PYTHON)
idf_build_get_property(oml_sdkconfig SDKCONFIG)
set_property(TARGET ${oml_elf} APPEND PROPERTY LINK_DEPENDS
    "${CMAKE_CURRENT_LIST_DIR}/../tools/check-target-stack.py")
add_custom_command(TARGET ${oml_elf} POST_BUILD
    COMMAND ${oml_python} "${CMAKE_CURRENT_LIST_DIR}/../tools/check-target-stack.py"
        --elf "$<TARGET_FILE:${oml_elf}>" --config "${oml_sdkconfig}"
        --objdump "${CMAKE_OBJDUMP}" --output "${CMAKE_BINARY_DIR}/target-stack-report.json"
    VERBATIM)
