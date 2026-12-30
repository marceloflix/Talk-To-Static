/* SPDX-License-Identifier: Apache-2.0
 * The three chip-specific loops of kt.c for the vector unit of the ESP32-P4 (PIE), for -DKT_PIE_P4. The same results as the C versions in kt.c.
 *
 *   - The unit does not stop at an address that is no multiple of 16, it reads the block below. All buffers of kt.c are aligned.
 *   - Vector loads and stores take their address from x8-x15 and x24-x31 only, so the operands are tied to a0-a5.
 *   - q3 is not used: ESP-IDF v5.x up to v5.5.5 does not save it when it switches tasks.
 *   - Plain loops, no hardware loops. */
static const uint8_t KP[4][16] __attribute__((aligned(16))) = {
    {3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3},
    {4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4},
    {15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15},
    {8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8},
};

/* q5 = the high bits at bit 2, q0 = the low bits at bits 0-1: one row of 16 */
#define KP_ROW \
    "esp.andq q5, q5, q7\n" \
    "esp.andq q1, q0, q6\n" \
    "esp.orq q5, q5, q1\n" \
    "esp.vsub.s8 q5, q5, q7\n" \
    "esp.vst.128.ip q5, a1, 16\n"

/* n blocks of 128 3-bit weights: 16 bytes of low bits for rows 0-3, 16 for
 * rows 4-7, 16 of high bits. n >= 1. */
static void planes(const uint8_t *b_in, int8_t *o_in, int n_in)
{
    register const uint8_t *b __asm__("a0") = b_in;
    register int8_t *o __asm__("a1") = o_in;
    register int n __asm__("a2") = n_in;
    register const uint8_t *m __asm__("a3") = KP[0];
    register int one __asm__("a4") = 1;
    register int two __asm__("a5") = 2;
    __asm__ volatile(
        "esp.vld.128.ip q6, a3, 16\n"
        "esp.vld.128.ip q7, a3, 0\n"
        "esp.movx.w.sar a5\n"
        "1:\n"
        "esp.vld.128.ip q0, a0, 32\n"
        "esp.vld.128.ip q2, a0, -16\n"
        "esp.vsl.32 q5, q2\n"               /* row 0: high bit 0 */
        KP_ROW
        "esp.movx.w.sar a4\n"
        "esp.vsl.32 q5, q2\n"               /* row 1: high bit 1 */
        "esp.vsr.u32 q4, q2\n"              /* q4: the odd rows from here on */
        "esp.movx.w.sar a5\n"
        "esp.vsr.u32 q0, q0\n"
        KP_ROW
        "esp.vsr.u32 q0, q0\n"
        "esp.orq q5, q2, q2\n"              /* row 2 */
        KP_ROW
        "esp.vsr.u32 q0, q0\n"
        "esp.orq q5, q4, q4\n"              /* row 3 */
        KP_ROW
        "esp.vld.128.ip q0, a0, 32\n"
        "esp.vsr.u32 q2, q2\n"
        "esp.orq q5, q2, q2\n"              /* row 4 */
        KP_ROW
        "esp.vsr.u32 q0, q0\n"
        "esp.vsr.u32 q4, q4\n"
        "esp.orq q5, q4, q4\n"              /* row 5 */
        KP_ROW
        "esp.vsr.u32 q0, q0\n"
        "esp.vsr.u32 q5, q2\n"              /* row 6 */
        KP_ROW
        "esp.vsr.u32 q0, q0\n"
        "esp.vsr.u32 q5, q4\n"              /* row 7 */
        KP_ROW
        "addi a2, a2, -1\n"
        "bnez a2, 1b\n"
        : "+r"(b), "+r"(o), "+r"(n), "+r"(m)
        : "r"(one), "r"(two)
        : "memory");
}

/* n blocks of 32 4-bit weights, low nibbles first. n >= 1. */
static void nibbles(const uint8_t *b_in, int8_t *o_in, int n_in)
{
    register const uint8_t *b __asm__("a0") = b_in;
    register int8_t *o __asm__("a1") = o_in;
    register int n __asm__("a2") = n_in;
    register const uint8_t *m __asm__("a3") = KP[2];
    register int four __asm__("a4") = 4;
    __asm__ volatile(
        "esp.vld.128.ip q6, a3, 16\n"
        "esp.vld.128.ip q7, a3, 0\n"
        "esp.movx.w.sar a4\n"
        "1:\n"
        "esp.vld.128.ip q0, a0, 16\n"
        "esp.vsr.u32 q1, q0\n"
        "esp.andq q0, q0, q6\n"
        "esp.andq q1, q1, q6\n"
        "esp.vsub.s8 q0, q0, q7\n"
        "esp.vsub.s8 q1, q1, q7\n"
        "esp.vst.128.ip q0, a1, 16\n"
        "esp.vst.128.ip q1, a1, 16\n"
        "addi a2, a2, -1\n"
        "bnez a2, 1b\n"
        : "+r"(b), "+r"(o), "+r"(n), "+r"(m)
        : "r"(four)
        : "memory");
}

#define KP_MAC \
    "esp.vmulas.s8.xacc.ld.ip q0, a0, 16, q0, q1\n" \
    "esp.vld.128.ip q1, a1, 16\n"

/* c * 16 int8 pairs, c >= 1. The 40-bit sum is exact and fits 32 bits. The
 * last pair is multiplied without a load, so nothing past the end is read. */
static inline int32_t dot8(const int8_t *w_in, const int8_t *x_in, int c)
{
    register const int8_t *w __asm__("a0") = w_in;
    register const int8_t *x __asm__("a1") = x_in;
    register int fours __asm__("a2") = (c - 1) >> 2;
    register int ones __asm__("a3") = (c - 1) & 3;
    register int32_t v __asm__("a4");
    __asm__ volatile(
        "esp.zero.xacc\n"
        "esp.vld.128.ip q0, a0, 16\n"
        "esp.vld.128.ip q1, a1, 16\n"
        "beqz a2, 2f\n"
        "1:\n"
        KP_MAC KP_MAC KP_MAC KP_MAC
        "addi a2, a2, -1\n"
        "bnez a2, 1b\n"
        "2:\n"
        "beqz a3, 4f\n"
        "3:\n"
        KP_MAC
        "addi a3, a3, -1\n"
        "bnez a3, 3b\n"
        "4:\n"
        "esp.vmulas.s8.xacc q0, q1\n"
        "esp.movx.r.xacc.l a4\n"
        : "+r"(w), "+r"(x), "+r"(fours), "+r"(ones), "=r"(v)
        :
        : "memory");
    return v;
}
