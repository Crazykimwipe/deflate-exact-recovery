/* Compare a one-shot zlib raw stream without encoding past a decisive prefix. */
#include <stddef.h>
#include <stdint.h>
#include <zlib.h>

/* 0 = complete, 1 = already too different, 2 = already too long, -1 = error. */
int writer_prefix(const uint8_t *plain, unsigned size, const uint8_t *received,
                  unsigned expected, int level, unsigned *written, unsigned *difference)
{
    z_stream stream = {0};
    if (deflateInit2(&stream, level, Z_DEFLATED, -15, 8, Z_DEFAULT_STRATEGY) != Z_OK)
        return -1;
    stream.next_in = (Bytef *)plain;
    stream.avail_in = size;
    unsigned offset = 0, distance = 0;
    int mode = Z_NO_FLUSH, verdict = 0;
    uint8_t output[16384];
    for (;;) {
        stream.next_out = output;
        stream.avail_out = sizeof(output);
        int status = deflate(&stream, mode);
        unsigned amount = sizeof(output) - stream.avail_out;
        if (status != Z_OK && status != Z_STREAM_END &&
            !(status == Z_BUF_ERROR && mode == Z_NO_FLUSH && stream.avail_in == 0)) {
            verdict = -1;
            break;
        }
        for (unsigned i = 0; i < amount; ++i) {
            if (offset >= expected) {
                ++offset;
                verdict = 2;
                break;
            }
            distance += __builtin_popcount(output[i] ^ received[offset++]);
            if (distance > 2) {
                verdict = 1;
                break;
            }
        }
        if (verdict || status == Z_STREAM_END)
            break;
        if (mode == Z_NO_FLUSH && !stream.avail_in && stream.avail_out)
            mode = Z_FINISH;
    }
    /* Stopping early leaves a deliberately unfinished stream. */
    deflateEnd(&stream);
    *written = offset;
    *difference = distance;
    return verdict;
}
