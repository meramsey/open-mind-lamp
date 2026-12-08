#pragma once
#include <cstddef>
#include <cstdio>

#ifndef OML_SOURCE_COMMIT
#define OML_SOURCE_COMMIT "unknown"
#endif
#ifndef OML_SOURCE_DIRTY
#define OML_SOURCE_DIRTY 1
#endif
#ifndef OML_SDK_COMMIT
#define OML_SDK_COMMIT "unknown"
#endif
#ifndef OML_DEPENDENCY_SHA256
#define OML_DEPENDENCY_SHA256 "unknown"
#endif
#ifndef OML_CONFIG_SHA256
#define OML_CONFIG_SHA256 "unknown"
#endif

namespace oml {
struct SessionProvenance {
    char device_id[65]{};
    char firmware_image_sha256[65]{};
    size_t firmware_image_hash_chars=0;
    const char* source_commit=OML_SOURCE_COMMIT;
    const char* sdk_commit=OML_SDK_COMMIT;
    const char* dependency_sha256=OML_DEPENDENCY_SHA256;
    const char* config_sha256=OML_CONFIG_SHA256;
    bool source_dirty=OML_SOURCE_DIRTY != 0;
    bool synthetic_data=false;
};

bool initialize_provenance(SessionProvenance& out);
}
