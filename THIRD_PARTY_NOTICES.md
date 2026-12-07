# Third-party notices

Original megadrive-native code is BSD-3-Clause (LICENSE). Third-party source
keeps its original copyright and license. The pinned dependency and build-local
adaptations are recorded in deps.lock.json and build/adapted/adaptation.json.

| Component | License | Included role |
| --- | --- | --- |
| ares, Near et al / ares team | ISC | Mega Drive-family hardware, buses, timing, nodes and CPU semantic helpers |
| nall, supplied with ares | ISC / original per-file notices | Provider support library |
| libco, supplied with ares | ISC / original per-file notices | Cooperative hardware scheduler |
| qon and qoi2, Roger Sanders; QOI by Dominic Szablewski | MIT | Provider image helper dependency |
| SLJIT, Zoltan Herczeg | BSD-2-Clause | Provider type/link dependency; SH-2 JIT is disabled, including the cartridge-32X AOT profile |
| xxHash, Yann Collet | BSD-2-Clause | Provider support dependency |

Complete aggregate notices accompany the source in external/ares/LICENSE.
Per-file notices in the fixed submodule remain applicable. A binary package must
include all applicable texts; no redistributable binary package is produced yet.

The original 68000, Z80 and SH-2 opcode executors are excluded from the machine's
execution path. Static translations use their ISC-licensed instruction semantics,
with the same canonical registers, prefetch and bus/device callbacks.

Technical references only, not integrated source: notaz/picodrive,
ekeeke/Genesis-Plus-GX, libretro/Genesis-Plus-GX,
mstan/segagenesisrecomp, sp00nznet/genrecomp and kstenerud/Musashi.
The SH-2 performance investigation also consulted callumjenkins/saturn-recomp
(MIT), the Hitachi SH7604 hardware manual and PicoDrive issue 171; none was
copied or added as a dependency.
The MIT name on a repository does not override a restricted dependency or file.
No PolyForm Noncommercial, old MAME noncommercial or Genesis Plus GX code is
incorporated by megadrive-native.

Generated translations and stopped RAM images derive from the user's content;
the project license grants no rights to distribute those originals or derivatives.

## Desktop launcher

The optional launcher in launcher/ uses Qt 6 (Core, Gui, Qml, Quick, Quick
Controls and Svg), The Qt Company and contributors, under the LGPL-3.0. It links
Qt dynamically and is not built when Qt is absent; Qt is not vendored or fetched.
A binary package that ships the Qt libraries must include their license texts and
allow them to be replaced. The launcher's own code and artwork are BSD-3-Clause.
