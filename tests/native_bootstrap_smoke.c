/* Exercise actual dyld interposition before libSystem/pthread initialization. */
#include <assert.h>
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static __thread int fixture_tls;
static unsigned char copied[4096];
static void prepare_fixture(void) __attribute__((constructor));

static void prepare_fixture(void) {
    unsigned char *input = malloc(sizeof(copied));
    assert(input != NULL);
    memset(input, 0x5a, sizeof(copied));
    assert(memcpy(copied, input, sizeof(copied)) == copied);
    free(input);
    fixture_tls = 123;
}

int main(void) {
    Dl_info image;
    assert(dladdr((void *)memcpy, &image) != 0);
    assert(strstr(image.dli_fname, "libck2-bootstrap.dylib") != NULL);
    assert(fixture_tls == 123);
    for (size_t index = 0; index < sizeof(copied); index++) {
        assert(copied[index] == 0x5a);
    }
    char buffer[8];
    assert(strncpy(buffer, "ok", sizeof(buffer)) == buffer);
    assert(memcmp(buffer, "ok\0\0\0\0\0\0", sizeof(buffer)) == 0);
    puts("dyld bootstrap interposition: reached main with memcpy, strncpy and TLS intact");
    return 0;
}
