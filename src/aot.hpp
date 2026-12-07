#pragma once
#include <cstdint>
namespace mdn {
const char *rom_sha256();
const char *machine_profile();
void step_m68k();
void step_sub68k();
void step_z80();
[[noreturn]] void missing(const char *cpu, std::uint32_t pc);
extern std::uint64_t m68k_retired, sub68k_retired, z80_retired;
extern bool blocked;
} // namespace mdn
