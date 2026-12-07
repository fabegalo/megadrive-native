#pragma once
#include <cstdint>
namespace ares {
struct SH2;
}
namespace mdn {
bool run_sh2_block(ares::SH2 &, bool master);
extern bool poll_enabled;
extern std::uint64_t poll_iterations;
extern std::uint64_t cached_poll_instructions;
} // namespace mdn
