idf_component_register(
    SRCS "main.cpp" "lighting/core.cpp" "lighting/matrix.cpp" "lighting/color.cpp" "lighting/calibration.cpp"
          "storage/settings.cpp" "experiments/session.cpp" "experiments/provenance.cpp"
          "lighting/smart_light.cpp" "api/smart_home.cpp"
          "networking/network.cpp" "duo/service.cpp" "api/server.cpp" "api/color_json.cpp" "api/rng_json.cpp"
    INCLUDE_DIRS "."
    PRIV_REQUIRES esp_wifi esp_event esp_netif esp_http_server nvs_flash
                  esp_timer esp_driver_gpio esp_system esp_hw_support
                   spi_flash spiffs bootloader_support esp_app_format mbedtls
    EMBED_FILES "../../web/index.html" "../../web/src/app.js" "../../web/src/style.css"
                "../../web/manifest.webmanifest" "../../web/icon-192.png" "../../web/icon-512.png")
target_compile_features(${COMPONENT_LIB} PUBLIC cxx_std_17)
# Target compiler evidence includes optimized/inlined frames, unlike native UBSan.
target_compile_options(${COMPONENT_LIB} PRIVATE -fstack-usage
    -Wstack-usage=3072 -Werror=stack-usage=3072)

set(OML_REPO_ROOT "${CMAKE_CURRENT_LIST_DIR}/../..")
execute_process(COMMAND git -C "${OML_REPO_ROOT}" rev-parse HEAD
    OUTPUT_VARIABLE OML_SOURCE_COMMIT OUTPUT_STRIP_TRAILING_WHITESPACE
    ERROR_QUIET)
execute_process(COMMAND git -C "${OML_REPO_ROOT}" status --porcelain --untracked-files=all --
        firmware/CMakeLists.txt firmware/main firmware/dependencies.lock firmware/idf_component.yml
        firmware/partitions.csv firmware/sdkconfig.defaults web/index.html web/src
        web/manifest.webmanifest web/icon-192.png web/icon-512.png VERSION
    OUTPUT_VARIABLE OML_SOURCE_STATUS OUTPUT_STRIP_TRAILING_WHITESPACE
    ERROR_QUIET)
if(NOT OML_SOURCE_COMMIT)
    set(OML_SOURCE_COMMIT "unknown")
endif()
execute_process(COMMAND git -C "$ENV{IDF_PATH}" rev-parse HEAD
    OUTPUT_VARIABLE OML_SDK_COMMIT OUTPUT_STRIP_TRAILING_WHITESPACE
    ERROR_QUIET)
if(NOT OML_SDK_COMMIT)
    set(OML_SDK_COMMIT "unknown")
endif()
if(OML_SOURCE_STATUS)
    set(OML_SOURCE_DIRTY 1)
else()
    set(OML_SOURCE_DIRTY 0)
endif()
file(SHA256 "${OML_REPO_ROOT}/firmware/dependencies.lock" OML_DEPENDENCY_SHA256)
file(SHA256 "${OML_REPO_ROOT}/firmware/sdkconfig.defaults" OML_SDKCONFIG_DEFAULTS_SHA256)
idf_build_get_property(OML_ACTIVE_SDKCONFIG SDKCONFIG)
if(EXISTS "${OML_ACTIVE_SDKCONFIG}")
    file(SHA256 "${OML_ACTIVE_SDKCONFIG}" OML_SDKCONFIG_SHA256)
else()
    set(OML_SDKCONFIG_SHA256 "absent")
endif()
string(SHA256 OML_CONFIG_SHA256 "${OML_SDKCONFIG_DEFAULTS_SHA256}:${OML_SDKCONFIG_SHA256}:${OML_DEPENDENCY_SHA256}")
target_compile_definitions(${COMPONENT_LIB} PRIVATE
    OML_SOURCE_COMMIT=\"${OML_SOURCE_COMMIT}\"
    OML_SDK_COMMIT=\"${OML_SDK_COMMIT}\"
    OML_SOURCE_DIRTY=${OML_SOURCE_DIRTY}
    OML_DEPENDENCY_SHA256=\"${OML_DEPENDENCY_SHA256}\"
    OML_CONFIG_SHA256=\"${OML_CONFIG_SHA256}\")
