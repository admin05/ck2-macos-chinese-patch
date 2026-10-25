#ifndef CK2_WIDE_TEXT_H
#define CK2_WIDE_TEXT_H
#include <stddef.h>
#include <stdint.h>

/* Independent prototype: does not patch CK2 or interpose any system symbol. */
typedef struct {
    uint16_t id;
    uint16_t page;
    int32_t x, y, width, height, xoffset, yoffset, xadvance;
} CK2WideGlyph;

typedef struct {
    const CK2WideGlyph *glyphs; /* Strictly ascending by full 16-bit ID. */
    size_t count;
    int32_t line_height;
} CK2WideFont;

typedef enum {
    CK2_WIDE_OK = 0,
    CK2_WIDE_INVALID_ARGUMENT,
    CK2_WIDE_INVALID_FONT,
    CK2_WIDE_TRUNCATED_TOKEN,
    CK2_WIDE_INVALID_TOKEN,
    CK2_WIDE_MISSING_GLYPH,
    CK2_WIDE_UNRESOLVED_TEXT,
    CK2_WIDE_UNSUPPORTED_CONTROL,
    CK2_WIDE_OUTPUT_FULL,
    CK2_WIDE_OVERFLOW
} CK2WideStatus;

typedef struct {
    const CK2WideGlyph *glyph;
    size_t byte_offset;
    size_t byte_length;
    int32_t x, y;  /* Actual atlas-rectangle top-left after glyph offsets. */
    uint32_t line;
    uint8_t color; /* Original CK2 color selector; '!' restores the default. */
} CK2WidePlacement;

typedef struct {
    int32_t wrap_width; /* Zero disables wrapping. CJK glyph boundaries wrap. */
    uint8_t default_color;
} CK2WideOptions;

typedef struct {
    size_t glyph_count;
    size_t error_offset;
    uint16_t missing_glyph;
    uint32_t lines;
    int32_t width, height;
} CK2WideResult;

CK2WideStatus ck2_wide_validate_font(const CK2WideFont *font);
const CK2WideGlyph *ck2_wide_find(const CK2WideFont *font, uint16_t id);
/* Count/measure mode: placements=NULL, capacity=0. Same decisions as draw mode.
   No allocation, libc calls, global mutable state, or thread-local storage.
   On error, placements may contain a prefix and must not be drawn as success.
   Dynamic substitutions and icons must be handled by CK2 before/around this API;
   unsupported syntax returns an error instead of silently corrupting the layout. */
CK2WideStatus ck2_wide_layout(const CK2WideFont *font,
    const unsigned char *text, size_t length, CK2WideOptions options,
    CK2WidePlacement *placements, size_t capacity, CK2WideResult *result);
const char *ck2_wide_status_name(CK2WideStatus status);
#endif
