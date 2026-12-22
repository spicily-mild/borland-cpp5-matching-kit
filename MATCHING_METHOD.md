# Matching method: compare, stop, record, integrate, count

How the private project decides that a function or file is done, and how it counts progress. Tools named here are in
`tools/` (copied) or described in TOOLS.md (not copied).

## 1. Per-function compare
**Inputs.** The bcc32 OMF object (`_TEXT` publics; inline functions and template members are communals, see
OBJECT_AND_LINKER_QUIRKS.md O1), the target exe, the function's address and extent there.

**Masking and normalising.**
- Compiled side: the bytes under every FIXUPP are zeroed (they are addresses the linker fills in). Trailing 0xCC/0x90/0x00
  are stripped on both sides (bcc32 pads each function to a dword).
- Target side: an immediate or displacement that falls inside the image is an address and is replaced by a placeholder;
  branch and call targets are not compared. A negative immediate (0xffffxxxx) is compared as a value.
- A switch jump table after `jmp [reg*4+table]` becomes one line with a letter pattern (which cases share code, in code
  order): a different pattern = case bodies in another source order.

**Verdicts (strict, the default).**
- `SAME-SHAPE` / "identical after normalisation": same instructions and operands apart from addresses. Not yet proof:
  normalisation hides a wrong call target (two same-shaped helpers), a wrong data target, a wrong type descriptor in a
  `dynamic_cast` (our full version checks those against RTTI; the kit's copy does not). The link checks them.
- `EXACT+calls`: identical apart from rel32 targets inside the TU: layout, not codegen. EXACT+calls is printed by the
  private tool only; the copied tools do not separate it.
- `DIFF n%`: difflib similarity over normalised instructions, with the first hunks.

**Lenient views are diagnostics, never a match.**
- `-s` ignores which stack slot a local uses and the frame size; `-S` also ignores which register is used.
- `--slots` pairs compiled slots with target slots over the equal instructions; bcc32 assigns slots by declaration order,
  so a slot off by 4 or 12 shows where a local was added or swapped.
- Lesson (measured cost): a function that printed 100% under `-S` was taken for exact and cost failed full relinks.
  Since then the one-shot tool (`try_func.py`) always runs the strict compare and prints `REGISTERS-ONLY` /
  `SLOTS-ONLY` with the strict figure when only the lenient one matches. Judge every round of spellings strictly.

**Reading the first difference.** Work on the FIRST differing instruction only; later hunks often follow from it. Look
its shape up in BORLAND_CODEGEN_QUIRKS.md. One operand that is a member offset or an allocation size is a class layout
problem (C9), not a spelling. An instruction after `ret` that looks like garbage is a literal-pool constant: decode it.

## 2. Spellings, the stop rule, and the `functional` tier
- **Round:** a set of variants of one function (cast, temporary, declaration place, `&&` vs nested `if`, ternary vs if/else,
  loop form, inline helper vs open code ...), each compiled and scored strictly. A script that writes the variants from a
  template and prints one table is cheaper than hand edits; a C++ "permuter" that applies such rewrites mechanically found
  some (splitting `&&` into nested `if`s, joining ifs).
- **Stop rule:** per function, **two rounds of variants that do not move the first difference** -> stop and record it.
  A class/file is finished when every function is exact, `functional`, or at its stop rule; do not hold a file open for its
  last stubborn functions. Parked items get one bounded new attempt only when there is a new idea.
- **`functional`** (never counted as matching) when all four hold:
  1. the source compiles with the calibrated flags;
  2. the `-S` compare shows no added, removed or changed instruction other than register choice, stack slot and
     instruction order inside one basic block, or each remaining hunk is explained in a comment;
  3. call targets and member offsets equal the target's;
  4. the reason it does not byte-match is written in the source comment and in the status table.
  The copied tools do not check condition 3 (they normalise call targets and addresses away); a link does (private
  project). Typical reasons: compiler state (quirks C10, C25), a register choice no spelling moved (C117).
- "Almost right counts as zero": a function counts only when it is byte-identical in the integrated link (section 4).
  Function-exact code that is not in the link yet is reported apart, as a second tier, never in the headline.

### 2.1 How to search for a spelling
Most of this list is from [starsiege-decompilation](https://github.com/leechristensen/starsiege-decompilation) (`reference/SWEEP-TECHNIQUES.md`), which collected it from many matching projects. Marked **(ours)** where we
have our own experience; the rest is their finding, not re-tested by us.

**Before you search**
- Look at the function's nearest matched relative first: a sibling class, the function before it, the same function in another
  build. Its author had the same habits. **(ours)**
- Mask registers and count the instructions that still differ. If the count is zero, only allocation is left: do the arithmetic of
  REGISTERS.md instead of random tries. If the function is far off (they say below about 70%), the structure is wrong: read the assembly again, do
  not search.
- Work at the first difference and shortly before it. Registers carry forward, so later statements rarely repair it. **(ours)**

**Say what kind of difference it is** before you try spellings. Each kind has its own cure, and only the last one is worth a search
(from notes LunarLaurus shared with us, in our words):

| kind | what you see | what to do |
|---|---|---|
| address or name | the instructions agree, only an address or a call target differs | find out what the target refers to; do not touch the code |
| inline or call | one side calls, the other has the code written out | find the helper function; compare which calls each side makes |
| control flow | other jumps, a `switch` built in another way, a shared or doubled end | look at the shape of the `if`, `switch` and `return`s |
| registers or order | same instructions, other registers, slots or order | REGISTERS.md first, then a limited search |

**Rewrites that solved most cases**, roughly by value. All keep the meaning if the parts are independent:
1. Remove a local that is read once; or give a call result a name. **(ours)**
2. Swap two neighbouring statements that do not depend on each other.
3. `x = a + b;` or `x = a; x += b;`
4. Swap the operands of a compare, a sum or a product. **(ours,** C160**)**
5. `a = k; b = k;` or `a = b = k;` **(ours,** C35, C114**)**
6. One local for two purposes, or two locals. **(ours,** C150, C163**)**
7. Move an assignment down to its first use.
8. `f(c ? x : y);` or `if (c) f(x); else f(y);`
9. Several `return`s, or one result variable; with and without `else` after a `return`. **(ours)**
10. Move a declaration into the innermost block, or out of it. **(ours,** C12, C162**)**
11. Replace written-out code by an inline from the headers, or the reverse. **(ours,** C108, C149**)**
12. Swap the two arms of an `if` with the condition reversed. **(ours,** C21**)**

**The search itself**
- Try single changes first, the kinds with the best record first, and stop at the first exact match.
- Do not keep only improvements. Some solutions go through a worse state: pairs and triples of changes. **(ours,** C167**)**
- Compare compiled code, not text: many spellings give the same object, and you need to score it only once.
- Remember what you tried. The same search on an unchanged function gives nothing new. **(ours)**
- Write down the searches that found nothing too: which functions, which spellings, which switches, how many compiles. LunarLaurus
  reports one of 12,405 compiled bodies without a single match; the note is what keeps the next person from running it again.
- After a match, take each change back in turn and keep only those that are needed.
- Start from the version that looks most natural, not from the one with the highest percentage.
- Limit the search by number of compiles, not by time.
- Refuse changes that alter the meaning, and lines no programmer would write. A match with nonsense in it teaches you nothing.

## 3. Partial files
A source file may hold only a contiguous run of an original file's functions; the rest of the original file stays as
bytes cut from the target exe ("delinked") and the two are linked together.
- **Cut at function starts.** bcc32 pads each function to a dword, so every cut is dword-aligned and the linker's padding
  between objects reproduces it. Give each part its own `_TEXT` address. Name parts `<file>_pN.cpp` with the target range in
  a first-line comment. Declarations shared by the parts go in a private header.
- **The part that holds the key virtual (usually the constructor's part) emits the vtable** and needs the `_DATA`
  placement of a whole file; keep constructors out of partial files until the class matches (C30).
- **Literals and the dword rule.** An object's `_DATA` starts dword-aligned and is padded to a dword. Borland puts a file's
  literals in function order, then the strings of template communals. So a part can own string literals only if its run
  of literals starts and ends on a dword boundary in the target. Otherwise leave out the functions that own the literals
  at the edges, or cut where the data is aligned. Our later device lifts this: the part is linked from a copy whose `_DATA`
  is widened to the enclosing dwords with the target's neighbouring bytes (it refuses when its own fixups do not imply the
  address, when a borrowed byte is relocated, or when a public/fixup lies in replaced padding). Limits measured: two parts
  cannot share one dword; parts' data must lie in the same order as their code.
- **Header literals in a tail part** (O3b): a part compiled with the real headers gets the headers' default-argument
  literals at the start of its `_DATA`; the original file has them once, at its first literal.
- **A static helper defined in another part** must be declared `extern` in this part (C127). A file's static that other
  files use must be defined in its owning part, or the link shows a placeholder value at the users' fixups.
- A partial object whose `_DATA` is shorter than a dword (one `bool`) leaves linker padding where the target has the
  original compiler's zeros: keep such a function `functional` until the file is whole.

## 4. Preflight vs full relink
**Full relink** is the proof: every matched object plus the delinked remainder linked with ILINK32 into a whole exe,
compared byte for byte with the target outside the masked uninitialised linker bytes (L5) and the `.reloc` order of
delinked blocks. A file is done only when it is in the link list and the full check passes. Our full check took about
3 minutes; a failure is triaged by where the first shift starts (code moved, data moved, BSS moved, or bytes differ in place).

**Preflight** (about 4 s per file, run BEFORE adding a line to the link list) checks one object alone:
1. strict compare of every public function and of the `_DATA` bytes at the given addresses (a registers-only function
   is reported: record it `functional`, the swap cannot work);
2. owner: which existing link-list lines overlap the object's text/data/BSS ranges by ADDRESS (file names lie: a part
   named after one class held another class's function);
3. placement: the delinker's placement pass on the object alone (unreferenced `_DATA`, header literals, mid-dword data;
   prints the address its fixups imply when the given one is wrong);
4. externals: each external by the target address of its fixup sites; inside another matched file the name must be a
   public of that object (else `Unresolved external`).
Gate: the four failed runs of one swap were each named, and 25 already-matched lines run as new gave 25 PASS, 0 false
FAIL. Not checked by the preflight, so a PASS is a hint: bytes of kept communals, names other files use for addresses in
the new object, link order and communal ownership over the whole list (L2), externals only referenced from communals,
import thunks, library data.

**A check that checked nothing has failed.** A wrong path or a missing linker can leave a check with an empty list, and an empty list has no
errors. Let every check print how many functions or files it compared, and stop with an error when that number is zero, or when a tool or a
library is missing. (LunarLaurus's notes; one of their test sets was skipped this way without a word.)

## 5. Counting progress in bytes
- **Headline = matched bytes / reconstructable bytes.** Reconstructable = the code the project must write; library
  ranges linked from the original `.lib` (RTL, startup, import thunks; found by the module scan) are excluded and reported
  separately. Ours ended at more than 99.99%; the few bytes left are filler that the linker writes. A function count is second; small functions finish first, so counts flatter progress.
- **Only the integrated link counts.** After a passing full relink, every function lying WHOLE inside the text range of a
  matched file is marked matching; rows no longer inside one go back to unstarted. Each file's end is rounded up to its
  dword (before that, the last function of every file whose code ended short of a dword was missed: 125 functions, 33,442 B).
- **Function starts are corrected as files are split.** The first inventory (function starts from an analysis of the
  exe) merges things: a 1-byte empty function, a short function after a float constant pool, two functions with no gap.
  Working a file reveals the real starts, and the status rows are split there (a row is credited only when it lies whole
  inside matched code). Our status table now has about a fifth more rows than the first inventory.
- **So unit counts cannot be subtracted from a function inventory.** "Inventory minus matched units" mixes two different
  partitions of the same bytes: the inventory's units are coarser and the matched ones finer, and both change as files are
  split, so the difference is neither the work left nor stable. Bytes are invariant under splitting; count bytes, and
  derive "left" as reconstructable bytes minus matched bytes.
- A separate "from source" figure counts the bytes of every matched object's text and data ranges in the link (it also
  includes padding, communals and merged small functions, so it differs a little from the status-table figure); report
  both with their names, never mix them.

## 6. Cross-project verification gotchas

These checks came from a second Borland project. They are verification aids; none of them creates a new matching
tier or overrides the integrated-link proof in section 4.

### 6.1 PE export ordinals

This holds for every PE file, not only Borland's. The export name table is sorted by name, while the ordinal table maps a name index to an index in the export
address table. Read each row as:

```text
name = names[i]
index = ords[i]              # an index, not yet the ordinal
rva = functions[index]
ordinal = ordinal_base + index
```

Using `ords[i]` as a name index swaps function bodies even though the resulting RVAs and digests can still look
plausible. When attributing an RVA to an export, check the ordinal table explicitly and keep the raw name index and
function-table index distinct in the evidence record. The target in TOOLCHAIN_IDENTIFICATION.md section 8 has a single
export, so in practice this bites when you hash your own probe DLL, not the target: a swapped index still yields
plausible RVAs and digests.

### 6.2 Boundary evidence: caller, ret, padding

Do not treat all function-boundary evidence as equal.

- Strong: an instruction-aligned direct `E8` caller at the candidate start, with the call target and extent agreeing
  with the inventory.
- Weaker but real: NOP padding ending exactly at the committed length, followed by a single decoded `ret` at that
  length.
- **Decode; do not search for the byte `C3`.** A function can end in `C2 imm16` (`ret n`), and the byte `C3` also occurs inside
  other instructions. A byte search then stops too early or runs into the next function, and the digest is that of the wrong
  bytes. Decode instruction by instruction and accept `C3`, `C2`, `CB` and `CA` as returns.
- **The first `ret` is not always the end.** A function may have several returns, and a jump table or float constants may follow
  the last one. The end is where the next proven start (minus padding) lies.

Record which kind of evidence was seen. Never label padding-only evidence as caller-backed, and never let either kind
replace a strict compare or an integrated link.

### 6.3 Repeated digests

Identical byte bodies at different RVAs are legitimate for trivial leaves and wrappers. Counting must deduplicate by
target range or unit identity, not by digest alone. A digest collision between two distinct RVAs is evidence that the
bodies are the same shape, not that the later RVA is a duplicate row to discard. The target in TOOLCHAIN_IDENTIFICATION.md
section 8 is the extreme case: four digests cover 131 regions, because the 5-byte empty frame alone occurs at 61 of them.

### 6.4 Evidence tiers across projects

Another project may publish `byte_equal`, `flagged`, `debt`, or `functional` separately. Keep the vocabulary explicit:
a lenient `SAME-SHAPE`, a diagnostic `-S` result, a `functional` explanation, or an informational flag is never a source
match. "Almost right counts as zero" remains the rule.

## 7. From two thirds to the whole program: what we learned
Our project stood at 67.6% of the bytes on 2026-12-03. Two weeks later the whole program linked from source: about 540 source files, byte-equal to the
target apart from the bytes ILINK32 leaves unset, with every page of `.reloc` in the original order too. In general terms:

**What blocked us**
- **File borders, not code.** Many functions were exact but could not go into the link: their file was incomplete, a literal lay in the middle of a
  dword, or the wrong object owned an inline function (L2). Section 3 describes our tricks for partial files. They were needed on the way,
  and in the end those for data all disappeared: once the original file was whole and in order, its data fell into place. What stayed is a list that
  says which object keeps which communal.
- **Wrong headers.** One missing inline, virtual or member moved registers or data in many files at once.
- **Very large functions.** In a `switch` with hundreds of locals every case influences the others (C130, C147). They had to be complete before
  the last registers fitted.
- **State that the compiler carries through a file** (C10, C159, C168). It looked like chance. It went away when the file had all its functions in the
  original order.

**What helped most**
- Whole original files instead of single functions.
- A strict compare that also checks WHAT is called and which data is read. We found several functions that "matched" and called the wrong helper.
- A second, independent reconstruction of a sister build. Where our function was stuck, theirs often had the right form, and the reverse.
  If someone else works on the same program, compare early.
- Rules instead of tries. With the register weights in hand, a stuck function needed two planned changes. Another had resisted 99 spellings, all with
  the same operand order; the order was the answer (C160).
- Looking at relatives (2.1), and writing down each solved case as a quirk.

**What was wasted effort**
- Hundreds of spellings for a function whose file or headers were still incomplete. Park it, finish the file, compile again.
- Changing optimiser switches for single stuck functions: none ever helped. (Whole files are another matter: a few needed `-x`, `-Jg` or `-v -vi`.)
- Trusting "same apart from registers". One such function behaved differently from the target. Judge by the strict compare only.
- Explaining a difference by "alignment" or "a different compiler" without a test. C143 was a forgotten initialiser, and in the end
  we needed no other compiler for any function.
- Trying changes one at a time when three were needed (C167).
- Elaborate checks for small helper scripts. Test the tools whose verdict you rely on, with cases of known result, and leave the rest simple.

## 8. Cutting the rest of the program out of the exe
`tools/relink.py` does this for a program of a few files: you give the address ranges, it cuts out the rest, links and compares. This section
explains what happens and what a large program needs beyond that.

You want to prove your first finished file in a real link, but the other files do not exist yet. The answer is a **delinked object**:
an object file made from the bytes of the exe. Your compiled file, the delinked rest and the original libraries are linked together, and the result must
be the original exe. After that you replace one piece after another by compiled source. `relink.py` was tested on small programs only; our
private tool, which rebuilt a large one, is made for that program. This is what such a tool has to do. All points are from our own work unless marked.

**Do it in this order.** Each step has a clear pass or fail.
1. *The writer.* Read objects of bcc32, write them again from the parsed fields, compare. Then link two objects written from nothing.
2. *A program you made yourself.* Link two small files, cut one out of the exe, link it back. You have the true object, so every difference is an error
   in your tool. Include a virtual class, a static object with a constructor, a string, an uninitialised buffer and an import.
3. *The target as one object:* everything that is not library code. Pass: equal outside the unset bytes (L5) and the order inside `.reloc`.
4. *One object per file,* then swap in your compiled files.

**What goes into the object**
| from the exe | in the object |
|---|---|
| code and data bytes of the range | `_TEXT` and `_DATA`, dword-aligned, with the segment names and attributes that bcc32 writes |
| each entry of `.reloc` inside the range | an absolute fixup. Target inside the object: relative to its own segment. Otherwise: an external name. The addend stays in the data bytes |
| each `call` or `jmp` to code outside the range | a self-relative fixup. These are **not** in `.reloc`; you find them by disassembly |
| uninitialised data | `_BSS`, only a length. It starts right after the last initialised data, not at the end of the section in the file |
| the start-up and exit records at the start of `.data` | `_INIT_` and `_EXIT_` segments of the object whose function they point to. The linker changes the priority of exit records: ours went from 32 to 34 |
| addresses that other objects use | public names |

**What must stay out,** because the linker makes it or a library brings it: the import jumps and the import table (use the import library), the
export table, `.reloc`, the TLS directory, the library modules. Resources come from a `.res` file made from the exe.

**What went wrong for us**
- *A library module too many.* The program had its own `malloc`, `free` and `operator delete`. If the delinked object does not make these names public, the
  linker takes the library's version as well, and everything after it moves. Look for library functions that call into the program's code.
- *A second copy of a communal.* A vtable, type descriptor or inline function in the delinked bytes must be public under its **real mangled name**. If it is
  not, another object that also defines it brings its own copy, and the code moves by the length of that copy. A wrong parameter type in the name is enough.
- *Type descriptors lie in the code segment,* behind the functions. They are data: do not disassemble them.
- *The disassembler stops at data in the code.* Skip one byte and go on. Reading data as code did little harm, because only calls to a known function start
  became fixups.
- *Library modules matched by chance.* Short modules occur in many places. Accept a match only inside the library's own block, and check it by the
  addresses of the names it uses.
- *Fixups sorted by address.* Keep the order of the exe's `.reloc`; the linker writes them in the order it reads them (L4, L4b).
- *Another output name.* The export table contains the file name, so link under the original name, in another folder.
- *A shift that was not there.* Our report showed the uninitialised data shifted by the same number in every failed link. The report
  had a wrong start address. Run every diagnostic on a good link too, once.

**When a link fails,** do not look at the number of different bytes. Compare the addresses in the linker's map with the known ones, in order. The first one that is
off tells you which object is too long or too short, and the length of the shift is the length of the extra piece.

**Without a delinker** you can still check more than bytes. starsiege-decompilation reads each address operand of a function back from the exe
and requires that the same name has the same address in all functions (`PROCESS.md` there). This finds a call to the wrong helper without a link. It does
not find wrong file borders, a wrong link order or a missing object; only the link does.
