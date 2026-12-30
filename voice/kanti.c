/* kanti "Some text." out.wav     write a 24 kHz mono WAV
 * kanti --lines FILE             print the reference checks for each line */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "kt.h"

#define SEED 0x5EED1234u
#define RATE 24000

/* WAV stores numbers least significant byte first. */
static void little(FILE *out, uint32_t value, int bytes) {
    for (int i = 0; i < bytes; i++) {
        fputc(value & 255u, out);
        value >>= 8;
    }
}

static void header(FILE *out, uint32_t bytes) {
    fwrite("RIFF", 1, 4, out);
    little(out, 36 + bytes, 4);
    fwrite("WAVEfmt ", 1, 8, out);
    little(out, 16, 4);             /* size of the format block */
    little(out, 1, 2);              /* PCM */
    little(out, 1, 2);              /* one channel */
    little(out, RATE, 4);
    little(out, RATE * 2, 4);       /* bytes per second */
    little(out, 2, 2);              /* bytes per frame */
    little(out, 16, 2);             /* bits per sample */
    fwrite("data", 1, 4, out);
    little(out, bytes, 4);
}

/* Use or copy these samples before returning to the engine. */
static void sink(const int16_t *pcm, int n, void *user) {
    FILE *out = user;
    for (int i = 0; i < n; i++) little(out, (uint16_t)pcm[i], 2);
}

static int check_lines(const char *path);

int main(int argc, char **argv) {
    if (argc != 3) {
        fprintf(stderr, "usage: kanti \"Some text.\" out.wav\n       kanti --lines FILE\n");
        return 2;
    }
    kt_init();
    if (!strcmp(argv[1], "--lines")) return check_lines(argv[2]);

    /* Write beside the target and swap it in when done, so a failed run keeps the old file. */
    char part[4096];
    int len = snprintf(part, sizeof part, "%s.part", argv[2]);
    if (len < 0 || (size_t)len >= sizeof part) {
        fprintf(stderr, "File name too long\n");
        return 1;
    }
    FILE *out = fopen(part, "wb");
    if (!out) { perror(part); return 1; }
    header(out, 0);                 /* reserve space until we know the length */
    int samples = kt_say(argv[1], SEED, sink, out);
    if (samples <= 0 || ferror(out) || fseek(out, 0, SEEK_SET)) {
        fprintf(stderr, "Could not render speech to %s\n", argv[2]);
        fclose(out);
        remove(part);
        return 1;
    }
    header(out, (uint32_t)samples * 2);
    int failed = ferror(out);
    if (fclose(out) || failed || rename(part, argv[2])) {
        perror(argv[2]);
        remove(part);
        return 1;
    }
    printf("%s: %.2f s of speech\n", argv[2], (double)samples / RATE);
    return 0;
}

/* For make test, checksum the same PCM bytes instead of writing a WAV. */
static void checksum(const int16_t *pcm, int n, void *user) {
    uint32_t *sum = user;
    for (int i = 0; i < n; i++) {
        uint16_t v = (uint16_t)pcm[i];
        *sum = (*sum ^ (v & 255u)) * 16777619u;
        *sum = (*sum ^ (v >> 8)) * 16777619u;
    }
}

static int check_lines(const char *path) {
    FILE *in = fopen(path, "r");
    if (!in) { perror(path); return 1; }
    char line[2000];
    for (int i = 1; fgets(line, sizeof line, in); i++) {
        line[strcspn(line, "\r\n")] = 0;
        uint32_t sum = 2166136261u;
        int samples = kt_say(line, SEED, checksum, &sum);
        if (samples <= 0) {
            fprintf(stderr, "Line %d could not be spoken\n", i);
            fclose(in);
            return 1;
        }
        printf("%d %d %u\n", i, samples, (unsigned)sum);
    }
    int failed = ferror(in);
    if (fclose(in) || failed) { perror(path); return 1; }
    return 0;
}
