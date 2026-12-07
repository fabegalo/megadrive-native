<div align="center">

<img src="docs/assets/megadrive-native-banner.webp" alt="megadrive-native — 16-bit code, native future" width="100%" />

# megadrive-native

**16-bit code. Native future.**

[![Experimental](https://img.shields.io/badge/status-experimental-orange)](#current-scope)
[![Windows x64](https://img.shields.io/badge/evidence-Windows%20x64-2b74b8)](#current-scope)
[![BSD-3-Clause](https://img.shields.io/badge/license-BSD--3--Clause-blue)](LICENSE)

[English](README.md) · [Português (Brasil)](README.pt-BR.md) · [Architecture](docs/architecture.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

</div>

> **Experimental research, not general game compatibility.** Golden Axe has been observed running through offline AOT on Windows x64. Mega-CD and 32X are planned, not implemented. No game, BIOS or firmware is distributed.

Static ahead-of-time recompilation and an integrated hardware runtime for the
classic Sega Mega Drive / Genesis family. Original code: BSD-3-Clause.
**Experimental native execution: Golden Axe boots and renders its original game.
This is not a general compatibility or full-fidelity certification.**

A C++20/CMake native machine runs offline-translated original cartridge code with
one shared hardware state. The management CLI imports and prepares content; it
does not imitate a console dashboard. No proprietary game, BIOS, firmware,
generated translation or captured RAM is distributed.

## Current scope

The first exposed profile is a base NTSC-U non-TMSS cartridge machine on Windows
x64. Software VDP, FM/PSG, buses, controllers and timing use pinned ISC-licensed
[ares](https://github.com/ares-emulator/ares) hardware. The 68000 and Z80 session
hooks use prepared native operations. A missing translation stops explicitly;
there is no instruction-interpreter or JIT fallback for these CPUs.

Validation on Windows x64 with the user's **Golden Axe (World) (Rev A)**,
SHA-256 e9f5340ecf8151253eb6fcda136c4d4d8940e373340ce2eeb2bf24f9f6c1004d:

- 600 headless frames completed without an AOT miss: 6,844,428 native 68000
  instructions, 3,297,455 native Z80 instructions and 479,730 stereo PCM frames.
- The original title/menu and first-stage graphics were observed in the native window.
  The maintainer confirmed keyboard controls and audible sound working.
- A bounded interactive session completed 7,200 frames in about 120 seconds,
  with 84,797,404 native 68000 and 42,442,338 native Z80 instructions; normal exit 0.
- Startup required three observed Z80 RAM images and one observed 68000 RAM image,
  all prepared offline after explicit stops. No title-specific code or function
  addresses are embedded in the project.

A full campaign, other commercial titles, physical XInput pads and physical-hardware
pixel/audio/timing conformance are not certified. SRAM/EEPROM persistence, native
banked-code preparation and additional board/region profiles remain implementation
gaps. Compilation alone does not
establish those properties. Linux x64 and macOS Apple Silicon are goals;
interactive adapters for them are not implemented.

## Build and use

Requirements: Git, CMake 3.24+, Clang with C++20 support, Python 3.10+ for preparation,
and the Windows SDK/MSVC libraries on Windows. Use an x64 C++ developer shell with
Clang, CMake and Ninja on PATH. This project does not install tools automatically.

~~~powershell
git clone --recurse-submodules https://github.com/fabegalo/megadrive-native.git
cd megadrive-native
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl
cmake --build build --target mdn-codegen --parallel 4
ctest --test-dir build --output-on-failure
python scripts/megadrive.py import "content/roms/mega-drive/your-game.md"
python scripts/megadrive.py play "content/roms/mega-drive/your-game.md"
~~~

Place your own raw .md, .gen or .bin base cartridge dumps in
**content/roms/mega-drive/**, creating that directory after cloning.
Keep 32X cartridges in **content/roms/32x/**, CD images in
**content/discs/mega-cd/<disc name>/** with their CUE and all referenced tracks
together, and BIOS files in **content/bios/mega-cd/** grouped by region or model.
These storage folders do not imply support for the corresponding hardware.
The initial importer accepts even-sized 512-byte to
4-MiB raw images with a SEGA header. Archives, SMD, discs and expansion cartridge
hardware are not currently exposed. Originals are read-only; catalog and AOT
outputs are stored under ignored .local/ directories.

Use prepare to compile without starting, or play/run with --headless --frames 600
for a bounded run without host devices. Omitting --frames in interactive mode
runs until the window closes or Escape is pressed. Keyboard: arrows, Z/X/C =
A/B/C, Enter = Start. XInput controller 1 is supported by the Windows adapter;
physical-device behavior requires separate validation.

An AOT_MISS returns exit code 3. A stopped base 68000/Z80 RAM image is stored in
.local/discovery/<ROM SHA-256>/ and can feed a later offline preparation.
Rerun preparation and then launch again; the running
session never invokes a compiler to cover a missing instruction. last-frame.ppm
is a local diagnostic frame. last-audio.wav contains at most the first ten
seconds of generated 48 kHz stereo PCM; session-result.json records actual
retirement/output counters. These diagnostics are not distributed content.
Unknown banks, unprepared variants and unsupported hardware remain explicit
blockers; repeated preparation does not guarantee their resolution.

For an end-to-end regression after preparation (using your own matching ROM):

~~~powershell
python tests/native_smoke.py build/mdn-machine.exe "content/roms/mega-drive/your-game.md"
~~~

It checks actual native retirement, frames and PCM, rejects a changed ROM and
verifies that the original stayed intact. Its disposable files are bounded and
removed from .local/validation/. It does not establish hardware fidelity.

## Architecture, expansion and licensing

The [architecture](docs/architecture.md) preserves the seven logical boundaries
of x360-native, ps2-native, ps3-native and xone-native. [AGENTS.md](AGENTS.md) defines
maintenance rules; [deps.lock.json](deps.lock.json) fixes the hardware revision.

SVP, Mega-CD, 32X, CD+32X, regional/model revisions, portable/integrated variants
and Mega-Tech/Mega Play are planned and unqualified. Original Mega-CD BIOS/CD
Player/memory management must execute original code against the same machine
state. No invented firmware, dashboard or hardware is part of the design.

[Third-party notices](THIRD_PARTY_NOTICES.md) retain dependency terms. PicoDrive,
Genesis Plus GX and noncommercial parts of segagenesisrecomp are research
references only; none of their restricted source is integrated. Musashi is a
CPU reference, not the executor. No affiliation with Sega or related companies.
