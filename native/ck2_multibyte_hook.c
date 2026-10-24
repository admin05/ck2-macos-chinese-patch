#include <fcntl.h>
#include <dlfcn.h>
#include <mach-o/dyld.h>
#include <mach-o/loader.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "ck2_glyph_map.h"

#define RENDER_TO_SCREEN_VM_OFFSET 0x00e40f6e
#define STRNCPY_RETURN_OFFSET 0x87
#define STRNCPY_SIZE 0x800
#define FILLER_GLYPH_A 0xa0
#define FILLER_GLYPH_B 0xa1

typedef struct {
    const void *replacement;
    const void *replacee;
} interpose_tuple;

typedef char *(*strncpy_fn)(char *, const char *, size_t);

static strncpy_fn next_strncpy;
static uintptr_t main_image_base;
static uintptr_t target_strncpy_return;
static int hook_ready;
static __thread int inside_hook;
static unsigned int hook_call_count;
static unsigned int target_probe_count;
static unsigned int render_sample_count;
static unsigned int unmapped_glyph_count;
static unsigned int marked_text_count;

static char *hooked_strncpy(char *destination, const char *source, size_t size);

static void log_message(const char *message) {
    int fd = open("/private/tmp/ck2-multibyte-hook.log", O_CREAT | O_APPEND | O_WRONLY, 0644);
    if (fd < 0) {
        return;
    }
    write(fd, message, strlen(message));
    write(fd, "\n", 1);
    close(fd);
}

static int lookup_byte_glyph(uint16_t glyph_id, uint8_t *byte_id) {
    for (size_t index = 0; index < CK2_GLYPH_MAP_COUNT; index++) {
        if (CK2_GLYPH_MAP[index].glyph_id == glyph_id) {
            *byte_id = CK2_GLYPH_MAP[index].byte_id;
            return 1;
        }
    }
    return 0;
}

static char *copy_strncpy_semantics(char *destination, const char *source, size_t size) {
    size_t copied = 0;
    while (copied < size && source[copied] != '\0') {
        copied++;
    }
    memcpy(destination, source, copied);
    for (size_t index = copied; index < size; index++) {
        destination[index] = '\0';
    }
    return destination;
}

static char *call_original_strncpy(char *destination, const char *source, size_t size) {
    if (next_strncpy != NULL && next_strncpy != hooked_strncpy) {
        return next_strncpy(destination, source, size);
    }
    return copy_strncpy_semantics(destination, source, size);
}

static int decode_token(const unsigned char *source, uint16_t *glyph_id) {
    unsigned char marker = source[0];
    if (marker < 0x10 || marker > 0x13) {
        return 0;
    }
    unsigned int value = (unsigned int)source[1] | ((unsigned int)source[2] << 8);
    unsigned int mode = marker - 0x10;
    value += (mode & 0x2) ? 0x900 : 0;
    value -= (mode & 0x1) ? 0x0f : 0;
    if (value > 0xffff) {
        return 0;
    }
    *glyph_id = (uint16_t)value;
    return 1;
}

static char *hooked_strncpy(char *destination, const char *source, size_t size) {
    if (inside_hook) {
        return call_original_strncpy(destination, source, size);
    }

    inside_hook = 1;
    uintptr_t caller = (uintptr_t)__builtin_return_address(0);
    unsigned int call_number = __sync_fetch_and_add(&hook_call_count, 1);
    if (call_number < 32) {
        char message[160];
        snprintf(message, sizeof(message),
                 "strncpy hit #%u caller+0x%lx size=%zu target=%s",
                 call_number + 1,
                 caller >= main_image_base ? caller - main_image_base : caller,
                 size, caller == target_strncpy_return ? "yes" : "no");
        log_message(message);
    }
    if (size == STRNCPY_SIZE) {
        unsigned int probe_number = __sync_fetch_and_add(&target_probe_count, 1);
        if (probe_number < 32) {
            char message[192];
            snprintf(message, sizeof(message),
                     "size-2048 probe #%u caller+0x%lx expected+0x%lx match=%s",
                     probe_number + 1,
                     caller >= main_image_base ? caller - main_image_base : caller,
                     target_strncpy_return >= main_image_base
                         ? target_strncpy_return - main_image_base
                         : target_strncpy_return,
                     caller == target_strncpy_return ? "yes" : "no");
            log_message(message);
        }
    }
    if (!hook_ready || caller != target_strncpy_return || size != STRNCPY_SIZE) {
        char *result = call_original_strncpy(destination, source, size);
        inside_hook = 0;
        return result;
    }

    if (source[0] == 'T' && source[1] == '-') {
        unsigned int marked_number = __sync_fetch_and_add(&marked_text_count, 1);
        if (marked_number < 32) {
            char message[192];
            size_t sample_length = strnlen(source, 48);
            int position = snprintf(message, sizeof(message),
                                    "marked input #%u (%zu bytes):",
                                    marked_number + 1, sample_length);
            for (size_t index = 0; index < sample_length && position > 0 &&
                                    (size_t)position + 4 < sizeof(message); index++) {
                position += snprintf(message + position,
                                     sizeof(message) - (size_t)position,
                                     " %02X", (unsigned char)source[index]);
            }
            log_message(message);
        }
    }

    unsigned int sample_number = __sync_fetch_and_add(&render_sample_count, 1);
    if (sample_number < 128) {
        char message[192];
        size_t sample_length = strnlen(source, 24);
        int position = snprintf(message, sizeof(message),
                                "render input #%u (%zu bytes):",
                                sample_number + 1, sample_length);
        for (size_t index = 0; index < sample_length && position > 0 &&
                                (size_t)position + 4 < sizeof(message); index++) {
            position += snprintf(message + position, sizeof(message) - (size_t)position,
                                 " %02X", (unsigned char)source[index]);
        }
        log_message(message);
    }

    unsigned char converted[STRNCPY_SIZE];
    size_t source_length = strnlen(source, size);
    size_t input = 0;
    size_t output = 0;
    unsigned int converted_count = 0;
    uint16_t first_glyph = 0;

    while (input < source_length && output + 1 < size) {
        uint16_t glyph_id;
        uint8_t byte_id;
        if (input + 2 < source_length &&
            decode_token((const unsigned char *)source + input, &glyph_id)) {
            if (lookup_byte_glyph(glyph_id, &byte_id)) {
                if (converted_count == 0) {
                    first_glyph = glyph_id;
                }
                converted[output++] = byte_id;
                converted[output++] = FILLER_GLYPH_A;
                converted[output++] = FILLER_GLYPH_B;
                converted_count++;
            } else {
                unsigned int unmapped_number =
                    __sync_fetch_and_add(&unmapped_glyph_count, 1);
                if (unmapped_number < 32) {
                    char message[96];
                    snprintf(message, sizeof(message),
                             "unmapped glyph token #%u: U+%04X",
                             unmapped_number + 1, glyph_id);
                    log_message(message);
                }
                converted[output++] = (unsigned char)source[input];
                converted[output++] = (unsigned char)source[input + 1];
                converted[output++] = (unsigned char)source[input + 2];
            }
            input += 3;
        } else {
            converted[output++] = (unsigned char)source[input++];
        }
    }
    converted[output] = 0;

    if (converted_count == 0) {
        char *result = call_original_strncpy(destination, source, size);
        inside_hook = 0;
        return result;
    }

    char message[160];
    snprintf(message, sizeof(message),
             "decoded %u glyph tokens (first glyph U+%04X), input %zu bytes",
             converted_count, first_glyph, source_length);
    log_message(message);
    char *result = call_original_strncpy(destination, (const char *)converted, size);
    inside_hook = 0;
    return result;
}

static void initialize_hook(void) __attribute__((constructor));

static void initialize_hook(void) {
    next_strncpy = (strncpy_fn)dlsym(RTLD_NEXT, "strncpy");
    if (next_strncpy == hooked_strncpy) {
        next_strncpy = NULL;
        log_message("RTLD_NEXT resolved to hook; using local strncpy-compatible copy");
    }

    const struct mach_header *header = _dyld_get_image_header(0);
    if (header == NULL || header->magic != MH_MAGIC_64) {
        log_message("main image is not 64-bit Mach-O; hook disabled");
        return;
    }
    main_image_base = (uintptr_t)header;
    const char *flat_namespace = getenv("DYLD_FORCE_FLAT_NAMESPACE");
    char environment_message[96];
    snprintf(environment_message, sizeof(environment_message),
             "flat namespace=%s", flat_namespace ? flat_namespace : "unset");
    log_message(environment_message);

    const unsigned char expected_prologue[] = {
        0x55, 0x48, 0x89, 0xe5, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55,
        0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x58, 0x03, 0x00, 0x00,
    };
    const unsigned char *render_to_screen =
        (const unsigned char *)(uintptr_t)header + RENDER_TO_SCREEN_VM_OFFSET;
    if (memcmp(render_to_screen, expected_prologue, sizeof(expected_prologue)) != 0 ||
        render_to_screen[0x82] != 0xe8) {
        log_message("CK2 binary signature mismatch; hook disabled");
        return;
    }

    target_strncpy_return = (uintptr_t)render_to_screen + STRNCPY_RETURN_OFFSET;
    hook_ready = 1;
    log_message("CK2 3.3.5.1 RenderToScreen hook armed");
}

__attribute__((used, section("__DATA,__interpose")))
static const interpose_tuple strncpy_interpose = {
    (const void *)(uintptr_t)hooked_strncpy,
    (const void *)(uintptr_t)strncpy,
};
