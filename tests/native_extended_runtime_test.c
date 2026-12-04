/* Game bytes are extracted locally from the SHA-256 checked installed game.
   They are deliberately absent from Git and from the experimental mod. */
#include "../native/extended/ck2_extended_runtime.c"
#include "ck2_width_fixture.h"
#include "ck2_required_fixture.h"
#include "ck2_runtime_probe.h"
#include <assert.h>
#include <sys/mman.h>
#ifdef CK2_GAMEPLAY_LAYOUT
#include "ck2_gameplay_samples.h"
#endif

static int special_chars(void *font) { (void)font; return 1; }
static int icon_width(void *font) { (void)font; return 8; }

static void make_font(unsigned char *font, size_t f) {
    memset(font, 0, 0x900);
    static uintptr_t vtable[32];
    vtable[0xa0 / 8] = (uintptr_t)special_chars;
    vtable[0xe0 / 8] = (uintptr_t)icon_width;
    vtable[0xe8 / 8] = (uintptr_t)icon_width;
    uintptr_t pointer = (uintptr_t)vtable;
    memcpy(font, &pointer, 8);
    const char *name = WIDE_FONTS[f].name;
    size_t length = strlen(name);
    assert(length < 23);
    font[0x88] = (unsigned char)(length << 1);
    memcpy(font + 0x89, name, length + 1);
    for (size_t i = 0; i < WIDE_FONTS[f].count; i++) {
        uint16_t id = WIDE_FONTS[f].metrics[i].id;
        if (id < 256) {
            pointer = (uintptr_t)&font_records[f][i];
            memcpy(font + 0xb8 + id * 8, &pointer, 8);
        }
    }
    int32_t line_height = 37;
    memcpy(font + 0x8b8, &line_height, 4);
}

static void raw_token(unsigned char *out, uint16_t id, unsigned int mode) {
    int value = id - ((mode & 2) ? 0x900 : 0) + ((mode & 1) ? 15 : 0);
    assert(value >= 0 && value <= 65535);
    out[0] = (unsigned char)(0x10 + mode);
    out[1] = (unsigned char)value;
    out[2] = (unsigned char)(value >> 8);
}

static void check_fill_vertex_sites(unsigned char *font, size_t f, unsigned char *image,
                                   unsigned char *text, const uintptr_t *cstring) {
    unsigned char stack[0x1000] = {0};
    uintptr_t font_pointer = (uintptr_t)font;
    memcpy(stack + sizeof(stack) - 0x228, &font_pointer, sizeof(font_pointer));
    memcpy(stack + sizeof(stack) - 0x240, cstring, 24);
    uint16_t glyph_id;
    assert(encoded_id(text, 3, 0, &glyph_id));
    const CK2GameGlyph *expected = full_glyph((int)f, glyph_id);
    assert(expected != &empty_glyph && expected->xadvance > 0);
    for (size_t site = 8; site < 10; site++) {
        for (size_t index = 0; index < 3; index++) {
            CK2RegisterFrame r; memset(&r, 0x53, sizeof(r));
            r.return_address = (uintptr_t)image + sites[site].offset + 5;
            r.rbp = (uintptr_t)(stack + sizeof(stack));
            r.r12 = index; r.rax = text[index];
            uintptr_t *destination;
            if (site == 8) { r.r14 = (uintptr_t)cstring; destination = &r.r13; }
            else destination = &r.r14;
            ck2_extended_resolve(&r);
            const CK2GameGlyph *actual = (void *)*destination;
            assert(actual == (index ? &empty_glyph : expected));
        }
    }
    if (!strcmp(WIDE_FONTS[f].name, "zh-hans-map")) {
        uintptr_t character_set[256] = {0};
        for (size_t byte = 0; byte < 256; byte++)
            memcpy(&character_set[byte], font + 0xb8 + byte * 8, sizeof(uintptr_t));
        for (size_t index = 0; index < 3; index++) {
            CK2RegisterFrame r; memset(&r, 0x53, sizeof(r));
            r.return_address = (uintptr_t)image + sites[10].offset + 5;
            r.rbp = (uintptr_t)(stack + sizeof(stack));
            r.r13 = (uintptr_t)character_set; r.r15 = (uintptr_t)cstring; r.rax = text[index];
            uint32_t text_index = (uint32_t)index;
            memcpy(stack + sizeof(stack) - 0x70, &text_index, sizeof(text_index));
            ck2_extended_resolve(&r);
            const CK2GameGlyph *actual = (void *)r.r12;
            const CK2GameGlyph *map_expected = full_glyph((int)f, glyph_id);
            assert(actual == (index ? &empty_glyph : map_expected));
        }
        const unsigned char ascii_text[] = {'A', 0};
        uintptr_t ascii_cstring[] = {3, 1, (uintptr_t)ascii_text};
        CK2RegisterFrame r; memset(&r, 0, sizeof(r));
        r.return_address = (uintptr_t)image + sites[10].offset + 5;
        r.rbp = (uintptr_t)(stack + sizeof(stack));
        r.r13 = (uintptr_t)character_set; r.r15 = (uintptr_t)ascii_cstring; r.rax = 'A';
        uint32_t ascii_index = 0;
        memcpy(stack + sizeof(stack) - 0x70, &ascii_index, sizeof(ascii_index));
        ck2_extended_resolve(&r);
        assert((const CK2GameGlyph *)r.r12 == (const CK2GameGlyph *)character_set['A']);
    }
}

static void check_render3d_sites(unsigned char *font, size_t f, unsigned char *image,
                                 unsigned char *text, const uintptr_t *cstring) {
    uint16_t glyph_id;
    assert(encoded_id(text, 3, 0, &glyph_id));
    const CK2GameGlyph *expected = full_glyph((int)f, glyph_id);
    assert(expected != &empty_glyph && expected->xadvance > 0);
    for (size_t site = 11; site < 13; site++) {
        for (size_t index = 0; index < 3; index++) {
            CK2RegisterFrame r; memset(&r, 0x53, sizeof(r));
            r.return_address = (uintptr_t)image + sites[site].offset + 5;
            r.r15 = (uintptr_t)font; r.rax = text[index];
            uintptr_t *destination;
            if (site == 11) { r.r14 = (uintptr_t)cstring; r.r13 = index; destination = &r.r12; }
            else { r.r13 = (uintptr_t)cstring; r.r14 = index; destination = &r.r13; }
            ck2_extended_resolve(&r);
            const CK2GameGlyph *actual = (void *)*destination;
            assert(actual == (index ? &empty_glyph : expected));
        }
    }
}

static void check_six_sites(unsigned char *font, size_t f, unsigned char *image) {
    unsigned char stack[0x1000] = {0};
    for (size_t g = 0; g < sizeof(RUNTIME_CORPUS_IDS) / sizeof(RUNTIME_CORPUS_IDS[0]); g++) {
        unsigned char text[4]; raw_token(text, RUNTIME_CORPUS_IDS[g], 0); text[3] = 0;
        assert(ck2_extended_encode(text, 3) == 1);
        uintptr_t cstring[] = {5, 3, (uintptr_t)text};
        memcpy(stack + 0x1000 - 0x900, cstring, 24);
        memcpy(stack + 0x1000 - 0x8d8, cstring, 24);
        memcpy(image + 0x12b2520, text, 4);
        memcpy(image + 0x12b2d20, text, 4);
        const CK2GameGlyph *expected = full_glyph((int)f, RUNTIME_CORPUS_IDS[g]);
        assert(expected != &empty_glyph && expected->xadvance > 0);
        for (size_t site = 0; site < 6; site++) {
            for (size_t index = 0; index < 3; index++) {
                CK2RegisterFrame r; memset(&r, 0x53, sizeof(r));
                r.return_address = (uintptr_t)image + sites[site].offset + 5;
                r.rbp = (uintptr_t)(stack + sizeof(stack)); r.rax = text[index];
                r.r12 = index; r.r13 = index;
                uintptr_t *destination;
                if (site == 0) { r.rcx = (uintptr_t)font; destination = &r.rbx; }
                else if (site == 1) { r.r14 = (uintptr_t)font; destination = &r.rbx; }
                else if (site == 2) { r.rcx = (uintptr_t)font; destination = &r.rcx; }
                else if (site == 3) { r.r13 = (uintptr_t)font; destination = &r.r13; }
                else if (site == 4) {
                    r.rdi = (uintptr_t)font; r.r15 = (uintptr_t)text;
                    r.rdx = text[index]; r.rbx = 3; destination = &r.rcx;
                } else {
                    r.r14 = (uintptr_t)font; r.r13 = (uintptr_t)cstring; destination = &r.r14;
                }
                CK2RegisterFrame before = r;
                ck2_extended_resolve(&r);
                const CK2GameGlyph *actual = (void *)*destination;
                assert(actual == (index ? &empty_glyph : expected));
                /* Every saved field except the MOV destination stays exact. */
                *destination = ((uintptr_t *)((unsigned char *)&before +
                    ((unsigned char *)destination - (unsigned char *)&r)))[0];
                assert(memcmp(&before, &r, sizeof(r)) == 0);
            }
        }
        check_fill_vertex_sites(font, f, image, text, cstring);
        check_render3d_sites(font, f, image, text, cstring);
        unsigned char raw_text[4]; raw_token(raw_text, RUNTIME_CORPUS_IDS[g], 0); raw_text[3] = 0;
        uintptr_t raw_cstring[] = {5, 3, (uintptr_t)raw_text};
        check_fill_vertex_sites(font, f, image, raw_text, raw_cstring);
        check_render3d_sites(font, f, image, raw_text, raw_cstring);
    }
}

int main(void) {
    assert(unsetenv("CK2_WIDE_SITE_MASK") == 0);
    size_t image_size = 0x12b4000;
    unsigned char *image = mmap(NULL, image_size, PROT_READ | PROT_WRITE,
                                MAP_PRIVATE | MAP_ANON, -1, 0);
    assert(image != MAP_FAILED);
    for (size_t i = 0; i < SITE_COUNT; i++)
        memcpy(image + sites[i].offset, sites[i].original, sites[i].length);
    memcpy(image + 0xe42c74, CK2_ORIGINAL_WIDTH, sizeof(CK2_ORIGINAL_WIDTH));
    memcpy(image + 0xe444b4, CK2_ORIGINAL_REQUIRED, sizeof(CK2_ORIGINAL_REQUIRED));
    memcpy(image + 0xf801ea, CK2_ORIGINAL_CSTRING_INDEX, sizeof(CK2_ORIGINAL_CSTRING_INDEX));
    memcpy(image + 0xf80b10, CK2_ORIGINAL_CSTRING_SIZE, sizeof(CK2_ORIGINAL_CSTRING_SIZE));
    /* Wrong signature must fail before changing any other instruction. */
    image[sites[1].offset] ^= 1;
    assert(!ck2_extended_install((uintptr_t)image));
    assert(memcmp(image + sites[0].offset, sites[0].original, 8) == 0);
    image[sites[1].offset] ^= 1;

    /* Mask zero leaves renderer sites untouched while keeping the copy hook
       available for a no-mod launch diagnostic. */
    assert(setenv("CK2_WIDE_SITE_MASK", "0", 1) == 0);
    assert(ck2_extended_install((uintptr_t)image));
    for (size_t i = 0; i < SITE_COUNT; i++)
        assert(memcmp(image + sites[i].offset, sites[i].original, sites[i].length) == 0);

    /* A sparse mask patches only the requested original width entry. */
    unsigned char *sparse = mmap(NULL, image_size, PROT_READ | PROT_WRITE,
                                 MAP_PRIVATE | MAP_ANON, -1, 0);
    assert(sparse != MAP_FAILED);
    for (size_t i = 0; i < SITE_COUNT; i++)
        memcpy(sparse + sites[i].offset, sites[i].original, sites[i].length);
    memcpy(sparse + 0xe42c74, CK2_ORIGINAL_WIDTH, sizeof(CK2_ORIGINAL_WIDTH));
    memcpy(sparse + 0xe444b4, CK2_ORIGINAL_REQUIRED, sizeof(CK2_ORIGINAL_REQUIRED));
    assert(mprotect(sparse, 0x1000000, PROT_READ | PROT_EXEC) == 0);
    assert(setenv("CK2_WIDE_SITE_MASK", "0x40", 1) == 0);
    assert(ck2_extended_install((uintptr_t)sparse));
    for (size_t i = 0; i < SITE_COUNT; i++) {
        if (i == 6) assert(sparse[sites[i].offset] == 0xe9);
        else assert(memcmp(sparse + sites[i].offset, sites[i].original, sites[i].length) == 0);
    }
    assert(munmap(sparse, image_size) == 0);
    assert(unsetenv("CK2_WIDE_SITE_MASK") == 0);

    assert(mprotect(image, 0x1000000, PROT_READ | PROT_EXEC) == 0);
    assert(ck2_extended_install((uintptr_t)image));
    int (*width)(void *, const char *, int) = (void *)(image + 0xe42c74);
    RequiredFn required = (void *)(image + 0xe444b4);
    unsigned char font[0x900];
    unsigned char raw[1801], encoded[1801];
    for (size_t g = 0; g < 600; g++) raw_token(raw + g * 3, RUNTIME_PROBE_IDS[g], g % 4);
    raw[1800] = 0;
    memcpy(encoded, raw, sizeof(raw));
    assert(ck2_extended_encode(encoded, 1800) == 600);
    assert(ck2_extended_encode(encoded, 1800) == 0); /* Idempotent. */
    for (size_t f = 0; f < FONT_COUNT; f++) {
        make_font(font, f);
        int expected = 0;
        for (size_t g = 0; g < 600; g++) expected += full_glyph((int)f, RUNTIME_PROBE_IDS[g])->xadvance;
        /* Execute the ORIGINAL game's width instructions through the entry
           trampoline and register bridge, rather than a rewritten loop. */
        assert(width(font, (char *)raw, 1800) == expected);
        assert(width(font, (char *)encoded, 1800) == expected);
        uintptr_t str[] = {1803, 1800, (uintptr_t)raw};
        uint32_t border[2] = {0, 0}; int16_t size[2] = {-1, -1};
        required(font, str, expected + 1, 0, border, size);
        /* The original output vector stores signed 16-bit dimensions. */
        assert(size[0] == (int16_t)expected && size[1] == 37);
        check_six_sites(font, f, image);
        /* Every translated CJK glyph also passes through the ORIGINAL width
           and required-size loops in bounded rows, beyond the first 600. */
        size_t corpus_count = sizeof(RUNTIME_CORPUS_IDS) / sizeof(RUNTIME_CORPUS_IDS[0]);
        for (size_t g = 0; g < corpus_count; g += 20) {
            size_t count = corpus_count - g < 20 ? corpus_count - g : 20;
            int row_width = 0;
            for (size_t c = 0; c < count; c++)
                row_width += full_glyph((int)f, RUNTIME_CORPUS_IDS[g + c])->xadvance;
            const unsigned char *tokens = RUNTIME_CORPUS_TOKENS + g * 3;
            assert(width(font, (const char *)tokens, (int)(count * 3)) == row_width);
            uintptr_t row[] = {(count * 3 + 1) | 1, count * 3, (uintptr_t)tokens};
            required(font, row, row_width + 1, 0, border, size);
            assert(size[0] == row_width && size[1] == 37);
        }
        /* ASCII/color controls retain original behavior. */
        const char color[] = {'A', (char)0xa7, 'Y', 'B', 0};
        assert(width(font, color, 4) == width(font, "AB", 2));
        /* Native newlines: 30 rows of 20 different glyphs. */
        unsigned char grid[1900]; size_t pos = 0; int max_width = 0;
        for (size_t row = 0; row < 30; row++) {
            int row_width = 0;
            for (size_t col = 0; col < 20; col++) {
                uint16_t id = RUNTIME_PROBE_IDS[row * 20 + col];
                raw_token(grid + pos, id, 0); pos += 3;
                row_width += full_glyph((int)f, id)->xadvance;
            }
            if (row_width > max_width) max_width = row_width;
            if (row != 29) grid[pos++] = '\n';
        }
        grid[pos] = 0;
        assert(width(font, (char *)grid, (int)pos) == max_width);
        uintptr_t lines[] = {(pos + 1) | 1, pos, (uintptr_t)grid};
        required(font, lines, max_width + 1, 0, border, size);
        assert(size[0] == max_width && size[1] == 30 * 37);
#ifdef CK2_GAMEPLAY_LAYOUT
        if (strcmp(WIDE_FONTS[f].name, "zh-hans-decorative") &&
            strcmp(WIDE_FONTS[f].name, "zh-hans-map")) {
            size_t wrapped = 0;
            for (size_t s = 0; s < sizeof(GAMEPLAY_SAMPLES) / sizeof(GAMEPLAY_SAMPLES[0]); s++) {
                const unsigned char *sample = GAMEPLAY_SAMPLES[s].text;
                size_t length = GAMEPLAY_SAMPLES[s].length;
                int natural = width(font, (const char *)sample, (int)length);
                if (natural == 0) {
                    unsigned char *empty_encoded = malloc(length + 1); assert(empty_encoded);
                    memcpy(empty_encoded, sample, length + 1);
                    ck2_extended_encode(empty_encoded, length);
                    assert(width(font, (const char *)empty_encoded, (int)length) == 0);
                    free(empty_encoded);
                    continue; /* Some valid Chinese grammar suffixes render nothing. */
                }
                assert(natural > 0);
                unsigned char *converted = malloc(length + 1); assert(converted);
                memcpy(converted, sample, length + 1); ck2_extended_encode(converted, length);
                assert(width(font, (const char *)converted, (int)length) == natural);
                uintptr_t content[] = {(length + 1) | 1, length, (uintptr_t)sample};
                int16_t dimensions[2] = {-1, -1};
                required(font, content, 300, 0, border, dimensions);
                if (dimensions[0] <= 0 || dimensions[0] > 324 || dimensions[1] <= 0) {
                    fprintf(stderr, "gameplay layout %s/%s: %d x %d (natural %d)\n",
                            WIDE_FONTS[f].name, GAMEPLAY_SAMPLES[s].key,
                            dimensions[0], dimensions[1], natural);
                    abort();
                }
                if (natural > 300) {
                    if (dimensions[1] <= 37) {
                        fprintf(stderr, "%s/%s: %d x %d for %d px text in a 300 px box\n",
                                WIDE_FONTS[f].name, GAMEPLAY_SAMPLES[s].key,
                                dimensions[0], dimensions[1], natural);
                        abort();
                    }
                    wrapped++;
                }
                // Keep these long tooltips inside the narrow diplomacy popup.
                if (!strcmp(WIDE_FONTS[f].name, "zh-hans-18") ||
                    !strcmp(WIDE_FONTS[f].name, "ck2-vic_18")) {
                    const char *key = GAMEPLAY_SAMPLES[s].key;
                    int lines = 0;
                    if (!strcmp(key, "ARRANGE_BETROTHAL_INTERACTION_LONG_DESC")) lines = 3;
                    if (!strcmp(key, "SEND_GIFT_INTERACTION_LONG_DESC")) lines = 4;
                    if (!strcmp(key, "EDUCATE_CHARACTER_INTERACTION_LONG_DESC")) lines = 4;
                    if (!strcmp(key, "EDUCATE_CHARACTER_INTERACTION_LONG_DESC_CONCLAVE")) lines = 3;
                    if (!strcmp(key, "AWARD_HONORARY_TITLE_INTERACTION_LONG_DESC")) lines = 3;
                    if (!strcmp(key, "DEMAND_RELIGIOUS_CONVERSION_INTERACTION_LONG_DESC")) lines = 2;
                    if (!strcmp(key, "RESIGN_COMMANDER_INTERACTION_LONG_DESC")) lines = 2;
                    if (!strcmp(key, "RELEASE_VASSAL_INTERACTION_LONG_DESC")) lines = 1;
                    if (!strcmp(key, "REVOKE_HONORARY_TITLE_INTERACTION_LONG_DESC")) lines = 2;
                    if (lines) {
                        const int tooltip_width = 256;
                        required(font, content, tooltip_width, 0, border, dimensions);
                        if (natural > tooltip_width || dimensions[0] != natural ||
                            dimensions[1] != lines * 37) {
                            fprintf(stderr, "%s/%s: %d x %d (natural %d, expected %d lines)\n",
                                    WIDE_FONTS[f].name, key, dimensions[0], dimensions[1], natural, lines);
                            abort();
                        }
                    }
                }
                free(converted);
            }
            assert(wrapped > 0);
            printf("gameplay layout: %zu samples in %s; %zu wrapped\n",
                   sizeof(GAMEPLAY_SAMPLES) / sizeof(GAMEPLAY_SAMPLES[0]), WIDE_FONTS[f].name, wrapped);
        }
#endif
    }
    /* Exhaustive dense alphabet roundtrip; every byte avoids control codes. */
    for (unsigned int b = 0; b < RADIX; b++)
        assert(alphabet_value(alphabet_byte(b)) == (int)b);
    for (size_t g = 0; g < sizeof(WIDE_IDS) / sizeof(WIDE_IDS[0]); g++) {
        unsigned char token[3]; raw_token(token, WIDE_IDS[g], 0);
        assert(ck2_extended_encode(token, 3) == 1);
        uint16_t id; assert(encoded_id(token, 3, 0, &id) && id == WIDE_IDS[g]);
    }
    for (size_t length = 0; length < 3; length++) {
        unsigned char *tail = malloc(length ? length : 1);
        memset(tail, 0x10, length);
        assert(!ck2_extended_encode(tail, length)); free(tail);
    }
    printf("real CK2 width/required loops: 600 distinct CJK x six fonts; "
           "%zu corpus CJK x six fonts and lookup routes; bounds OK\n",
           sizeof(RUNTIME_CORPUS_IDS) / sizeof(RUNTIME_CORPUS_IDS[0]));
    return 0;
}
