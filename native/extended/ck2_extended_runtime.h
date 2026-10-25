#ifndef CK2_EXTENDED_RUNTIME_H
#define CK2_EXTENDED_RUNTIME_H
#include <stddef.h>
#include <stdint.h>

/* Layout consumed by the version-locked CBitmapFont renderer. The game's
   original 256-entry table is never enlarged or populated with high IDs. */
typedef struct {
    int32_t x, y, width, height, xoffset, yoffset, xadvance;
    unsigned char kerning[512];
    int32_t kerning_count;
} CK2GameGlyph;

unsigned int ck2_extended_encode(unsigned char *text, size_t length);
int ck2_extended_install(uintptr_t base);
/* Registers saved by ck2_extended_bridge.S, including the CALL return address.
   The bridge restores everything except the original MOV destination. */
typedef struct {
    unsigned char xmm[256];
    uintptr_t r15, r14, r13, r12, r11, r10, r9, r8;
    uintptr_t rdi, rsi, rbp, rbx, rdx, rcx, rax, flags, return_address;
} CK2RegisterFrame;
void ck2_extended_resolve(CK2RegisterFrame *frame);
#endif
