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

## Giving a job to a sub-agent
A sub-agent knows only what you write. A good brief has:
1. **One** result ("`shapes.cpp`: these five functions, addresses and sizes").
2. The exact commands and switches.
3. The files it may change; two agents never share a file.
4. What has been tried already.
5. When to stop: after two rounds per function, or about 50 steps in total.
6. What to report: per function the tool's own first line, the first remaining difference, and what was tried.

Independent files can run at the same time. Files that share a header go one after the other.
