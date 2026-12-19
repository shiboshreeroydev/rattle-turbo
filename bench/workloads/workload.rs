// Deterministic cross-language workload: recursive fib + LCG sort checksum.
fn fib(n: i64) -> i64 { if n < 2 { n } else { fib(n - 1) + fib(n - 2) } }
fn main() {
    let f = fib(32);
    let mut x: u64 = 123456789;
    let mut a: Vec<i64> = Vec::with_capacity(200000);
    for _ in 0..200000 {
        x = (1103515245 * x + 12345) % 2147483648;
        a.push((x % 1000003) as i64);
    }
    a.sort();
    let mut chk: u64 = 0;
    for (i, v) in a.iter().enumerate() {
        chk = (chk + (i as u64 + 1) * (*v as u64)) % 1000000007;
    }
    println!("fib={} checksum={}", f, chk);
}
