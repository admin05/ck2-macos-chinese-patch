/* Run CK2's original ParseFromString state machine. Only CString storage,
   allocation, and vector capacity helpers are replaced by fixture helpers.
   Game instructions are extracted locally, never committed. */
#include <assert.h>
#include <stdint.h>
#include "ck2_format_fixture.h"
#include "ck2_runtime_probe.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

typedef struct { uintptr_t storage[3]; } String;
typedef struct { void **begin, **end, **capacity; } Vector;
typedef struct { Vector parts, dependent; } Format;
typedef struct { uintptr_t vtable; String text; } StaticPart;

static size_t string_size(const String *s) {
    const unsigned char *p = (const void *)s;
    return p[0] & 1 ? s->storage[1] : p[0] >> 1;
}
static const char *string_data(const String *s) {
    return (*(const unsigned char *)s & 1) ? (const char *)s->storage[2] : (const char *)s + 1;
}
static void string_init(String *s) { memset(s, 0, sizeof(*s)); }
static void string_set(String *s, const char *data, size_t length) {
    string_init(s);
    if (length < 23) {
        *(unsigned char *)s = (unsigned char)(length << 1);
        memcpy((char *)s + 1, data, length);
    } else {
        char *copy = malloc(length + 1); assert(copy);
        memcpy(copy, data, length); copy[length] = 0;
        s->storage[0] = (length + 1) | 1;
        s->storage[1] = length; s->storage[2] = (uintptr_t)copy;
    }
}
static void string_clear(String *s) {
    if (*(unsigned char *)s & 1) free((void *)s->storage[2]);
}
static unsigned char string_index(const String *s, unsigned int index) {
    assert(index < string_size(s)); return (unsigned char)string_data(s)[index];
}
static String *substring(String *out, const String *s, int first, int last) {
    assert(first >= 0 && last >= first && (size_t)last <= string_size(s));
    string_set(out, string_data(s) + first, (size_t)(last - first)); return out;
}
static void static_part(StaticPart *out, const String *s) {
    out->vtable = 0; string_set(&out->text, string_data(s), string_size(s));
}
static void noop(void *unused) { (void)unused; }
static void format_syntax(void) { _exit(23); }
static void jump(unsigned char *image, size_t offset, uintptr_t target) {
    const unsigned char instruction[] = {0xff, 0x25, 0, 0, 0, 0};
    memcpy(image + offset, instruction, 6); memcpy(image + offset + 6, &target, 8);
}

static void check(void (*parse)(Format *, void *, const String *),
                  const unsigned char *text, size_t length) {
    String input; string_set(&input, (const char *)text, length);
    void *parts[8] = {0}, *dependent[8] = {0};
    Format format = {{parts, parts, parts + 8}, {dependent, dependent, dependent + 8}};
    parse(&format, NULL, &input);
    assert(format.parts.end == parts + 1 && format.dependent.end == dependent);
    StaticPart *part = parts[0];
    assert(string_size(&part->text) == length);
    assert(memcmp(string_data(&part->text), text, length) == 0);
    string_clear(&part->text); free(part); string_clear(&input);
}

int main(void) {
    size_t image_size = 0x1280000;
    unsigned char *image = mmap(NULL, image_size, PROT_READ | PROT_WRITE,
                                MAP_PRIVATE | MAP_ANON, -1, 0);
    assert(image != MAP_FAILED);
    memcpy(image + 0xec9474, CK2_ORIGINAL_FORMAT, sizeof(CK2_ORIGINAL_FORMAT));
    jump(image, 0xf7eb70, (uintptr_t)string_init);
    jump(image, 0xf80b10, (uintptr_t)string_size);
    jump(image, 0xf801ea, (uintptr_t)string_index);
    jump(image, 0xf80efe, (uintptr_t)substring);
    jump(image, 0xecb578, (uintptr_t)static_part);
    jump(image, 0xfa073e, (uintptr_t)malloc);
    jump(image, 0xfa072c, (uintptr_t)free);
    jump(image, 0xece636, (uintptr_t)noop);
    jump(image, 0xece932, (uintptr_t)noop);
    /* Unsafe delimiters must reach an actual format branch. These endpoints
       stop the child before error logging or condition/database evaluation. */
    jump(image, 0xf7941a, (uintptr_t)format_syntax);
    jump(image, 0xec7ae4, (uintptr_t)format_syntax);
    assert(mprotect(image, image_size, PROT_READ | PROT_EXEC) == 0);
    void (*parse)(Format *, void *, const String *) = (void *)(image + 0xec9474);
    const unsigned char ascii[] = "WIDE 600 / 4084 - PAGE 1/7";
    check(parse, ascii, sizeof(ascii) - 1);
    size_t count = sizeof(RUNTIME_CORPUS_IDS) / sizeof(RUNTIME_CORPUS_IDS[0]);
    for (size_t i = 0; i < count; i += 20) {
        size_t size = count - i < 20 ? count - i : 20;
        unsigned char row[65] = "01: ";
        memcpy(row + 4, RUNTIME_CORPUS_TOKENS + i * 3, size * 3);
        check(parse, row, 4 + size * 3);
    }
    for (size_t i = 0; i < 2; i++) {
        pid_t child = fork(); assert(child >= 0);
        if (!child) {
            /* U+5080 / U+54BD emitted these delimiters in the old probe. */
            const unsigned char unsafe[] = {'0', '1', ':', ' ', 0x10,
                                            i ? 0xbd : 0x80, i ? 0x54 : 0x50};
            check(parse, unsafe, sizeof(unsafe)); _exit(0);
        }
        int status; assert(waitpid(child, &status, 0) == child);
        assert(WIFEXITED(status) && WEXITSTATUS(status) == 23);
    }
    assert(munmap(image, image_size) == 0);
    printf("real CK2 format parser: %zu CJK tokens unchanged; unsafe 80/BD rejected\n", count);
    return 0;
}
