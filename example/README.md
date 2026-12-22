# Worked example: rebuild a small program

`target/` holds a small program written for this kit. You compile it once and then treat `out/target.exe` as an exe of unknown
origin. `attempt/` is a first try at one of its two source files, with **one deliberate mistake**. Run everything from the kit's folder,
after steps 1 and 2 of [the guide](../GUIDE_BY_HAND.md).

Tested on 2026-12-21 with Borland C++ 5.02 under Wine 9.0, on Linux. Not tested with 5.5.1. With another compiler your addresses and
results may differ; set `BC5_DIR` and `LIBDIR` (the library folder, Windows style).

**1. Make the target.** Do not look in `target/` or `out/answer/`.
```sh
sh example/build_target.sh
```
**2. Who made it?**
```sh
$PYTHON -I tools/identify.py example/out/target.exe
```
You see the 1996 banner and three of three signs for ILINK32: Borland C++ 5.02.

**3. Which library?**
```sh
$PYTHON -I tools/find_in_exe.py example/out/target.exe ~/.wine-bc5/drive_c/BC5/LIB/CW32.LIB ~/.wine-bc5/drive_c/BC5/LIB/CW32MT.LIB
```
`CW32.LIB` has 108 modules in the exe, `CW32MT.LIB` 87: the single-threaded library. All of it starts at 0x401258, so the program's
own code lies before that.

**4. Which switches?**
```sh
$PYTHON -I tools/calibrate.py example/out/target.exe example/attempt/shapes.cpp --bcc tools/wine/bcc32
```
Three sets share the first place with 4 of 5 functions, all with `-5 -O2 -k-`. These functions cannot show whether `-x-` or `-a4` was used.

**5. Compile the attempt and find it in the exe.**
```sh
sh example/build_mine.sh
$PYTHON -I tools/find_in_exe.py example/out/target.exe example/out/mine/shapes.obj
```
Four functions are found; `clampTo` is not. The one before it starts at 0x401198 and has 32 bytes, so `clampTo` must start at 0x4011b8. The
next one starts at 0x4011d8, so there are 32 bytes for it.

**6. See the difference.**
```sh
$PYTHON -I tools/try_func.py example/attempt/shapes.cpp '@clampTo$qiii' example/out/target.exe 0x4011b8 32 \
    --bcc tools/wine/bcc32 --flags "-5 -O2 -k- -x-" --out example/out/try
```
The target has `pop ebp` / `ret` three times, yours once. What does that say about the source? Change
`example/attempt/shapes.cpp` and run the command again until it says `SAME-SHAPE`. (Answer at the end.)

**7. Link.** `main` stays unwritten: it is cut out of the exe and linked with your file.
```sh
sh example/build_mine.sh
sh example/relink.sh
```
With the right function: `IDENTICAL`. Try it with the mistake too: `clampTo` is then 4 bytes shorter, everything after it moves, and
about 36,000 bytes differ. That is why lengths come first.

The script takes the addresses of `main` from the linker map in `out/answer/`. In a real project you work them out (guide, step 10).

<details><summary>Answer to step 6</summary>

The original returns early, once per case, instead of collecting a result: `if (value < low) return low;`, then
`if (value > high) return high;`, then `return value;`.
</details>
