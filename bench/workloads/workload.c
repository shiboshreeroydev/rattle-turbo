/* Deterministic cross-language workload: recursive fib + LCG sort checksum. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
static long fib(long n) { return n < 2 ? n : fib(n - 1) + fib(n - 2); }
static int cmp(const void *a, const void *b) {
    long x = *(const long *)a, y = *(const long *)b;
    return (x > y) - (x < y);
}
int main(void) {
    long f = fib(32);
    long *a = malloc(200000 * sizeof(long));
    if (!a) return 1;
    uint64_t x = 123456789;
    for (long i = 0; i < 200000; i++) {
        x = (1103515245ULL * x + 12345) % 2147483648ULL;
        a[i] = (long)(x % 1000003);
    }
    qsort(a, 200000, sizeof(long), cmp);
    uint64_t chk = 0;
    for (long i = 0; i < 200000; i++)
        chk = (chk + (uint64_t)(i + 1) * (uint64_t)a[i]) % 1000000007ULL;
    printf("fib=%ld checksum=%llu\n", f, (unsigned long long)chk);
    free(a);
    return 0;
}
