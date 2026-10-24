/* memcpy and memmove alias on macOS; interposition must preserve both. */
#include <assert.h>
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void verify_moves(void) {
    const size_t lengths[] = {4, 8, 16, 32, 256, 4096, 65536};
    unsigned char *buffer = malloc(131072), *original = malloc(131072);
    assert(buffer != NULL && original != NULL);
    for (size_t test = 0; test < sizeof(lengths) / sizeof(lengths[0]); test++) {
        size_t length = lengths[test];
        for (size_t offset = 1; offset < length; offset *= 2) {
            for (int direction = 0; direction < 2; direction++) {
                for (size_t index = 0; index < length + offset; index++) {
                    buffer[index] = original[index] = (unsigned char)(index % 251);
                }
                if (direction == 0) {
                    assert(memmove(buffer + offset, buffer, length) == buffer + offset);
                    assert(memcmp(buffer + offset, original, length) == 0);
                    assert(memcmp(buffer, original, offset) == 0);
                } else {
                    assert(memmove(buffer, buffer + offset, length) == buffer);
                    assert(memcmp(buffer, original + offset, length) == 0);
                    assert(memcmp(buffer + length, original + length, offset) == 0);
                }
            }
        }
        memcpy(buffer, original, length);
        assert(memmove(buffer, buffer, length) == buffer);
        assert(memcmp(buffer, original, length) == 0);
        assert(memmove(buffer, original, 0) == buffer);
        assert(memcmp(buffer, original, length) == 0);
    }
    free(buffer);
    free(original);
}

static void verify_file_list(void) {
    char *files[5] = {strdup("dlc-b.zip"), strdup("dlc-c.zip"), strdup("dlc-d.zip"), NULL, NULL};
    assert(files[0] != NULL && files[1] != NULL && files[2] != NULL);
    /* Insert one item at the start, shifting existing allocated pointers. */
    memmove(files + 1, files, 4 * sizeof(*files));
    files[0] = strdup("dlc-a.zip");
    assert(files[0] != NULL);
    assert(strcmp(files[0], "dlc-a.zip") == 0);
    assert(strcmp(files[1], "dlc-b.zip") == 0);
    assert(strcmp(files[2], "dlc-c.zip") == 0);
    assert(strcmp(files[3], "dlc-d.zip") == 0);
    assert(files[4] == NULL);
    for (size_t index = 0; files[index] != NULL; index++) {
        free(files[index]);
    }
}

int main(void) {
    Dl_info image;
    assert(dladdr((void *)memmove, &image) != 0);
    assert(strstr(image.dli_fname, "libck2") != NULL);
    verify_moves();
    verify_file_list();
    puts("dyld overlap interposition: both directions, large moves and file-list release passed");
    return 0;
}
