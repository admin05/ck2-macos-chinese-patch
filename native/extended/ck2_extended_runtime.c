#include "ck2_extended_runtime.h"
#include <mach/mach.h>
#include <mach/mach_vm.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <libkern/OSCacheControl.h>

typedef struct {
    uint16_t id;
    int32_t metrics[7];
} WideMetric;
typedef struct {
    const char *name;
    const WideMetric *metrics;
    size_t count;
} WideFontSource;
#include "ck2_extended_fonts.h"

_Static_assert(sizeof(CK2GameGlyph) == 0x220, "CK2 glyph ABI");
_Static_assert(offsetof(CK2GameGlyph, kerning_count) == 0x21c, "kerning ABI");
_Static_assert(offsetof(CK2RegisterFrame, return_address) == 384, "bridge ABI");

#define FONT_COUNT (sizeof(WIDE_FONTS) / sizeof(WIDE_FONTS[0]))
#define TEXT_LIMIT (1024 * 1024)
#define MARKER 0x14
#define RADIX 123
#ifndef CK2_WIDE_LOG_PATH
#define CK2_WIDE_LOG_PATH "/private/tmp/ck2-wide-hook.log"
#endif

static uintptr_t game_base;
static CK2GameGlyph *font_records[FONT_COUNT];
/* CK2 treats height==0 as a word/line separator. A negative height skips
   drawing (height<=0), while remaining a non-separator in all width loops. */
static const CK2GameGlyph empty_glyph = {.height = -1};
static unsigned int resolved_counts[11];
static int (*original_width)(void *, const char *, int);
typedef intptr_t (*RequiredFn)(void *, const void *, int, int, void *, void *);
static RequiredFn original_required;
extern void ck2_extended_bridge(void);

static void wide_log(const char *message) {
    int fd = open(CK2_WIDE_LOG_PATH, O_CREAT | O_APPEND | O_WRONLY, 0644);
    if (fd < 0) return;
    write(fd, message, strlen(message));
    write(fd, "\n", 1);
    close(fd);
}

/* These five bytes have meanings in CK2 before the glyph lookup runs. */
static int alphabet_value(unsigned char byte) {
    if (byte < 0x80 || byte == 0xa0 || byte == 0xa1 || byte == 0xa3 ||
        byte == 0xa4 || byte == 0xa7) return -1;
    int value = byte - 0x80;
    const unsigned char excluded[] = {0xa0, 0xa1, 0xa3, 0xa4, 0xa7};
    for (size_t i = 0; i < sizeof(excluded); i++) value -= byte > excluded[i];
    return value;
}

static unsigned char alphabet_byte(unsigned int value) {
    for (unsigned int b = 0x80; b <= 0xff; b++)
        if (alphabet_value((unsigned char)b) == (int)value) return (unsigned char)b;
    return 0; /* Unreachable for value < RADIX. */
}

static int dense_index(uint16_t id) {
    size_t lo = 0, hi = sizeof(WIDE_IDS) / sizeof(WIDE_IDS[0]);
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        if (WIDE_IDS[mid] < id) lo = mid + 1; else hi = mid;
    }
    return lo < sizeof(WIDE_IDS) / sizeof(WIDE_IDS[0]) && WIDE_IDS[lo] == id
        ? (int)lo : -1;
}

unsigned int ck2_extended_encode(unsigned char *text, size_t length) {
    unsigned int count = 0;
    for (size_t i = 0; i < length;) {
        if (length - i >= 3 && text[i] >= 0x10 && text[i] <= 0x13) {
            unsigned int mode = text[i] - 0x10;
            int id = text[i + 1] + (text[i + 2] << 8) + ((mode & 2) ? 0x900 : 0)
                - ((mode & 1) ? 15 : 0);
            int dense = id >= 0 && id <= 65535 ? dense_index((uint16_t)id) : -1;
            if (dense >= 0 && dense < RADIX * RADIX) {
                text[i] = MARKER;
                text[i + 1] = alphabet_byte((unsigned int)dense / RADIX);
                text[i + 2] = alphabet_byte((unsigned int)dense % RADIX);
                count++;
            }
            i += 3;
        } else {
            i++;
        }
    }
    return count;
}

/* CString uses the original 24-byte libc++ ABI (not the alternate ABI). */
static const unsigned char *string_data(const void *string, size_t *length) {
    const unsigned char *s = string;
    if (s[0] & 1) {
        memcpy(length, s + 8, 8);
        const unsigned char *data;
        memcpy(&data, s + 16, 8);
        return data;
    }
    *length = s[0] >> 1;
    return s + 1;
}

static int font_index(const void *font) {
    size_t length;
    const unsigned char *name = string_data((const unsigned char *)font + 0x88, &length);
    if (!name || length > 256) return -1;
    for (size_t i = 0; i < FONT_COUNT; i++) {
        size_t expected = strlen(WIDE_FONTS[i].name);
        /* Resource names are basenames; allow a path and .fnt suffix too. */
        for (size_t j = 0; j + expected <= length; j++) {
            if ((j == 0 || name[j - 1] == '/') &&
                memcmp(name + j, WIDE_FONTS[i].name, expected) == 0 &&
                (j + expected == length || name[j + expected] == '.')) return (int)i;
        }
    }
    return -1;
}

static const CK2GameGlyph *full_glyph(int font, uint16_t id) {
    const WideFontSource *f = &WIDE_FONTS[font];
    size_t lo = 0, hi = f->count;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        if (f->metrics[mid].id < id) lo = mid + 1; else hi = mid;
    }
    return lo < f->count && f->metrics[lo].id == id ? &font_records[font][lo] : &empty_glyph;
}

static int encoded_id(const unsigned char *text, size_t length, size_t i, uint16_t *id) {
    if (!text || i >= length || length - i < 3) return 0;
    if (text[i] >= 0x10 && text[i] <= 0x13) {
        unsigned int mode = text[i] - 0x10;
        unsigned int value = text[i + 1] | ((unsigned int)text[i + 2] << 8);
        int glyph = (int)value + ((mode & 2) ? 0x900 : 0) - ((mode & 1) ? 15 : 0);
        if (glyph < 0 || glyph > 65535) return 0;
        *id = (uint16_t)glyph;
        return 1;
    }
    if (text[i] != MARKER) return 0;
    int a = alphabet_value(text[i + 1]), b = alphabet_value(text[i + 2]);
    if (a < 0 || b < 0) return 0;
    size_t dense = (size_t)(a * RADIX + b);
    if (dense >= sizeof(WIDE_IDS) / sizeof(WIDE_IDS[0])) return 0;
    *id = WIDE_IDS[dense];
    return 1;
}

static const CK2GameGlyph *resolve_glyph(void *font, const unsigned char *text,
                                       size_t length, size_t index, unsigned int byte,
                                       unsigned int site) {
    uint16_t id;
    if (text && index < length) {
        int f = site == 8 ? (int)FONT_COUNT - 1 : font_index(font);
        if (f >= 0) {
            if (encoded_id(text, length, index, &id)) {
                if (__sync_fetch_and_add(&resolved_counts[site], 1) == 0) {
                    char message[120];
                    snprintf(message, sizeof(message), "wide lookup site=%u font=%s first=U+%04X",
                             site, WIDE_FONTS[f].name, id);
                    wide_log(message);
                }
                return full_glyph(f, id);
            }
            if ((index >= 1 && encoded_id(text, length, index - 1, &id)) ||
                (index >= 2 && encoded_id(text, length, index - 2, &id))) return &empty_glyph;
        }
    }
    const CK2GameGlyph *result;
    /* The FillVertexBuffer map site receives CBitmapCharacterSet's glyph
       pointer table directly; ordinary renderer sites receive CBitmapFont. */
    size_t table_offset = site == 8 ? 0 : 0xb8;
    memcpy(&result, (const unsigned char *)font + table_offset + (byte & 255) * 8, 8);
    return result;
}

void ck2_extended_resolve(CK2RegisterFrame *r) {
    uintptr_t site = r->return_address - 5 - game_base;
    const unsigned char *text = NULL;
    size_t length = 0, index = 0;
    void *font = NULL;
    uintptr_t *output = NULL;
    unsigned int byte = (unsigned int)r->rax, number;
    switch (site) {
        case 0xe3f33e:
            font = (void *)r->rcx; output = &r->rbx; index = (uint32_t)r->r13; number = 0;
            text = string_data((void *)(r->rbp - 0x900), &length); break;
        case 0xe40989:
            font = (void *)r->r14; output = &r->rbx; index = (uint32_t)r->r12; number = 1;
            text = string_data((void *)(r->rbp - 0x8d8), &length); break;
        case 0xe416c0:
            font = (void *)r->rcx; output = &r->rcx; index = (uint32_t)r->r13; number = 2;
            text = (void *)(game_base + 0x12b2520); length = strnlen((const char *)text, 2048); break;
        case 0xe42448:
            font = (void *)r->r13; output = &r->r13; index = (uint32_t)r->r12; number = 3;
            text = (void *)(game_base + 0x12b2d20); length = strnlen((const char *)text, 2048); break;
        case 0xe42d15:
            font = (void *)r->rdi; output = &r->rcx; byte = (unsigned int)r->rdx;
            index = (uint32_t)r->r13; number = 4; text = (void *)r->r15;
            length = (uint32_t)r->rbx; break;
        case 0xe4460d:
            font = (void *)r->r14; output = &r->r14; index = (uint32_t)r->r12; number = 5;
            text = string_data((void *)r->r13, &length); break;
        case 0xe43cfd:
            memcpy(&font, (const void *)(r->rbp - 0x228), sizeof(font));
            text = string_data((const void *)r->r14, &length);
            output = &r->r13; index = (uint32_t)r->r12; number = 6; break;
        case 0xe43fc1:
            memcpy(&font, (const void *)(r->rbp - 0x228), sizeof(font));
            text = string_data((const void *)(r->rbp - 0x240), &length);
            output = &r->r14; index = (uint32_t)r->r12; number = 7; break;
        case 0x33785e:
            font = (void *)r->r13;
            text = string_data((const void *)r->r15, &length);
            memcpy(&index, (const void *)(r->rbp - 0x70), sizeof(uint32_t));
            output = &r->r12; number = 8; break;
        case 0xe432a9:
            font = (void *)r->r15; text = string_data((const void *)r->r14, &length);
            index = (uint32_t)r->r13; output = &r->r12; number = 9; break;
        case 0xe435cc:
            font = (void *)r->r15; text = string_data((const void *)r->r13, &length);
            index = (uint32_t)r->r14; output = &r->r13; number = 10; break;
        default: abort(); /* A bridge may only be called by verified sites. */
    }
    *output = (uintptr_t)resolve_glyph(font, text, length, index, byte, number);
}

static unsigned char *encoded_copy(void *font, const unsigned char *source, size_t length) {
    if (!source || length > TEXT_LIMIT || font_index(font) < 0) return NULL;
    int has_token = 0;
    for (size_t i = 0; i < length; i++)
        if (source[i] >= 0x10 && source[i] <= 0x13) { has_token = 1; break; }
    if (!has_token) return NULL;
    unsigned char *copy = malloc(length + 1);
    if (!copy) return NULL;
    memcpy(copy, source, length);
    copy[length] = 0;
    ck2_extended_encode(copy, length);
    return copy;
}

static int wide_width(void *font, const char *text, int length) {
    if (!text) return original_width(font, text, length);
    size_t size = length < 0 ? strnlen(text, TEXT_LIMIT + 1) : (size_t)length;
    unsigned char *copy = encoded_copy(font, (const unsigned char *)text, size);
    int result = original_width(font, copy ? (const char *)copy : text, copy ? (int)size : length);
    free(copy);
    return result;
}

static intptr_t wide_required(void *font, const void *string, int a, int b, void *c, void *d) {
    size_t length;
    const unsigned char *text = string_data(string, &length);
    unsigned char *copy = encoded_copy(font, text, length);
    /* A borrowed long CString. The callee takes const&, so it cannot free it. */
    uintptr_t temporary[3] = { (length + 1) | 1, length, (uintptr_t)copy };
    intptr_t result = original_required(font, copy ? temporary : string, a, b, c, d);
    free(copy);
    return result;
}

typedef struct {
    uintptr_t offset;
    unsigned char original[8];
    size_t length;
} PatchSite;
static const PatchSite sites[] = {
    {0xe3f33e, {0x48,0x8b,0x9c,0xc1,0xb8,0,0,0}, 8},
    {0xe40989, {0x49,0x8b,0x9c,0xc6,0xb8,0,0,0}, 8},
    {0xe416c0, {0x48,0x8b,0x8c,0xc1,0xb8,0,0,0}, 8},
    {0xe42448, {0x4d,0x8b,0xac,0xc5,0xb8,0,0,0}, 8},
    {0xe42d15, {0x48,0x8b,0x8c,0xd7,0xb8,0,0,0}, 8},
    {0xe4460d, {0x4d,0x8b,0xb4,0xc6,0xb8,0,0,0}, 8},
    {0xe42c74, {0x55,0x48,0x89,0xe5,0x41,0x57}, 6},
    {0xe444b4, {0x55,0x48,0x89,0xe5,0x41,0x57}, 6},
    {0xe43cfd, {0x4c,0x8b,0xac,0xc1,0xb8,0,0,0}, 8},
    {0xe43fc1, {0x4c,0x8b,0xb4,0xc1,0xb8,0,0,0}, 8},
    {0x33785e, {0x4d,0x8b,0x64,0xc5,0x00}, 5},
    {0xe432a9, {0x4d,0x8b,0xa4,0xc7,0xb8,0,0,0}, 8},
    {0xe435cc, {0x4d,0x8b,0xac,0xc7,0xb8,0,0,0}, 8},
};
#define SITE_COUNT (sizeof(sites) / sizeof(sites[0]))

static void absolute_jump(unsigned char *out, uintptr_t target) {
    const unsigned char instruction[] = {0xff, 0x25, 0, 0, 0, 0};
    memcpy(out, instruction, 6);
    memcpy(out + 6, &target, 8);
}

static int protect_site(uintptr_t address, vm_prot_t protection) {
    mach_vm_address_t page = address & ~((mach_vm_address_t)vm_page_size - 1);
    return mach_vm_protect(mach_task_self(), page, vm_page_size, FALSE, protection) == KERN_SUCCESS;
}

int ck2_extended_install(uintptr_t base) {
    /* Validate every selected site before allocating or modifying code. This
       is called only in the constructor, after the caller's Mach-O UUID check. */
    const unsigned int all_sites = (1u << SITE_COUNT) - 1u;
    unsigned int site_mask = all_sites;
    const char *mask_value = getenv("CK2_WIDE_SITE_MASK");
    if (mask_value && *mask_value) {
        char *end = NULL;
        errno = 0;
        unsigned long parsed = strtoul(mask_value, &end, 0);
        if (errno || end == mask_value || *end || parsed > all_sites) {
            wide_log("invalid CK2_WIDE_SITE_MASK; no code changed");
            return 0;
        }
        site_mask = (unsigned int)parsed;
    }
    size_t active[SITE_COUNT];
    size_t active_count = 0;
    for (size_t i = 0; i < SITE_COUNT; i++)
        if (site_mask & (1u << i)) active[active_count++] = i;
    if (active_count == 0) {
        wide_log("wide renderer patching disabled by site mask");
        return 1;
    }
    char mask_message[96];
    snprintf(mask_message, sizeof(mask_message), "wide renderer site mask=0x%04x (%zu/%zu sites)",
             site_mask, active_count, (size_t)SITE_COUNT);
    wide_log(mask_message);
    for (size_t n = 0; n < active_count; n++) {
        size_t i = active[n];
        if (memcmp((void *)(base + sites[i].offset), sites[i].original, sites[i].length)) {
            wide_log("wide signature mismatch; no code changed"); return 0;
        }
    }
    for (size_t f = 0; f < FONT_COUNT; f++) {
        font_records[f] = calloc(WIDE_FONTS[f].count, sizeof(CK2GameGlyph));
        if (!font_records[f]) goto fail_fonts;
        for (size_t g = 0; g < WIDE_FONTS[f].count; g++)
            memcpy(font_records[f] + g, WIDE_FONTS[f].metrics[g].metrics, 7 * sizeof(int32_t));
    }
    /* Non-overwriting fixed allocation provides rel32 CALL relays. Search
       outside the image; failure leaves the game code intact. */
    mach_vm_address_t relay = 0;
    for (unsigned int i = 0; i < 512; i++) {
        mach_vm_address_t candidate = (base + 0x20000000 + i * 0x10000) & ~((uintptr_t)vm_page_size - 1);
        if (mach_vm_allocate(mach_task_self(), &candidate, vm_page_size, VM_FLAGS_FIXED) == KERN_SUCCESS) {
            relay = candidate; break;
        }
    }
    if (!relay) { wide_log("wide relay allocation failed"); goto fail_fonts; }
    unsigned char *code = (void *)relay;
    for (size_t i = 0; i < SITE_COUNT; i++) {
        uintptr_t target = (i < 6 || i >= 8) ? (uintptr_t)ck2_extended_bridge
            : i == 6 ? (uintptr_t)wide_width : (uintptr_t)wide_required;
        absolute_jump(code + i * 32, target);
        if (i >= 6) {
            unsigned char *trampoline = code + 512 + (i - 6) * 32;
            memcpy(trampoline, sites[i].original, 6);
            absolute_jump(trampoline + 6, base + sites[i].offset + 6);
        }
    }
    if (mach_vm_protect(mach_task_self(), relay, vm_page_size, FALSE, VM_PROT_READ | VM_PROT_EXECUTE) != KERN_SUCCESS) {
        wide_log("wide relay executable protection failed"); goto fail_relay;
    }
    original_width = (void *)(relay + 512);
    original_required = (void *)(relay + 544);
    game_base = base;
    /* Make every target page writable before the first write. Pages can be
       shared by several sites. COPY requests a private copy of signed TEXT. */
    size_t prepared = 0;
    for (; prepared < active_count; prepared++) {
        size_t i = active[prepared];
        if (!protect_site(base + sites[i].offset, VM_PROT_READ | VM_PROT_WRITE | VM_PROT_COPY)) break;
    }
    if (prepared != active_count) {
        for (size_t n = 0; n < prepared; n++)
            if (!protect_site(base + sites[active[n]].offset, VM_PROT_READ | VM_PROT_EXECUTE)) abort();
        wide_log("wide TEXT write protection denied; no code changed"); goto fail_relay;
    }
    for (size_t n = 0; n < active_count; n++) {
        size_t i = active[n];
        unsigned char patch[8]; memset(patch, 0x90, sizeof(patch));
        patch[0] = (i < 6 || i >= 8) ? 0xe8 : 0xe9;
        intptr_t relative = (intptr_t)(relay + i * 32) - (intptr_t)(base + sites[i].offset + 5);
        if (relative < INT32_MIN || relative > INT32_MAX) abort(); /* Allocation invariant. */
        int32_t displacement = (int32_t)relative;
        memcpy(patch + 1, &displacement, 4);
        memcpy((void *)(base + sites[i].offset), patch, sites[i].length);
        sys_icache_invalidate((void *)(base + sites[i].offset), sites[i].length);
    }
    for (size_t n = 0; n < active_count; n++) {
        size_t i = active[n];
        if (!protect_site(base + sites[i].offset, VM_PROT_READ | VM_PROT_EXECUTE)) {
            /* Never run a partially installed renderer. Reopen all pages,
               restore original bytes, then restore RX. */
            for (size_t m = 0; m < active_count; m++)
                if (!protect_site(base + sites[active[m]].offset, VM_PROT_READ | VM_PROT_WRITE | VM_PROT_COPY)) abort();
            for (size_t m = 0; m < active_count; m++) {
                size_t j = active[m];
                memcpy((void *)(base + sites[j].offset), sites[j].original, sites[j].length);
            }
            for (size_t m = 0; m < active_count; m++) {
                size_t j = active[m];
                sys_icache_invalidate((void *)(base + sites[j].offset), sites[j].length);
            }
            for (size_t m = 0; m < active_count; m++)
                if (!protect_site(base + sites[active[m]].offset, VM_PROT_READ | VM_PROT_EXECUTE)) abort();
            wide_log("wide RX restoration failed; rolled back"); goto fail_relay;
        }
    }
    if (site_mask == all_sites)
        wide_log("wide nine glyph sites and two measurement entries installed");
    else
        wide_log("wide selected renderer sites installed");
    return 1;
fail_relay:
    mach_vm_deallocate(mach_task_self(), relay, vm_page_size);
fail_fonts:
    for (size_t f = 0; f < FONT_COUNT; f++) { free(font_records[f]); font_records[f] = NULL; }
    return 0;
}
