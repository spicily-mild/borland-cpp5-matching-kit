# From an unknown exe to a relinked one, by hand

Do the [worked example](example/README.md) after step 2: it uses steps 3 to 10 on a program of 40 lines. Unknown words are in
[GLOSSARY.md](GLOSSARY.md). Commands are for a Linux shell in the kit's folder. We ran them on Linux with Wine; **we have not
run the kit on Windows itself**, where the compiler runs without Wine; the `.bat` files of the example are not tried.

## 1. Set up Python
```sh
python3 -m venv .venv
.venv/bin/pip install capstone
export PYTHON=$PWD/.venv/bin/python
```

## 2. Set up the compiler
To finish a program you need the release that made it. Most programs of 1997 and 1998 point to Borland C++ 5.02, which was sold on CD. To learn the
method, the free 5.5.1 is enough. Choose one:

### The free Borland C++ 5.5.1
Borland gave the command-line tools of C++Builder 5 away free in 2000. Its successor still serves the file (seen on 2026-12-21, 8,935,988 bytes):
`https://altd.embarcadero.com/download/bcppbuilder/freecommandLinetools.exe`
```
SHA-256  433b44741f07f2ad673eb936511d498c5a6b7f260f98c4d9a6da70c41a56d855
SHA-1    e41b9488f0c17dce3c902b07e6aa423c9fca8edb
```
No installer is needed. On Linux, with Wine and 7z, in the folder of the download:
```sh
sha256sum freecommandLinetools.exe
7z x -ounpacked freecommandLinetools.exe
```
**Now read `unpacked/license.txt`, and go on only if you accept it.** In plain words, and the text itself is what counts: it is for you
personally, to make and test programs that you create. You may not pass the tools on, and you may not disassemble them. That includes the libraries: they
are inside every exe you build, so look only at your own code there (`find_functions.py` has `--only` for this; do not open the library part in Ghidra).
```sh
export WINEPREFIX=~/.wine-bcc55; wineboot -i
mv unpacked "$WINEPREFIX/drive_c/BCC55"
printf -- '-IC:\\BCC55\\INCLUDE\r\n-LC:\\BCC55\\LIB;C:\\BCC55\\LIB\\PSDK\r\n' > "$WINEPREFIX/drive_c/BCC55/Bin/bcc32.cfg"
printf -- '-LC:\\BCC55\\LIB;C:\\BCC55\\LIB\\PSDK\r\n' > "$WINEPREFIX/drive_c/BCC55/Bin/ilink32.cfg"
export BC5_DIR='C:\BCC55' LIBDIR='C:\BCC55\LIB'
```
**Good for:** the whole worked example, learning, first tries at functions. **Not good for:** finishing a 5.02 program. Compiler, linker and
libraries are all later ones. Of 21 small functions, 14 came out the same as with 5.02 (switches `-5 -O2 -k- -x-`). So a function that differs with 5.5.1 may be right
with 5.02: do not change good source to please 5.5.1.

What is different when you work with 5.5.1:
- **Its linker leaves out a function that nothing refers to.** It is in your object but not in the exe; `relink.py` says so.
- `static` functions have no names in the object. The tools show them as one block, and `try_func.py` cannot pick one out.
- `find_in_exe.py` lists inline functions too, because the object does not tell them apart. One of them may stand in the part of another source file.
- Template functions have other names: `@%largest$i%$qpxii$i` where 5.02 writes `@largest$qpxii`. `try_func.py` prints the names in your object.

### Borland C++ 5.02
On Linux: install Wine, then copy an installed compiler folder to `~/.wine-bc5/drive_c/BC5`. No installer is needed. `BIN/BCC32.CFG` in
that folder must name the include and library folders:
```
-IC:\BC5\INCLUDE
-LC:\BC5\LIB
```
Test it: `tools/wine/bcc32` with no arguments prints the version and the list of switches. Wine may print `Read access denied for device`; that is harmless. Another place: set `BC5_DIR='C:\OTHER'`.

The commands from here on are written for 5.02 in `~/.wine-bc5`. For 5.5.1 put your own library paths in their place: `~/.wine-bcc55/drive_c/BCC55/Lib/cw32.lib`,
`cw32mt.lib`, `c0x32.obj`, `c0w32.obj` (small letters).

## 3. Identify the compiler and linker
```sh
$PYTHON -I tools/identify.py program.exe
```
It prints the clues and what they point to. The year in the run-time library's banner gives the release; the section names and two
other header fields give the linker. Ignore the time stamp: the linkers of 5.02 write nonsense there. If the exe is packed or has no
`Borland C++` text, solve that first.

## 4. Mark the library code
A large part of the exe is Borland's own library. You never write source for it.
```sh
$PYTHON -I tools/find_in_exe.py program.exe ~/.wine-bc5/drive_c/BC5/LIB/CW32.LIB ~/.wine-bc5/drive_c/BC5/LIB/CW32MT.LIB
```
The library with the most modules found is the one that was linked (`CW32` is single-threaded, `CW32MT` multi-threaded). Many
modules are in both, so expect both numbers above zero. The printed address range is mostly library; your work is before it. Do the
same for class libraries such as OWL or MFC if the program used one.

Then save the names. The later steps use this file. Give the startup object too (`C0X32.OBJ` for a console program, `C0W32.OBJ` for a windowed one):
```sh
$PYTHON -I tools/find_in_exe.py program.exe --names names.json ~/.wine-bc5/drive_c/BC5/LIB/C0X32.OBJ ~/.wine-bc5/drive_c/BC5/LIB/CW32.LIB
```

## 5. Find the functions
```sh
$PYTHON -I tools/find_functions.py program.exe --names names.json --to 0x4012b4 --csv functions.csv
```
`--to` is where the library begins (step 4). For a program you built with 5.5.1 add `--from` and `--only`, as in the example. Also open the exe in Ghidra (free): you need it to read the code. Compare the two lists. Usual mistakes:
- An empty function is one byte (`ret`). It is often joined to its neighbour.
- Constants and jump tables can follow a function. They are not code.
- Functions that are only called through a pointer or a vtable may be missing.

With `-O2`, every function starts at a multiple of 4 and the gap is filled with `nop`. Without `-O2` there is no gap.
A start is proven when a `call` goes there, or when your compiled function matches there. Correct the list as you go.

## 6. Find the switches
You need source you trust: a library that was built into the program and whose source is public, or a few tiny functions you can
write without doubt.
```sh
$PYTHON -I tools/calibrate.py program.exe known.cpp --bcc tools/wine/bcc32
$PYTHON -I tools/calibrate.py program.exe known.cpp --bcc tools/wine/bcc32 --base "-5 -O2 -k-"
```
The first command tries common sets; the second adds one switch at a time to the best one. Switches with an equal score cannot be
told apart by these functions; use more functions. Clues before you start: arguments in `eax`, `edx`, `ecx` mean `-pr`; `push ebp` in a
function that needs no frame means `-k` or no optimisation. **Do not go on until about ten functions are byte-equal.** With wrong switches
all later work is wasted.

## 7. Write one function
Start small: 20 to 100 bytes, few calls, no floating point. Read the assembly and Ghidra's C, then write plain C++ as a programmer of
the time would have. Types matter more than style: signed or unsigned, `int` or `short`, and the offsets of class members.

## 8. Compare
```sh
$PYTHON -I tools/try_func.py mine.cpp '@clampTo$qiii' program.exe 0x4011d4 30 \
    --bcc tools/wine/bcc32 --flags "-5 -O2 -k- -x-"
```
The arguments are: your file, the function's name as Borland spells it, the exe, the address, and the size there. A plain wrong name
prints the names in your object. The answer is on the first line:
- `SAME-SHAPE`: equal apart from addresses. Check by eye that it calls the right functions; only the final link proves that.
- `DIFF 86.7%`: not equal. The lines with `+` are only in the target, `-` only in yours.
- `REGISTERS-ONLY`, `SLOTS-ONLY` (with `-S` or `-s`): a hint for you. **It is not a match.**

## 9. Read the difference
Work only on the **first** difference; later ones often come from it. Then look it up in `BORLAND_CODEGEN_QUIRKS.md`. Common causes:

| you see | try |
|---|---|
| one number differs, in `[reg+N]` | a wrong class layout, not wrong code |
| extra `pop`/`ret` in the middle | early `return` in the original, or the reverse |
| `jl` against `jb` | signed against unsigned |
| the frame size (`sub esp, N`) differs | a local variable too many or too few |
| all equal, other registers | read `REGISTERS.md`: count the uses, then change the order of declarations, a temporary variable or an inline; `tools/try_many.py` tries the spellings you mark |

Try two to four spellings at a time. **Stop after two rounds that do not move the first difference.** Write down what you tried and go
to the next function. Some functions depend on compiler state that you cannot see yet; they often solve themselves when the
rest of the file is there. An almost equal function counts as zero.

## 10. Link
Matched functions prove little until they are linked. To link before everything is written, the rest of the program is cut out of
the exe as object files ("delinking"). One tool does it all: it cuts, links and compares.
```sh
$PYTHON -I tools/relink.py project.json --ilink tools/wine/ilink32
```
`project.json` lists the objects and their address ranges (`example/project.json` is one; the tool without arguments explains it). Go in this order:
1. **One object** for all of the program's own code, nothing of yours. The code range comes from step 5. The data range begins where the startup
   object's data ends (`find_in_exe.py program.exe C0X32.OBJ` prints it) and ends where the library's data begins. This must link and give `IDENTICAL`
   or `EQUAL EXCEPT FOR THE ORDER OF .reloc`. If not, a range or a library is wrong; the tool names what it misses.
2. **Split it** at the places where one source file ends and the next begins. Objects lie in the same order in code and in data.
3. **Give a piece an `"obj"`** when all its functions match. `find_in_exe.py program.exe mine.obj` prints where its data lies.

When the result differs, the last line names the first function that moved. The cause is just before it, mostly a function of the wrong
*length*. Fix lengths first.

If you link by hand, use a response file (`link.rsp` in the output folder is one): on the command line ILINK32 drops an object. Delete
the linker's state files (`.ilc`, `.ild`, `.ilf`, `.ils`) before each link, or it may use an old object (L11). For a program of
hundreds of files you may have to extend the tools (`MATCHING_METHOD.md` sections 3 and 4).

## 11. Count honestly
Count **bytes of functions that are identical in a passing link**, divided by the bytes you have to write (without library code). Do not
count functions: the small ones come first and flatter you. Keep "compiles and behaves the same" as a separate number.

## 12. When to stop
You are done when `cmp_exe.py` says `IDENTICAL`. You may also stop earlier: a program that is 90% matched and links with the rest
delinked can already be studied and changed. Decide what you need before you spend months on the last functions.
