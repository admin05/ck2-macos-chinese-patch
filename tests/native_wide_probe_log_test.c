#define CK2_HOOK_TEST
#define CK2_EXPERIMENTAL_WIDE
#include "../native/ck2_multibyte_hook.c"
#include "../native/extended/ck2_extended_runtime.c"
#include "ck2_runtime_probe.h"
#include <assert.h>

int main(int argc, char **argv) {
    (void)argv;
    log_message("CK2 experimental wide hooks armed (probe copy fixture)");
    size_t count = sizeof(RUNTIME_CORPUS_IDS) / sizeof(RUNTIME_CORPUS_IDS[0]);
    for (size_t i = 0; i < count; i += 20) {
        size_t glyphs = count - i < 20 ? count - i : 20;
        unsigned int group = (unsigned int)(i / 600 + 1);
        unsigned int row = (unsigned int)(i % 600 / 20 + 1);
        char source[67];
        int prefix = snprintf(source, sizeof(source), "%u.%02u: ", group, row);
        assert(prefix == 6);
        memcpy(source + prefix, RUNTIME_CORPUS_TOKENS + i * 3, glyphs * 3);
        size_t length = (size_t)prefix + glyphs * 3;
        source[length] = 0;
        if (argc > 1 && group == 1 && row == 4) source[7] = 0;
        unsigned char destination[2049];
        memset(destination, 0x53, sizeof(destination));
        for (size_t repeat = 0; repeat < 3; repeat++) {
            assert(process_screen_copy((char *)destination, source, 2048, 0) == (char *)destination);
            assert(destination[2048] == 0x53);
        }
    }
    printf("wide copy fixture: %zu glyphs across seven groups; repeated rows logged once\n", count);
    return 0;
}
