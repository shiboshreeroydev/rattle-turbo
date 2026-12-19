// Deterministic cross-language workload: recursive fib + LCG sort checksum.
package main

import (
	"fmt"
	"sort"
)

func fib(n int64) int64 {
	if n < 2 {
		return n
	}
	return fib(n-1) + fib(n-2)
}

func main() {
	f := fib(32)
	x := uint64(123456789)
	a := make([]int64, 0, 200000)
	for i := 0; i < 200000; i++ {
		x = (1103515245*x + 12345) % 2147483648
		a = append(a, int64(x%1000003))
	}
	sort.Slice(a, func(i, j int) bool { return a[i] < a[j] })
	chk := uint64(0)
	for i, v := range a {
		chk = (chk + uint64(i+1)*uint64(v)) % 1000000007
	}
	fmt.Printf("fib=%d checksum=%d\n", f, chk)
}
