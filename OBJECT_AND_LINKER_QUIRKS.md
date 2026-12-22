# Borland C++ 5.02 objects and ILINK32: quirks seen while matching

Companion of BORLAND_CODEGEN_QUIRKS.md (same ids, same evidence tags: `measured` = shown on our test links or the full
relink of the target; `[open]` = not explained). Linker: ILINK32 of Borland C++ 5.02. TLINK32 was not used for these
observations; see TOOLCHAIN_IDENTIFICATION.md for what we measured about TLINK32.

## 1. What an object contains (bcc32 5.02 OMF)
| id | behaviour | ev. |
|---|---|---|
| O1 | Inline functions, template members, vtables and type descriptors are communals (`COMDEF 0xB0` virtual segments, LEDATA segment index 0x4000+n), one per name, in the object's own order. | all objects |
| O2 | A vtable communal is `[type descriptor ptr][0][0][slots...]`: outside its fixups all zero, so it cannot be located in the exe by bytes alone (use RTTI). | measured |
| O3 | **Unreferenced `_DATA` absent in the target**: literals of default arguments in header inlines go into every including object's `_DATA`. In the target an object whose `_DATA` nothing references has no `_DATA`; our 5.02 + ILINK32 keep it. Ruled out: PCH, multi-file compiles, `-d`/`-d-`, include path. Open; modelled by stripping the segment before linking. | [open] 15 files |
| O3b | Same in a tail part: header literals at the start of its `_DATA`, which the target has once at the original file's first literal. Modelled the same way. | measured |
| O4 | Template functions come out in the order their class template is FIRST INSTANTIATED (a typedef, a pointer member, a `sizeof` counts), not the order of first call. Communals in another order = an earlier mention of the type in a header. | [probe] |

Also: an object's `_DATA` is variables, then the literal pool in function order, then strings of template communals; it starts
dword-aligned and is padded to a dword (see MATCHING_METHOD.md, partial files).

## 2. Linking (ILINK32 of 5.02; linker version 2.25 in the PE header)
| id | behaviour | ev. |
|---|---|---|
| L1 | Objects are laid out in link order in every segment class; a file's code position fixes its data and BSS position. | full relink |
| L2 | A communal is laid out with the FIRST object in link order that defines it, right after that object's code (functions) or data (vtables), dword-aligned. A wrong first definer grows one file and shifts everything after it. | full relink |
| L3 | An object nothing references is left out SILENTLY and everything after it moves. (We add keep references.) | measured |
| L4 | Fixups are processed in object order, which sets the order of `.reloc` entries. | measured |
| L4b | The order of `.reloc` entries inside one page is not by address. For each segment, fixups to the same target form a group; groups come in the order of each group's LAST fixup, and inside a group the object's order holds. A page's list is kept in blocks of 64, newest block first: a page with 64k + r entries starts with its last r. So a different order tells you that the original object named its targets differently (for example its own segment instead of a symbol). | found by [starsiege-decompilation](https://github.com/leechristensen/starsiege-decompilation) (`reference/LINK.md`), who report that it predicts their whole table; not re-tested for this kit |
| L5 | Uninitialised output bytes (section-header reloc/linenumber fields, import descriptor timestamps, pad bytes after odd names, resource-dir timestamps, thunk padding, gaps a library module leaves) and a garbage timestamp: compare with a mask, never by hash. | measured |
| L6 | On the command line the object right after `c0w32.obj+` is dropped: always use a response file. Very long total object names misorder objects: keep names short. The export directory stores the output file name: relink under the same name. | measured |
| L7 | An `EXTDEF` between `COMDEF` records crashes ILINK32. | measured |
| L8 | A record of 32,768 bytes or more stops ILINK32 with `Error processing module X.OBJ` and nothing else. | measured |
| L9 | Every object's `_DATA` contribution starts on a dword even when its SEGDEF asks for byte alignment; the gap is filled with 0x90, where the target has 0 (except after its assembler modules, which have 0x90 there too). LEDATA records of a segment must come in offset order. | measured |

## 3. Toolchain history
T1: the RTL banner string identifies the release (TOOLCHAIN_IDENTIFICATION.md). Builds of one product made months apart can
come from different releases (a pre-release build of the same product, 1998 banner, is bcc32 5.3; the target, 1996
banner, is 5.2): compare against the right one.
