#pragma once
#include <cstdint>
#include "sh2_events.hpp"
#include "sh2_poll.hpp"
namespace ares {
struct SH2;
}
namespace mdn {
const char *rom_sha256();
const char *machine_profile();
const char *cartridge_board();
void step_m68k();
void step_sub68k();
void step_z80();
void step_sh2(ares::SH2 &cpu, bool master);
void sh2_tick(ares::SH2 &cpu, std::uint32_t clocks);
void sh2_trace(ares::SH2 &cpu, std::uint16_t opcode);
std::uint32_t sh2_bus_read_byte(ares::SH2 &cpu, std::uint32_t address);
std::uint32_t sh2_bus_read_word(ares::SH2 &cpu, std::uint32_t address);
std::uint32_t sh2_bus_read_long(ares::SH2 &cpu, std::uint32_t address);
void sh2_bus_write_byte(ares::SH2 &cpu, std::uint32_t address, std::uint32_t value);
void sh2_bus_write_word(ares::SH2 &cpu, std::uint32_t address, std::uint32_t value);
void sh2_bus_write_long(ares::SH2 &cpu, std::uint32_t address, std::uint32_t value);
const char *firmware_sha256(unsigned role);
const char *tmss_sha256();  // the console TMSS boot ROM of -tmss profiles, or ""
[[noreturn]] void missing(const char *cpu, std::uint32_t pc);
extern std::uint64_t m68k_retired, sub68k_retired, z80_retired;
extern std::uint64_t shm_retired, shs_retired;
extern bool blocked;
} // namespace mdn
