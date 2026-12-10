cmake_minimum_required(VERSION 3.16)
project(oml-host-tests LANGUAGES C CXX)
enable_testing()
add_executable(core_test core_test.cpp ../main/lighting/core.cpp)
target_compile_features(core_test PRIVATE cxx_std_17)
target_include_directories(core_test PRIVATE ../main)
target_compile_options(core_test PRIVATE -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all)
target_link_options(core_test PRIVATE -fsanitize=undefined)
add_test(NAME core COMMAND core_test)

# Same cJSON 1.7.19 sources as the firmware dependency (the registry ~2 suffix
# packages ESP-IDF integration). Fetch once, pinned by immutable upstream commit.
include(FetchContent)
set(ENABLE_CJSON_TEST OFF CACHE BOOL "" FORCE)
set(ENABLE_CJSON_UTILS OFF CACHE BOOL "" FORCE)
set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
FetchContent_Declare(cjson
    GIT_REPOSITORY https://github.com/DaveGamble/cJSON.git
    GIT_TAG c859b25da02955fef659d658b8f324b5cde87be3)
# CMake 4.5 removed compatibility below policy 3.5. Apply the minimum only
# while configuring this pinned third-party subproject; older CMake ignores it.
if(CMAKE_VERSION VERSION_GREATER_EQUAL "4.0")
    set(CMAKE_POLICY_VERSION_MINIMUM 3.5)
endif()
FetchContent_MakeAvailable(cjson)
add_library(color_test_support STATIC
    ../main/lighting/core.cpp ../main/lighting/color.cpp ../main/lighting/calibration.cpp
    ../main/lighting/matrix.cpp ../main/api/color_json.cpp ../main/api/rng_json.cpp ../main/storage/settings.cpp
    ../main/lighting/smart_light.cpp ../main/api/smart_home.cpp platform.cpp)
target_compile_features(color_test_support PUBLIC cxx_std_17)
target_include_directories(color_test_support PUBLIC stubs ../main ${cjson_SOURCE_DIR})
target_link_libraries(color_test_support PUBLIC cjson)
target_compile_options(color_test_support PUBLIC -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all)
target_link_options(color_test_support PUBLIC -fsanitize=undefined)
add_executable(color_test color_test.cpp)
target_link_libraries(color_test PRIVATE color_test_support)
add_test(NAME color COMMAND color_test)
add_executable(color_fixture color_fixture.cpp)
target_link_libraries(color_fixture PRIVATE color_test_support)
add_executable(pipeline_test pipeline_test.cpp)
target_link_libraries(pipeline_test PRIVATE color_test_support)
add_test(NAME entropy_pipeline COMMAND pipeline_test)
add_executable(pipeline_fixture pipeline_fixture.cpp)
target_link_libraries(pipeline_fixture PRIVATE color_test_support)
add_executable(display_modes_fixture display_modes_fixture.cpp)
target_link_libraries(display_modes_fixture PRIVATE color_test_support)
add_executable(duo_test duo_test.cpp)
target_compile_features(duo_test PRIVATE cxx_std_17)
target_compile_options(duo_test PRIVATE -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all)
target_link_options(duo_test PRIVATE -fsanitize=undefined)
add_test(NAME duo_protocol COMMAND duo_test)
add_executable(palette_dynamics_test palette_dynamics_test.cpp ../main/lighting/core.cpp)
target_compile_features(palette_dynamics_test PRIVATE cxx_std_17)
target_compile_options(palette_dynamics_test PRIVATE -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all)
target_link_options(palette_dynamics_test PRIVATE -fsanitize=undefined)
add_test(NAME palette_dynamics COMMAND palette_dynamics_test)
add_executable(palette_fixture palette_fixture.cpp)
target_link_libraries(palette_fixture PRIVATE color_test_support)
add_executable(status_route_test status_route_test.cpp)
target_compile_features(status_route_test PRIVATE cxx_std_17)
target_include_directories(status_route_test PRIVATE stubs ../main)
target_compile_options(status_route_test PRIVATE -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all)
target_link_options(status_route_test PRIVATE -fsanitize=undefined)
add_test(NAME status_route_integration COMMAND status_route_test)

add_executable(session_writer_fixture session_writer_fixture.cpp
    ../main/experiments/session.cpp)
target_compile_features(session_writer_fixture PRIVATE cxx_std_17)
target_include_directories(session_writer_fixture PRIVATE stubs ../main ${cjson_SOURCE_DIR})
target_link_libraries(session_writer_fixture PRIVATE color_test_support)
target_compile_definitions(session_writer_fixture PRIVATE
    OML_SESSION_BASE=\"${CMAKE_CURRENT_BINARY_DIR}/session_fixture_files\")
target_compile_options(session_writer_fixture PRIVATE -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all)
target_link_options(session_writer_fixture PRIVATE -fsanitize=undefined)
add_test(NAME session_writer COMMAND session_writer_fixture
    "${CMAKE_CURRENT_BINARY_DIR}/session-writer.ndjson"
    "${CMAKE_CURRENT_BINARY_DIR}/session-color.ndjson"
    "${CMAKE_CURRENT_BINARY_DIR}/session-color-interrupted.ndjson"
    "${CMAKE_CURRENT_BINARY_DIR}/session-health-failure.ndjson")

add_executable(session_recovery_fixture session_recovery_fixture.cpp ../main/experiments/session.cpp)
target_compile_features(session_recovery_fixture PRIVATE cxx_std_17)
target_include_directories(session_recovery_fixture PRIVATE stubs ../main ${cjson_SOURCE_DIR})
target_link_libraries(session_recovery_fixture PRIVATE color_test_support)
target_compile_definitions(session_recovery_fixture PRIVATE OML_SESSION_BASE="${CMAKE_CURRENT_BINARY_DIR}/recovery_fixture_files")
target_compile_options(session_recovery_fixture PRIVATE -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all)
target_link_options(session_recovery_fixture PRIVATE -fsanitize=undefined)

add_executable(bounded_json_test bounded_json_test.cpp)
target_include_directories(bounded_json_test PRIVATE ../main ${cjson_SOURCE_DIR})
target_compile_features(bounded_json_test PRIVATE cxx_std_17)
target_link_libraries(bounded_json_test PRIVATE cjson)
target_compile_options(bounded_json_test PRIVATE -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all)
target_link_options(bounded_json_test PRIVATE -fsanitize=undefined)
add_test(NAME bounded_json COMMAND bounded_json_test)

add_executable(smart_light_test smart_light_test.cpp)
target_link_libraries(smart_light_test PRIVATE color_test_support)
add_test(NAME smart_light COMMAND smart_light_test)
add_executable(smart_output_fixture smart_output_fixture.cpp)
target_link_libraries(smart_output_fixture PRIVATE color_test_support)
