#!/usr/bin/env python3
"""Deterministic cross-language workload: recursive fib + LCG sort checksum.
Identical algorithm/output in workload.c/.rs/.go/.rt. Prints one checksum line."""
import sys

def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)

def main():
    f = fib(32)
    x = 123456789
    a = []
    for _ in range(200000):
        x = (1103515245 * x + 12345) % 2147483648
        a.append(x % 1000003)
    a.sort()
    chk = 0
    for i, v in enumerate(a):
        chk = (chk + (i + 1) * v) % 1000000007
    print(f"fib={f} checksum={chk}")

if __name__ == "__main__":
    main()
