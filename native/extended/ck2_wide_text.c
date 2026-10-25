#include "ck2_wide_text.h"
#include <limits.h>

CK2WideStatus ck2_wide_validate_font(const CK2WideFont *font) {
    if (!font || !font->glyphs || !font->count || font->count > 65536 || font->line_height <= 0) {
        return CK2_WIDE_INVALID_FONT;
    }
    for (size_t i = 0; i < font->count; i++) {
        const CK2WideGlyph *g = &font->glyphs[i];
        if ((i && font->glyphs[i - 1].id >= g->id) || g->x < 0 || g->y < 0 ||
            g->width < 0 || g->height < 0 || g->xadvance < 0) {
            return CK2_WIDE_INVALID_FONT;
        }
    }
    return CK2_WIDE_OK;
}

const CK2WideGlyph *ck2_wide_find(const CK2WideFont *font, uint16_t id) {
    size_t low = 0, high = font->count;
    while (low < high) {
        size_t mid = low + (high - low) / 2;
        uint16_t value = font->glyphs[mid].id;
        if (value < id) low = mid + 1;
        else high = mid;
    }
    return low < font->count && font->glyphs[low].id == id ? &font->glyphs[low] : 0;
}

static CK2WideStatus decode(const unsigned char *p, size_t length, uint16_t *id, size_t *bytes) {
    *bytes = 1;
    *id = p[0];
    if (p[0] < 0x10 || p[0] > 0x13) return CK2_WIDE_OK;
    if (length < 3) return CK2_WIDE_TRUNCATED_TOKEN;
    int32_t value = p[1] | ((uint32_t)p[2] << 8);
    uint8_t mode = p[0] - 0x10;
    if (mode & 2) value += 0x900;
    if (mode & 1) value -= 0x0f;
    if (value < 0 || value > 65535) return CK2_WIDE_INVALID_TOKEN;
    *id = (uint16_t)value;
    *bytes = 3;
    return CK2_WIDE_OK;
}

static CK2WideStatus fail(CK2WideResult *r, CK2WideStatus status, size_t offset) {
    r->error_offset = offset;
    return status;
}

CK2WideStatus ck2_wide_layout(const CK2WideFont *font,
    const unsigned char *text, size_t length, CK2WideOptions options,
    CK2WidePlacement *placements, size_t capacity, CK2WideResult *result) {
    if (!result) return CK2_WIDE_INVALID_ARGUMENT;
    *result = (CK2WideResult){0};
    if ((!text && length) || (!placements && capacity) || options.wrap_width < 0) {
        return CK2_WIDE_INVALID_ARGUMENT;
    }
    CK2WideStatus status = ck2_wide_validate_font(font);
    if (status != CK2_WIDE_OK) return status;
    int64_t pen = 0, y = 0, maximum = 0;
    uint32_t line = 0;
    uint8_t color = options.default_color;
    for (size_t i = 0; i < length;) {
        uint16_t id;
        size_t bytes;
        status = decode(text + i, length - i, &id, &bytes);
        if (status != CK2_WIDE_OK) return fail(result, status, i);
        /* Consume the entire token before interpreting any payload byte as syntax. */
        if (bytes == 1 && id == 0) return fail(result, CK2_WIDE_INVALID_TOKEN, i);
        if (bytes == 1 && id == 0xA7) {
            if (i + 1 == length) return fail(result, CK2_WIDE_UNSUPPORTED_CONTROL, i);
            unsigned char selector = text[i + 1];
            if (!((selector >= 'A' && selector <= 'Z') ||
                  (selector >= 'a' && selector <= 'z') || selector == '!')) {
                return fail(result, CK2_WIDE_UNSUPPORTED_CONTROL, i);
            }
            color = selector == '!' ? options.default_color : selector;
            i += 2;
            continue;
        }
        if (bytes == 1 && (id == '$' || id == '[')) {
            return fail(result, CK2_WIDE_UNRESOLVED_TEXT, i);
        }
        if (bytes == 1 && (id == '@' || id == 0xA3 || id == 0xA4 || id == '{' || id == '}')) {
            return fail(result, CK2_WIDE_UNSUPPORTED_CONTROL, i);
        }
        int newline = bytes == 1 && (id == '\n' || id == '\r');
        if (bytes == 1 && id == '\\' && i + 1 < length && text[i + 1] == 'n') {
            newline = 1;
            bytes = 2;
        }
        if (newline) {
            if (id == '\r' && i + 1 < length && text[i + 1] == '\n') bytes = 2;
            if (pen > maximum) maximum = pen;
            pen = 0;
            y += font->line_height;
            line++;
            if (y + font->line_height > INT32_MAX) return fail(result, CK2_WIDE_OVERFLOW, i);
            i += bytes;
            continue;
        }
        if (bytes == 1 && id < 32) return fail(result, CK2_WIDE_UNSUPPORTED_CONTROL, i);
        const CK2WideGlyph *glyph = ck2_wide_find(font, id);
        if (!glyph) {
            result->missing_glyph = id;
            return fail(result, CK2_WIDE_MISSING_GLYPH, i);
        }
        if (options.wrap_width && pen && pen + glyph->xadvance > options.wrap_width) {
            if (pen > maximum) maximum = pen;
            pen = 0;
            y += font->line_height;
            line++;
        }
        int64_t x = pen + glyph->xoffset, gy = y + glyph->yoffset;
        if (pen + glyph->xadvance > INT32_MAX || y + font->line_height > INT32_MAX ||
            x < INT32_MIN || x > INT32_MAX || gy < INT32_MIN || gy > INT32_MAX) {
            return fail(result, CK2_WIDE_OVERFLOW, i);
        }
        if (placements) {
            if (result->glyph_count >= capacity) return fail(result, CK2_WIDE_OUTPUT_FULL, i);
            placements[result->glyph_count] = (CK2WidePlacement){
                glyph, i, bytes, (int32_t)x, (int32_t)gy, line, color};
        }
        result->glyph_count++;
        pen += glyph->xadvance;
        i += bytes;
    }
    if (pen > maximum) maximum = pen;
    result->lines = length ? line + 1 : 0;
    result->width = (int32_t)maximum;
    result->height = length ? (int32_t)(y + font->line_height) : 0;
    return CK2_WIDE_OK;
}

const char *ck2_wide_status_name(CK2WideStatus status) {
    static const char *names[] = {"ok", "invalid_argument", "invalid_font", "truncated_token",
        "invalid_token", "missing_glyph", "unresolved_text", "unsupported_control", "output_full", "overflow"};
    return (unsigned int)status <= CK2_WIDE_OVERFLOW ? names[status] : "unknown";
}
