# The Blood test kit

[Blood](https://github.com/anomalyco/blood) is a new language from the team behind OpenCode. Ask First borrows one of its ideas: code
should say what it touches. This kit lets you check what we say about Blood, in a container that cannot see your files.

```bash
docker build -t blood-lab .
docker run --rm --network none blood-lab bash try.sh
docker run --rm --network none blood-lab python3 bench.py 50x20 200x55 500x110
```

## What we saw (Blood 0.0.30, Rust 1.101, 1 January 2027)

`try.sh`: four functions need 4 checks the first time. After a change inside one of them, 1 check. When that function changes its
promise (the types in its first line), the function that calls it is refused. A hidden file read is refused.

`bench.py`: the same made-up program in both languages, one line changed, then checked again. Median of 7 changes:

| Lines | Rust, `cargo check` | Blood, `blood check` |
|---|---|---|
| 9,000 | 0.06 s | 0.02 s |
| 99,000 | 0.51 s | 0.02 s |
| 495,000 | 2.75 s | 0.05 s |

A second run the same day gave 2.86 s and 0.03 s for the largest size. Both compilers found a planted type error every time. AMD Ryzen 9 9950X3D, 16 cores given to the container.

**Read this before you quote it.** The program is simple, machine-made code in one Rust crate. Real Rust projects are split into crates,
which makes checks faster. Blood calls itself early pre-alpha. This measures checking, not the speed of the finished program.
