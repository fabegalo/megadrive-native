# Maintainer instructions

Use Ponytail full. Read the affected code and current README before editing.
Use English Conventional Commits and identifiers; communicate in the user's language.
Preserve concurrent changes and original content. Work on main unless instructed otherwise.

## Seven shared logical boundaries

1. Management launcher: import, prepare, configure and start; no invented console UI.
2. Content/catalog: immutable originals, hashes, revisions and device dependencies.
3. Offline AOT preparation and native execution: no runtime opcode decoder or JIT fallback.
4. Compatibility runtime: one canonical state for CPUs, memory, clocks and devices.
5. Original software VDP and future Native/Enhanced: same guest state and effects.
6. Original games/firmware: authentic console boot; original Mega-CD BIOS/CD Player/memory UI.
7. Session supervisor and host adapters: reset, media and shutdown on the same machine.

These are logical boundaries, not seven separate runtimes or mandatory directories.
No per-game ports, hacks, fake success, skipped effects or fabricated compatibility claims.

## Approved architecture

BSD-3-Clause original code; only verified compatible permissive dependencies.
PicoDrive/Genesis Plus GX are technical references, not licensed integration sources.
C++20/CMake; Windows x64 first, Linux x64 and macOS Apple Silicon are goals.
Offline code generation and native compilation; translations have input/revision/tool/ABI identity.
Writable code requires validated native variants; misses stop explicitly and may feed later offline preparation.
One machine process per session; preserve hardware timing, bus transactions, IRQs and DMA.
Native/Enhanced must preserve original logic and effects. No invented BIOS, kernel or dashboard.
New architectural changes (including interpreter/JIT, service replacement or ownership changes)
need a concrete proposal and maintainer approval; do not ask again about approved choices.

## Implementation and evidence

Fix shared components and add focused regressions. Continue through related blockers to real behavior.
Builds and synthetic checks do not establish original boot, audible sound or gameplay.
Report headless output, interactive output, physical input and hardware fidelity separately.
Keep missing hardware/models explicit, including SVP, Mega-CD and 32X.
Pin upstream revisions and verify all build-time adaptations; never silently edit a dependency.
Do not ship ROMs, BIOS, firmware, saves, captured RAM or translations of proprietary code.
Keep originals read-only and caches separate. Validate lengths, hashes and file paths.
No blanket deletion, unsolicited installation, force-push, tags, releases or unrelated changes.
Keep diagnostics bounded (1 GiB / 200 files by default); reuse incremental builds.
Maintain README and docs/architecture.md as authoritative status; avoid per-task reports.
