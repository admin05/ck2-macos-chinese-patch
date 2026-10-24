#define CK2_HOOK_TEST
#define CK2_HOOK_LOG_PATH "/private/tmp/ck2-multibyte-fixture.log"
#include "../native/ck2_multibyte_hook.c"
#include <assert.h>

/* Reproduce the two frame-pointer call frames in CK2 without launching it. */
extern void *fixture_cstring_copy(void *, const void *, size_t);
extern void *fixture_texture_copy(void *, const void *, size_t);
extern char fixture_memcpy_return, fixture_texture_return;
__asm__(
    ".text\n"
    "_fixture_cstring_copy:\n"
    "pushq %rbp\nmovq %rsp, %rbp\ncallq _hooked_memcpy\n"
    ".globl _fixture_memcpy_return\n_fixture_memcpy_return:\n"
    "popq %rbp\nretq\n"
    "_fixture_texture_copy:\n"
    "pushq %rbp\nmovq %rsp, %rbp\ncallq _fixture_cstring_copy\n"
    ".globl _fixture_texture_return\n_fixture_texture_return:\n"
    "popq %rbp\nretq\n"
);

int main(void) {
    target_memcpy_return = (uintptr_t)&fixture_memcpy_return;
    target_texture_copy_return = (uintptr_t)&fixture_texture_return;
    hook_ready = 1;
    /* All four modes: 单, 作, 继, 开. Non-token ASCII and guards survive. */
    const unsigned char input[] = {
        'T', '-', 0x10, 0x55, 0x53, 0x11, 0x6b, 0x4f,
        0x12, 0xe7, 0x75, 0x13, 0x0f, 0x56, 0
    };
    unsigned char expected[] = {
        'T', '-', 0, 0xa0, 0xa1, 0, 0xa0, 0xa1,
        0, 0xa0, 0xa1, 0, 0xa0, 0xa1, 0
    };
    const uint16_t glyphs[] = {0x5355, 0x4f5c, 0x7ee7, 0x5f00};
    for (size_t index = 0; index < 4; index++) {
        assert(lookup_byte_glyph(glyphs[index], &expected[2 + index * 3]));
    }
    for (size_t index = 0; index < CK2_GLYPH_MAP_COUNT; index++) {
        uint16_t glyph = CK2_GLYPH_MAP[index].glyph_id;
        unsigned char token[] = {0x10, (unsigned char)glyph, (unsigned char)(glyph >> 8)};
        assert(convert_glyphs(token, sizeof(token)) == 1);
        assert(token[0] == CK2_GLYPH_MAP[index].byte_id);
        assert(token[1] == FILLER_GLYPH_A && token[2] == FILLER_GLYPH_B);
    }
    unsigned char out[sizeof(input) + 1];
    memset(out, 0xcc, sizeof(out));
    assert(fixture_texture_copy(out, input, sizeof(input)) == out);
    assert(memcmp(out, expected, sizeof(input)) == 0);
    assert(out[sizeof(input)] == 0xcc);
    /* Same constructor from a different parent must remain a plain copy. */
    fixture_cstring_copy(out, input, sizeof(input));
    assert(memcmp(out, input, sizeof(input)) == 0);
    hooked_memcpy(out, input, sizeof(input));
    assert(memcmp(out, input, sizeof(input)) == 0);
    inside_hook = 1;
    fixture_texture_copy(out, input, sizeof(input));
    assert(memcmp(out, input, sizeof(input)) == 0);
    inside_hook = 0;
    unsigned char long_input[4096], long_output[4096];
    memset(long_input, 'x', sizeof(long_input));
    memcpy(long_input + 4092, input + 2, 3);
    fixture_texture_copy(long_output, long_input, sizeof(long_input));
    assert(memcmp(long_output, long_input, 4092) == 0);
    assert(memcmp(long_output + 4092, expected + 2, 3) == 0);
    assert(long_output[4095] == 'x');
    hook_ready = 0;
    fixture_texture_copy(out, input, sizeof(input));
    assert(memcmp(out, input, sizeof(input)) == 0);
    hook_ready = 1;
    const unsigned char ordinary[] = {'A', 0x10, 0x01, 0x02, 0x10, 0x55};
    fixture_texture_copy(out, ordinary, sizeof(ordinary));
    assert(memcmp(out, ordinary, sizeof(ordinary)) == 0);
    /* Exact-size heap inputs let ASan detect reads beyond partial tokens. */
    for (size_t size = 0; size <= 2; size++) {
        unsigned char *short_input = malloc(size ? size : 1);
        memset(short_input, 0x10, size);
        assert(convert_glyphs(short_input, size) == 0);
        fixture_texture_copy(out, short_input, size);
        assert(memcmp(out, short_input, size) == 0);
        free(short_input);
    }
    assert(fixture_texture_copy(NULL, NULL, 0) == NULL);
    char padded[6];
    assert(copy_strncpy_semantics(padded, "ok", sizeof(padded)) == padded);
    assert(memcmp(padded, "ok\0\0\0\0", sizeof(padded)) == 0);
    /* Screen path: exact-size buffers, tokens ending at the boundary,
       incomplete tokens and a full input without NUL must retain guards. */
    unsigned char *screen_input = malloc(STRNCPY_SIZE);
    unsigned char *screen_output = malloc(STRNCPY_SIZE + 1);
    unsigned char *screen_expected = malloc(STRNCPY_SIZE);
    assert(screen_input && screen_output && screen_expected);
    for (size_t tail = 0; tail <= 3; tail++) {
        memset(screen_input, 'x', STRNCPY_SIZE);
        memcpy(screen_input, input + 2, 3);
        if (tail != 0) {
            memcpy(screen_input + STRNCPY_SIZE - tail, input + 2, tail);
        }
        memcpy(screen_expected, screen_input, STRNCPY_SIZE);
        convert_glyphs(screen_expected, STRNCPY_SIZE);
        screen_output[STRNCPY_SIZE] = 0xcc;
        assert(process_screen_copy((char *)screen_output, (char *)screen_input,
                                   STRNCPY_SIZE, target_strncpy_return) == (char *)screen_output);
        assert(memcmp(screen_output, screen_expected, STRNCPY_SIZE) == 0);
        assert(screen_output[STRNCPY_SIZE] == 0xcc);
    }
    screen_input[0] = 0;
    process_screen_copy((char *)screen_output, (char *)screen_input,
                        STRNCPY_SIZE, target_strncpy_return);
    for (size_t index = 0; index < STRNCPY_SIZE; index++) {
        assert(screen_output[index] == 0);
    }
    free(screen_input);
    free(screen_output);
    free(screen_expected);
    puts("Native texture hook: call routing, four token modes, guards and copy semantics passed");
    return 0;
}
