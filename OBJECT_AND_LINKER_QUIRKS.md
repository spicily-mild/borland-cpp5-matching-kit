# Borland C++ 5.02 objects and ILINK32: quirks seen while matching

Companion of BORLAND_CODEGEN_QUIRKS.md (same id scheme, same evidence tags, and: `measured` = shown on our test links or the full
relink of the target; `[open]` = not explained). Linker: ILINK32 of Borland C++ 5.02. TLINK32 was not used for these
observations; see TOOLCHAIN_IDENTIFICATION.md for what we measured about TLINK32.

## 1. What an object contains (bcc32 5.02 OMF)
| id | behaviour | ev. |
|---|---|---|
| O1 | Inline functions, template members, vtables and type descriptors are communals (`COMDEF 0xB0` virtual segments, LEDATA segment index 0x4000+n), one per name, in the object's own order. From bcc32 5.3 on ALL functions that are not `static` are stored so (`TOOLCHAIN_IDENTIFICATION.md`, section 5). | all objects |
| O2 | A vtable communal is `[type descriptor ptr][0][0][slots...]`: outside its fixups all zero, so it cannot be located in the exe by bytes alone (use RTTI). | measured |
| O3 | **`_DATA` that nothing references does not reach the exe.** The literal of a default argument in a header's inline function goes into the `_DATA` of an object that includes the header, used or not. ILINK32 leaves such a segment out when no fixup points into it. So your object can hold data that the target lacks, and both are right. In our big relink the segment stayed in, and we stripped it before linking; we do not know what kept it there. | [probe] 2026-12-21: three small objects (a header default argument in two forms, a static array), all left out by ILINK32 of 5.02, and kept when referenced; also reported by [starsiege-decompilation](https://github.com/leechristensen/starsiege-decompilation) |
| O3b | Same in a tail part: header literals at the start of its `_DATA`, which the target has once at the original file's first literal. Modelled the same way. | measured |
| O4 | Template functions come out in the order their class template is FIRST INSTANTIATED (a typedef, a pointer member, a `sizeof` counts), not the order of first call. Communals in another order = an earlier mention of the type in a header. | [probe] |
| O5 | **When does an object contain the members of a class template?** All or none, inline members too. All: when the object builds one (a local, a global, a member of a class whose constructor is here), or when it only NAMES the type (a reference parameter, a pointer member). None: when something needs the complete type but nothing builds one (a member call, an `extern A<T> x;`); then the members are external names. So removing one innocent `size()` call can add functions to your object. Found by starsiege-decompilation (`reference/BORLAND.md` section 10). | [probe] with `-Jg`: five cases, all as they say |
| O6 | A destructor that you write, even an empty `~X() {}`, stores the vtable pointer before it calls the base destructor. The one the compiler makes does not. A missing or extra store tells you which it was. Found by the same project (section 9). | [probe] |
| O7 | Where a static lies: with a start value, also `= 0`, in `_DATA`; without one in `_BSS`. If the target has the variable in the other section, add or remove `= 0`. | [probe]; also theirs |
| O8 | The strings of a file lie in the order of its text, not in the order they are used. A string that is off by a few bytes = a literal before it has another length. | theirs; [probe] for ten literals |

Also: an object's `_DATA` is variables, then the literal pool in function order, then strings of template communals; it starts
dword-aligned and is padded to a dword (see MATCHING_METHOD.md, partial files).

## 2. Linking (ILINK32 of 5.02; linker version 2.25 in the PE header)
| id | behaviour | ev. |
|---|---|---|
| L1 | Objects are laid out in link order in every segment class; a file's code position fixes its data and BSS position. | full relink |
| L2 | A communal is laid out with the FIRST object in link order that defines it, right after that object's code (functions) or data (vtables), dword-aligned. A wrong first definer grows one file and shifts everything after it. | full relink |
| L3 | An object nothing references is left out SILENTLY and everything after it moves. (We add keep references.) | measured; [probe] |
| L4 | Fixups are processed in object order, which sets the order of `.reloc` entries. | measured |
| L4b | The order of `.reloc` entries inside one page is not by address. For each segment, fixups to the same target form a group; groups come in the order of each group's LAST fixup, and inside a group the object's order holds. A page's list is kept in blocks of 64, newest block first: a page with 64k + r entries starts with its last r. So a different order tells you that the original object named its targets differently (for example its own segment instead of a symbol). | found by [starsiege-decompilation](https://github.com/leechristensen/starsiege-decompilation) (`reference/LINK.md`), who report that it predicts their whole table. **Confirmed by us** on our own link: the rule gives the exact order of all 657 pages that could be compared (73,000 entries in the whole table) |
| L5 | Uninitialised output bytes (section-header reloc/linenumber fields, import descriptor timestamps, pad bytes after odd names, resource-dir timestamps, thunk padding, gaps a library module leaves) and a garbage timestamp: compare with a mask, never by hash. | measured |
| L6 | On the command line the object right after `c0w32.obj+` is dropped: always use a response file. Very long total object names misorder objects: keep names short. The export directory stores the output file name: relink under the same name. | measured |
| L7 | An `EXTDEF` between `COMDEF` records crashes ILINK32. | measured |
| L8 | A record of 32,768 bytes or more stops ILINK32 with `Error processing module X.OBJ` and nothing else. A tool that writes objects should split long lists of names (EXTDEF, PUBDEF) into records of about 1,000 bytes. | measured |
| L9 | Every object's `_DATA` contribution starts on a dword even when its SEGDEF asks for byte alignment; the gap is filled with 0x90, where the target has 0 (except after its assembler modules, which have 0x90 there too). LEDATA records of a segment must come in offset order. | measured |
| L10 | In a very big object (about 1,760 external names and 680 communals) ILINK32 silently left out the DATA of one or two communals and gave their names the address of the next one. Which ones depended only on the number of external names; adding unused names moved or cured it. Check that every communal of a big object is really in the exe. | measured, one object |
| L11 | **ILINK32 can link an old object without a word.** It is an incremental linker and keeps state files beside the exe (`.ilc`, `.ild`, `.ilf`, `.ils`). When an object is compiled again and linked within a moment of the last link, the exe still holds the old code; the same link a few seconds later is right. It looks as if your correction had no effect. Delete the state files before every link (`tools/relink.py` does). | measured: 3 of 3 immediate links stale, right after a pause of 5 seconds |

### Layout of the whole exe
Found by [starsiege-decompilation](https://github.com/leechristensen/starsiege-decompilation) (`reference/BORLAND.md` section 4 and `reference/LINK.md` there), in our words. **Not re-tested by us one by one**, but
our own full link of another build of the same program agrees with a normal run of these rules.

- Sections come in the order `.text`, `.data`, `.tls`, `.rdata`, `.idata`, `.edata`, `.rsrc`, `.reloc`. Uninitialised data is the end of `.data`.
- In `.text`: the startup object, your objects in link order, then library members in the order they were needed, then the import jumps. One object
  gives its own code first, then the inline functions and template members it keeps (L2).
- The gap between two objects in `.text` is filled with `0x90`.
- `.data` starts with a list of start-up and exit records: one for each object that has global constructors or destructors. A missing global
  object therefore moves ALL data.
- The import jumps are grouped by DLL. The order of the DLLs follows the libraries on the link line.
- Resources are sorted by the linker, so the order of `.res` files does not matter (icons with the same number are renumbered).
- They report that ILINK32 orders objects by the length of their file names and use names of one fixed length. We saw misordering only with a
  very long list of names (L6). In a test with five objects and names of 5 to 22 characters the given order was kept [probe]. Names of equal,
  short length are the safe choice.

### Reading `.reloc` as evidence
Because of L4b the relocation list says something about the original objects. In our link one page had the right entries in the wrong
order. Cause: a virtual function that we had written outside the class was `inline` in the original. The code bytes were the same, but as an inline
it is a communal, so the vtable's fixup names it differently. Writing it as `inline` corrected the page. [measured, 3 classes]

## 3. Toolchain history
T1: the RTL banner string identifies the release (TOOLCHAIN_IDENTIFICATION.md). Builds of one product made months apart can
come from different releases (a pre-release build of the same product, 1998 banner, is bcc32 5.3; the target, 1996
banner, is 5.2): compare against the right one.
