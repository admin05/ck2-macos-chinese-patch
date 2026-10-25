#include "ck2_wide_text.h"
#include "ck2_wide_fixture.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void token(unsigned char *out, uint16_t id) {
    out[0] = 0x10; out[1] = (unsigned char)id; out[2] = (unsigned char)(id >> 8);
}

static CK2WideStatus run(const unsigned char *data, size_t length, int32_t wrap,
                         CK2WidePlacement *p, size_t capacity, CK2WideResult *r) {
    return ck2_wide_layout(&PROTOTYPE_FONT, data, length,
                          (CK2WideOptions){wrap, 'W'}, p, capacity, r);
}

int main(void) {
    assert(PROTOTYPE_FONT.count > 4096);
    assert(ck2_wide_validate_font(&PROTOTYPE_FONT) == CK2_WIDE_OK);
    unsigned char data[512 * 3];
    CK2WidePlacement placements[513];
    CK2WideResult result, measured;
    int64_t expected_width = 0;
    for (size_t i = 0; i < 512; i++) {
        const CK2WideGlyph *g = ck2_wide_find(&PROTOTYPE_FONT, PROBE_IDS[i]);
        assert(g && g->id > 255);
        expected_width += g->xadvance;
        token(data + i * 3, PROBE_IDS[i]);
        for (size_t j = 0; j < i; j++) assert(PROBE_IDS[j] != PROBE_IDS[i]);
    }
    assert(run(data, sizeof(data), 0, placements, 512, &result) == CK2_WIDE_OK);
    assert(result.glyph_count == 512 && result.width == expected_width && result.lines == 1);
    assert(run(data, sizeof(data), 0, NULL, 0, &measured) == CK2_WIDE_OK);
    assert(measured.width == result.width && measured.height == result.height);
    for (size_t i = 0; i < 512; i++) {
        assert(placements[i].glyph->id == PROBE_IDS[i]);
        assert(placements[i].byte_offset == i * 3 && placements[i].byte_length == 3);
    }
    assert(run(data, sizeof(data), 128, placements, 512, &result) == CK2_WIDE_OK);
    assert(result.lines > 32 && result.width <= 128);
    assert(run(data, sizeof(data), 128, NULL, 0, &measured) == CK2_WIDE_OK);
    assert(measured.lines == result.lines && measured.width == result.width);
    /* Source glyph IDs survive all 65,536 keys; no byte truncation in lookup. */
    size_t found = 0;
    for (uint32_t id = 0; id <= 65535; id++) {
        const CK2WideGlyph *g = ck2_wide_find(&PROTOTYPE_FONT, (uint16_t)id);
        if (g) {
            assert(g->id == id);
            unsigned char t[3]; token(t, (uint16_t)id);
            assert(run(t, sizeof(t), 0, placements, 1, &result) == CK2_WIDE_OK);
            assert(placements[0].glyph == g && result.width == g->xadvance);
            found++;
        }
    }
    assert(found == PROTOTYPE_FONT.count);
    /* Four token modes, using existing 单, 作, 继, 开. */
    const unsigned char modes[] = {0x10,0x55,0x53,0x11,0x6b,0x4f,0x12,0xe7,0x75,0x13,0x0f,0x56};
    const uint16_t ids[] = {0x5355,0x4f5c,0x7ee7,0x5f00};
    assert(run(modes,sizeof(modes),0,placements,4,&result)==CK2_WIDE_OK);
    for(size_t i=0;i<4;i++) assert(placements[i].glyph->id==ids[i]);
    const unsigned char mixed[] = {'A',0xA7,'Y',0x10,0x55,0x53,0xA7,'!','1','\r','\n','B','\\','n','C'};
    assert(run(mixed,sizeof(mixed),0,placements,5,&result)==CK2_WIDE_OK);
    assert(result.glyph_count==5 && result.lines==3);
    assert(placements[1].color=='Y' && placements[2].color=='W');
    assert(placements[3].line==1 && placements[4].line==2);
    for(size_t n=1;n<3;n++) {
        unsigned char *short_data=malloc(n);memset(short_data,0x10,n);
        assert(run(short_data,n,0,placements,1,&result)==CK2_WIDE_TRUNCATED_TOKEN);
        free(short_data);
    }
    const unsigned char underflow[]={0x11,1,0},overflow[]={0x12,0xff,0xff};
    assert(run(underflow,3,0,placements,1,&result)==CK2_WIDE_INVALID_TOKEN);
    assert(run(overflow,3,0,placements,1,&result)==CK2_WIDE_INVALID_TOKEN);
    const unsigned char missing[]={0x10,0xff,0xff};
    assert(run(missing,3,0,placements,1,&result)==CK2_WIDE_MISSING_GLYPH);
    assert(result.missing_glyph==65535 && result.error_offset==0);
    assert(run((unsigned char*)"$NAME$",6,0,placements,8,&result)==CK2_WIDE_UNRESOLVED_TEXT);
    assert(run((unsigned char*)"[Root.GetName]",15,0,placements,8,&result)==CK2_WIDE_UNRESOLVED_TEXT);
    assert(run((unsigned char*)"@ABC",4,0,placements,8,&result)==CK2_WIDE_UNSUPPORTED_CONTROL);
    const unsigned char bad_color[]={0xA7,'0'};
    assert(run(bad_color,2,0,placements,1,&result)==CK2_WIDE_UNSUPPORTED_CONTROL);
    memset(&placements[1],0x5a,sizeof(placements[1]));
    CK2WidePlacement guard=placements[1];
    assert(run(data,sizeof(data),0,placements,1,&result)==CK2_WIDE_OUTPUT_FULL);
    assert(memcmp(&placements[1],&guard,sizeof(guard))==0);
    assert(run(NULL,0,0,NULL,0,&result)==CK2_WIDE_OK && result.height==0);
    CK2WideGlyph invalid[2]={{.id=65,.xadvance=1},{.id=65,.xadvance=1}};
    CK2WideFont bad={invalid,2,16};
    assert(ck2_wide_validate_font(&bad)==CK2_WIDE_INVALID_FONT);
    CK2WideGlyph huge={.id=65,.xadvance=INT32_MAX};
    CK2WideFont large={&huge,1,16};
    assert(ck2_wide_layout(&large,(unsigned char*)"AA",2,(CK2WideOptions){0,'W'},
                           NULL,0,&result)==CK2_WIDE_OVERFLOW);
    /* Deterministic malformed-input coverage under ASan/UBSan. */
    uint32_t rng=12345;
    for(size_t n=0;n<5000;n++) {
        size_t length=n%33;
        unsigned char *random=malloc(length ? length : 1);
        for(size_t i=0;i<length;i++){rng=rng*1664525+1013904223;random[i]=(unsigned char)(rng>>24);}
        run(random,length,128,placements,32,&result);
        free(random);
    }
    puts("Wide text: 512 distinct CJK, 7368 glyphs, all BMP lookups, wrapping and bounds passed");
    return 0;
}
