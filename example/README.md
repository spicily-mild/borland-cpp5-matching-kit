# Worked example: rebuild a small program

`target/` holds a small program written for this kit. You compile it once and then treat `out/target.exe` as an exe of unknown
origin. `attempt/` is a first try at one of its two source files, with **two deliberate mistakes**. Run everything from the kit's folder,
after steps 1 and 2 of [the guide](../GUIDE_BY_HAND.md).

Tested on 2026-12-21 with Borland C++ 5.02 under Wine 9.0, on Linux. Not tested with 5.5.1. With another compiler your addresses and
results may differ; set `BC5_DIR` and `LIBDIR` (the library folder, Windows style). For Windows there are `.bat` files in place of the
`.sh` files; they have **not been tried**.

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
$PYTHON -I tools/find_in_exe.py example/out/target.exe --names example/out/names.json ~/.wine-bc5/drive_c/BC5/LIB/C0X32.OBJ ~/.wine-bc5/drive_c/BC5/LIB/CW32.LIB
```
`CW32.LIB` has 108 modules in the exe, `CW32MT.LIB` 87: the single-threaded library. All of it starts at 0x4012b4, so the program's
own code lies before that. The second command saves the names of the library functions, and of `_main`: 0x401108.

**4. Which functions?**
```sh
$PYTHON -I tools/find_functions.py example/out/target.exe --names example/out/names.json --from 0x401108 --to 0x4012b4
```
Seven: `_main` and six more. Keep the list.

**5. Which switches?**
```sh
$PYTHON -I tools/calibrate.py example/out/target.exe example/attempt/shapes.cpp --bcc tools/wine/bcc32
```
Three sets share the first place with 4 of 6 functions, all with `-5 -O2 -k-`. These functions cannot show whether `-x-` or `-a4` was used.

**6. Compile the attempt and find it in the exe.**
```sh
sh example/build_mine.sh
$PYTHON -I tools/find_in_exe.py example/out/target.exe example/out/mine/shapes.obj
```
Four functions are found; `clampTo` and `spread` are not. Compare with the list of step 4: the functions stand in the order of the source, so
`clampTo` is the one at 0x4011d4 (30 bytes) and `spread` the one at 0x401220 (62 bytes).

**7. The first mistake.**
```sh
$PYTHON -I tools/try_func.py example/attempt/shapes.cpp '@clampTo$qiii' example/out/target.exe 0x4011d4 30 \
    --bcc tools/wine/bcc32 --flags "-5 -O2 -k- -x-" --out example/out/try
```
The target has `pop ebp` / `ret` three times, yours once. What does that say about the source? Change
`example/attempt/shapes.cpp` and run the command again until it says `SAME-SHAPE`. (Answers at the end.)

**8. The second mistake.** The same command for `spread`, with `-S`, which ignores registers:
```sh
$PYTHON -I tools/try_func.py example/attempt/shapes.cpp '@spread$qpxii' example/out/target.exe 0x401220 62 \
    --bcc tools/wine/bcc32 --flags "-5 -O2 -k- -x-" --out example/out/try -S
```
`REGISTERS-ONLY`: the code is right, the spelling is not. `spread_marked.cpp` is a copy of the function with two places marked. Let the tool try them:
```sh
$PYTHON -I tools/try_many.py example/attempt/spread_marked.cpp '@spread$qpxii' example/out/target.exe 0x401220 62 \
    --bcc tools/wine/bcc32 --flags "-5 -O2 -k- -x-" --out example/out/many
```
The first mark decides it, the second changes nothing. Put the winner into `example/attempt/shapes.cpp`.

**9. Link.** `main` stays unwritten: it is cut out of the exe and linked with your file. The resources come out of the exe too.
```sh
sh example/build_mine.sh
sh example/relink.sh
```
With both functions right: `IDENTICAL`. Try it with the first mistake too: `clampTo` is then 4 bytes shorter, everything after it moves, and
about 36,000 bytes differ. The last line names `sumPositive` as the first that moved: the cause is the function before it.

The ranges are in `example/project.json`. Where they come from: the code from step 4; the data of `shapes` from step 6; the data of `main`
begins where that of the startup object ends, at the next multiple of 4 (`find_in_exe.py example/out/target.exe` with `C0X32.OBJ`).

<details><summary>Answers</summary>

Step 7: the original returns early, once per case, instead of collecting a result: `if (value < low) return low;`, then
`if (value > high) return high;`, then `return value;`.

Step 8: `lowest` is declared before `highest`.
</details>
