# Matching with Claude

Claude Code can read assembly, write the C++, run the compiler and compare. It is fast and never bored. It is also able to
report a success that is not one. So the rule for this route is: **the tools decide, not the report.** Read
[GUIDE_BY_HAND.md](GUIDE_BY_HAND.md) and do the example yourself first.

## Set up
1. Do steps 1 to 6 of the guide, by yourself or with the `identify-toolchain` skill. Do not match anything before the switches are proven.
2. Make a project folder. Copy the kit into it as `kit/`, and then the contents of `kit/claude/` to the top:
   ```sh
   cp -r kit/claude/. .
   ```
3. Fill in the places marked `<...>` in `CLAUDE.md`, and make `STATUS.md` with three headings: Done, Now, Next.
4. Start `claude` in that folder and ask for one small thing: "Match the function at 0x4011b8, 32 bytes."

Keep the exe, the compiler and listings out of any public repository.

## What cost us most
- **Guessing before looking.** A wrong guess gets built upon. Have Claude search the quirk list, the matched code and public
  sources first, and say in a comment where a name or type came from.
- **Accepting "almost".** A 100% in a lenient compare once passed as exact and broke several links. Only the strict compare counts, and
  above it only the link.
- **No stop rule.** The last 2% of one function can cost more than ten new functions. Two rounds without progress on the first
  difference: record and move on.
- **Long conversations.** Each request sends the whole conversation again, so a long one costs more per step. Start fresh after each
  finished job; `STATUS.md` is the memory. Keep it to one page.
- **Reading big files whole.** A full listing fills the memory with useless lines. Read one function at a time, and send long output to a
  file and show only its end.
- **The builder checking itself.** Let a second, fresh agent (or you) run the compare again, with only the file and the address and
  without the first one's conclusion.

## What Claude should look up, and when
| Claude sees | it reads |
|---|---|
| any first difference | the table "Find it by symptom" at the top of `BORLAND_CODEGEN_QUIRKS.md`, then only the entries named there |
| only registers or stack slots differ | `REGISTERS.md`: count the weights, then plan one change |
| a loop pointer, a sum, a constant, a second load, two swapped instructions | `WHAT_SHOWS.md`, before trying spellings that give the same code |

## What another project learned with many agents
From [starsiege-decompilation](https://github.com/leechristensen/starsiege-decompilation) (`AGENTS.md`, `PROCESS.md`, `lessons/`), in our words. It fits what we saw.
- **"Only registers are left" is a guess, not a result.** They gave eight such functions to a second worker, and five had another cause in the source. A fresh
  look with a new idea pays; the same search again does not.
- **Write lessons by what you see.** Each entry starts with the instructions in the diff, then the cause, then the spelling that cured it. Then the next
  agent can find it with `grep`. Add one only after a function matched, and search first: it may be there already.
- **Search the lessons at every new difference,** not only at the start.
- **Leave a note at an open function:** the first difference, what was tried, what is suspected. The next agent starts there.
- **Try variants on a copy** and compare them side by side. Do not edit the file, compile, and edit it back.
- **After each merge, check all matched functions again.** One that stops matching blocks the merge. Keep the list by address, not by name; then
  renaming is free.
- **If only a twisted form matches, something is not understood yet.** Leave the function open with a note.

## Giving a job to a sub-agent
A sub-agent knows only what you write. A good brief has:
1. **One** result ("`shapes.cpp`: these five functions, addresses and sizes").
2. The exact commands and switches.
3. The files it may change; two agents never share a file.
4. What has been tried already.
5. When to stop: after two rounds per function, or about 50 steps in total.
6. What to report: per function the tool's own first line, the first remaining difference, and what was tried.

Independent files can run at the same time. Files that share a header go one after the other.

## More skills
[Game Decompilation Skill For Claude](https://github.com/lemiur/Game-Decompilation-Skill-For-Claude) by lemiur (CC BY 4.0) is a larger set of
skills for matching any game. It is not about Borland. We have read parts of it but not worked with it. Its best rule is one to keep here too: a function
counts only when a programmer of that time could have written it that way. Bytes that agree through a trick show that
something is not understood yet. Do not run both sets side by side without reading them: where they differ, choose one.
