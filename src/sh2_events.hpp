#pragma once
#include <cstdint>
namespace mdn {
// PWM/CMD/HINT/VINT are maskable; VRES retains the provider's nonmaskable path.
inline constexpr unsigned char sh2_irq_eligibility[16] = {31, 31, 31, 31, 31, 31, 30, 30,
                                                          28, 28, 24, 24, 16, 16, 16, 16};
inline constexpr bool sh2_irq_eligible(unsigned pending, unsigned mask) {
  return (pending & sh2_irq_eligibility[mask & 15]) != 0;
}
template <unsigned Bytes, bool Swap> constexpr std::uint32_t sh2_poll_value(std::uint32_t raw) {
  static_assert(Bytes == 1 || Bytes == 2 || Bytes == 4);
  std::uint32_t value = Bytes == 1   ? std::uint32_t(std::int32_t(std::int8_t(raw)))
                        : Bytes == 2 ? std::uint32_t(std::int32_t(std::int16_t(raw)))
                                     : raw;
  if constexpr (Swap)
    value = (value & 0xffff0000) | ((value & 255) << 8) | ((value >> 8) & 255);
  return value;
}
} // namespace mdn
