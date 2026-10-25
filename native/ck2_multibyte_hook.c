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
#ifdef CK2_EXPERIMENTAL_WIDE
#include "extended/ck2_extended_runtime.h"
#endif

#define RENDER_TO_SCREEN_VM_OFFSET 0x00e40f6e
#define STRNCPY_RETURN_OFFSET 0x87
#define STRNCPY_SIZE 0x800
#define FILLER_GLYPH_A 0xa0
#define FILLER_GLYPH_B 0xa1
#define CSTRING_MEMCPY_RETURN_OFFSET 0x000a9c40
#define TEXTURE_COPY_RETURN_OFFSET 0x00e3ee04
#ifndef CK2_HOOK_LOG_PATH
#define CK2_HOOK_LOG_PATH "/private/tmp/ck2-multibyte-hook.log"
#endif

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
static unsigned int marked_text_count;
static unsigned int texture_sample_count;
static unsigned int texture_decode_count;
static uintptr_t target_memcpy_return;
static uintptr_t target_texture_copy_return;
#ifdef CK2_EXPERIMENTAL_WIDE
static unsigned int probe_rows_seen[7];
static unsigned int wide_decode_samples;
#endif

static char *hooked_strncpy(char *destination, const char *source, size_t size);
static void *hooked_memcpy(void *destination, const void *source, size_t size)
    __attribute__((used, noinline));
static void process_texture_copy(void *destination, size_t size)
    __attribute__((noinline));
static char *process_screen_copy(char *destination, const char *source, size_t size,
                                 uintptr_t caller) __attribute__((noinline));

static void log_message(const char *message) {
    int fd = open(CK2_HOOK_LOG_PATH, O_CREAT | O_APPEND | O_WRONLY, 0644);
    if (fd < 0) {
        return;
    }
    write(fd, message, strlen(message));
    write(fd, "\n", 1);
    close(fd);
}

#ifndef CK2_EXPERIMENTAL_WIDE
static int lookup_byte_glyph(uint16_t glyph_id, uint8_t *byte_id) {
    for (size_t index = 0; index < CK2_GLYPH_MAP_COUNT; index++) {
        if (CK2_GLYPH_MAP[index].glyph_id == glyph_id) {
            *byte_id = CK2_GLYPH_MAP[index].byte_id;
            return 1;
        }
    }
    return 0;
}
#endif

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

#ifndef CK2_EXPERIMENTAL_WIDE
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

/* Preserve CString's stored length and allocation, including short strings. */
static unsigned int convert_glyphs(unsigned char *text, size_t length) {
    unsigned int count = 0;
    for (size_t index = 0; index < length;) {
        uint16_t glyph_id;
        uint8_t byte_id;
        if (length - index >= 3 && decode_token(text + index, &glyph_id)) {
            if (lookup_byte_glyph(glyph_id, &byte_id)) {
                text[index] = byte_id;
                text[index + 1] = FILLER_GLYPH_A;
                text[index + 2] = FILLER_GLYPH_B;
                count++;
            }
            index += 3;
        } else {
            index++;
        }
    }
    return count;
}
#else
static unsigned int convert_glyphs(unsigned char *text, size_t length) {
    return ck2_extended_encode(text, length);
}
#endif

static void *hooked_memcpy(void *destination, const void *source, size_t size) {
    /* macOS aliases memcpy and memmove: dyld interposes both symbols here.
       Preserve overlapping moves even for unrelated system/game callers.
       No libc calls or TLS access are allowed during dyld bootstrap. */
    uintptr_t output_address = (uintptr_t)destination;
    uintptr_t input_address = (uintptr_t)source;
    if (output_address > input_address && output_address - input_address < size) {
        volatile unsigned char *out = destination;
        const unsigned char *in = source;
        for (size_t index = size; index != 0;) {
            index--;
            out[index] = in[index];
        }
    } else {
        void *copy_out = destination;
        const void *copy_in = source;
        size_t remaining = size;
        __asm__ volatile("rep movsb"
                         : "+D"(copy_out), "+S"(copy_in), "+c"(remaining)
                         : : "memory");
    }
    uintptr_t caller = (uintptr_t)__builtin_return_address(0);
    if (!__atomic_load_n(&hook_ready, __ATOMIC_ACQUIRE) || caller != target_memcpy_return) {
        return destination;
    }
    /* Only inspect frame 1 after checking the version-locked CString
       frame-pointer prologue. Other memcpy callers may omit frames. */
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wframe-address"
    uintptr_t parent = (uintptr_t)__builtin_return_address(1);
#pragma clang diagnostic pop
    if (parent != target_texture_copy_return) {
        return destination;
    }
    process_texture_copy(destination, size);
    return destination;
}

/* Keep TLV access in separate, non-inlined functions. Clang can otherwise
   hoist the TLV resolver ahead of a short-circuit readiness check at -O2,
   aborting during libSystem/malloc initialization before TLS is available. */
static void process_texture_copy(void *destination, size_t size) {
    if (inside_hook) {
        return;
    }
    const unsigned char *out = destination;
    inside_hook = 1;
    unsigned int sample = __sync_fetch_and_add(&texture_sample_count, 1);
    if (sample < 8 || (size >= 2 && out[0] == 'T' && out[1] == '-' && sample < 64)) {
        char message[224];
        int position = snprintf(message, sizeof(message),
                                "texture input #%u (%zu bytes):", sample + 1, size);
        for (size_t index = 0; index < size && index < 48 && position > 0 &&
             (size_t)position + 4 < sizeof(message); index++) {
            position += snprintf(message + position, sizeof(message) - (size_t)position,
                                 " %02X", ((unsigned char *)destination)[index]);
        }
        log_message(message);
    }
    unsigned int count = convert_glyphs(destination, size);
    if (count && __sync_fetch_and_add(&texture_decode_count, 1) < 32) {
        char message[96];
        snprintf(message, sizeof(message), "texture decoded %u glyph tokens, input %zu bytes",
                 count, size);
        log_message(message);
    }
    inside_hook = 0;
}

static char *hooked_strncpy(char *destination, const char *source, size_t size) {
    uintptr_t caller = (uintptr_t)__builtin_return_address(0);
    if (!__atomic_load_n(&hook_ready, __ATOMIC_ACQUIRE) ||
        caller != target_strncpy_return || size != STRNCPY_SIZE) {
        return call_original_strncpy(destination, source, size);
    }
    return process_screen_copy(destination, source, size, caller);
}

static char *process_screen_copy(char *destination, const char *source, size_t size,
                                 uintptr_t caller) {
    if (inside_hook) {
        return call_original_strncpy(destination, source, size);
    }

    inside_hook = 1;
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

    /* Copy exactly as strncpy first, then decode only the copied bytes.
       No temporary terminator is written past a full 2048-byte input. */
    size_t source_length = strnlen(source, size);
    char *result = call_original_strncpy(destination, source, size);
#ifdef CK2_EXPERIMENTAL_WIDE
    uint32_t content_hash = 0x811c9dc5;
    for (size_t i = 0; i < source_length; i++) {
        content_hash ^= (unsigned char)destination[i];
        content_hash *= 0x01000193;
    }
#endif
    unsigned int converted_count = convert_glyphs((unsigned char *)destination, source_length);
#ifdef CK2_EXPERIMENTAL_WIDE
    /* Log each numbered probe once, including damaged rows with zero tokens.
       The previous per-frame messages hid row identity and grew without bound. */
    if (source_length >= 6 && source[0] >= '1' && source[0] <= '7' && source[1] == '.' &&
        source[2] >= '0' && source[2] <= '9' && source[3] >= '0' && source[3] <= '9' &&
        source[4] == ':' && source[5] == ' ') {
        unsigned int group = (unsigned int)(source[0] - '1');
        unsigned int row = (unsigned int)(source[2] - '0') * 10 + (unsigned int)(source[3] - '0');
        if (row >= 1 && row <= 30) {
            unsigned int mask = 1u << (row - 1);
            if (!(__sync_fetch_and_or(&probe_rows_seen[group], mask) & mask)) {
                char message[128];
                snprintf(message, sizeof(message), "wide probe group=%u row=%02u decoded=%u bytes=%zu hash=%08x",
                         group + 1, row, converted_count, source_length, content_hash);
                log_message(message);
            }
        }
    }
    if (converted_count != 0 && __sync_fetch_and_add(&wide_decode_samples, 1) < 64) {
#else
    if (converted_count != 0) {
#endif
        char message[128];
        snprintf(message, sizeof(message), "decoded %u glyph tokens, input %zu bytes",
                 converted_count, source_length);
        log_message(message);
    }
    inside_hook = 0;
    return result;
}

#ifndef CK2_HOOK_TEST
static int supported_main_image(const struct mach_header_64 *header) {
    const unsigned char expected_uuid[16] = {
        0x11, 0x7e, 0x15, 0xba, 0x77, 0xec, 0x34, 0x14,
        0x96, 0xd9, 0xfb, 0x34, 0xe1, 0x05, 0xec, 0x37,
    };
    const unsigned char *command = (const unsigned char *)(header + 1);
    const unsigned char *end = command + header->sizeofcmds;
    int uuid_matches = 0;
    int text_covers_targets = 0;
    for (uint32_t index = 0; index < header->ncmds; index++) {
        if ((size_t)(end - command) < sizeof(struct load_command)) {
            return 0;
        }
        const struct load_command *load = (const struct load_command *)command;
        if (load->cmdsize < sizeof(*load) || load->cmdsize > (size_t)(end - command)) {
            return 0;
        }
        if (load->cmd == LC_UUID && load->cmdsize >= sizeof(struct uuid_command)) {
            uuid_matches = memcmp(((const struct uuid_command *)load)->uuid,
                                  expected_uuid, sizeof(expected_uuid)) == 0;
        }
        if (load->cmd == LC_SEGMENT_64 && load->cmdsize >= sizeof(struct segment_command_64)) {
            const struct segment_command_64 *segment = (const struct segment_command_64 *)load;
            if (memcmp(segment->segname, "__TEXT", 7) == 0 && segment->fileoff == 0 &&
                segment->filesize >= RENDER_TO_SCREEN_VM_OFFSET + STRNCPY_RETURN_OFFSET) {
                text_covers_targets = 1;
            }
        }
        command += load->cmdsize;
    }
    return uuid_matches && text_covers_targets;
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
    if (!supported_main_image((const struct mach_header_64 *)header)) {
        log_message("main image UUID/text range mismatch; hook disabled");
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
    const unsigned char cstring_prologue[] = {
        0x55, 0x48, 0x89, 0xe5, 0x41, 0x57, 0x41, 0x56,
        0x41, 0x54, 0x53, 0x49, 0x89, 0xf6, 0x49, 0x89, 0xfc,
    };
    const unsigned char memcpy_call[] = {0xe8, 0xee, 0x6e, 0xef, 0x00};
    const unsigned char texture_copy_call[] = {0xe8, 0xac, 0xad, 0x26, 0xff};
    const unsigned char *base = (const unsigned char *)header;
    if (memcmp(base + 0xa9bb0, cstring_prologue, sizeof(cstring_prologue)) != 0 ||
        memcmp(base + CSTRING_MEMCPY_RETURN_OFFSET - 5, memcpy_call, sizeof(memcpy_call)) != 0 ||
        memcmp(base + TEXTURE_COPY_RETURN_OFFSET - 5, texture_copy_call, sizeof(texture_copy_call)) != 0) {
        log_message("CString/RenderToTexture signature mismatch; hook disabled");
        return;
    }
    target_memcpy_return = main_image_base + CSTRING_MEMCPY_RETURN_OFFSET;
    target_texture_copy_return = main_image_base + TEXTURE_COPY_RETURN_OFFSET;
#ifdef CK2_EXPERIMENTAL_WIDE
    if (!ck2_extended_install(main_image_base)) {
        log_message("wide patch installation failed; copy hooks disabled");
        return;
    }
#endif
    __atomic_store_n(&hook_ready, 1, __ATOMIC_RELEASE);
#ifdef CK2_EXPERIMENTAL_WIDE
    log_message("CK2 experimental wide hooks armed (v6, independent 16-bit table)");
#else
    log_message("CK2 3.3.5.1 RenderToScreen and RenderToTexture hooks armed (v5 clean Chinese)");
#endif
}

__attribute__((used, section("__DATA,__interpose")))
static const interpose_tuple strncpy_interpose = {
    (const void *)(uintptr_t)hooked_strncpy,
    (const void *)(uintptr_t)strncpy,
};

__attribute__((used, section("__DATA,__interpose")))
static const interpose_tuple memcpy_interpose = {
    (const void *)(uintptr_t)hooked_memcpy,
    (const void *)(uintptr_t)memcpy,
};
#endif
