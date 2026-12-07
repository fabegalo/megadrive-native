// Keep SH-2 device callbacks and prepared native operations visible to one optimizer.
#include "aot.hpp"
#include <md/md.hpp>
#include "sh2_fetch.hpp"
namespace mdn {
using DeviceSH2 = ares::MegaDrive::M32X::SH7604;
[[gnu::always_inline]] unsigned fetch_sh2_word(ares::SH2 &c, unsigned pc) {
  unsigned word;
  if (poll_enabled && try_native_fetch(c, pc, word))
    return word;
  word = c.readWord(pc);
  if (poll_enabled)
    remember_native_fetch(c, pc);
  return word;
}
[[gnu::always_inline]] void sh2_tick(ares::SH2 &c, std::uint32_t n) {
  static_cast<DeviceSH2 &>(c).DeviceSH2::step(n);
}
[[gnu::always_inline]] void sh2_trace(ares::SH2 &c, std::uint16_t op) {
  static_cast<DeviceSH2 &>(c).DeviceSH2::instructionPrologue(op);
}
[[gnu::always_inline]] std::uint32_t sh2_bus_read_byte(ares::SH2 &c, std::uint32_t a) {
  return static_cast<DeviceSH2 &>(c).DeviceSH2::busReadByte(a);
}
[[gnu::always_inline]] std::uint32_t sh2_bus_read_word(ares::SH2 &c, std::uint32_t a) {
  return static_cast<DeviceSH2 &>(c).DeviceSH2::busReadWord(a);
}
[[gnu::always_inline]] std::uint32_t sh2_bus_read_long(ares::SH2 &c, std::uint32_t a) {
  return static_cast<DeviceSH2 &>(c).DeviceSH2::busReadLong(a);
}
[[gnu::always_inline]] void sh2_bus_write_byte(ares::SH2 &c, std::uint32_t a, std::uint32_t v) {
  static_cast<DeviceSH2 &>(c).DeviceSH2::busWriteByte(a, v);
}
[[gnu::always_inline]] void sh2_bus_write_word(ares::SH2 &c, std::uint32_t a, std::uint32_t v) {
  static_cast<DeviceSH2 &>(c).DeviceSH2::busWriteWord(a, v);
}
[[gnu::always_inline]] void sh2_bus_write_long(ares::SH2 &c, std::uint32_t a, std::uint32_t v) {
  static_cast<DeviceSH2 &>(c).DeviceSH2::busWriteLong(a, v);
}
} // namespace mdn
#define MDN_SH2_DEVICE_BLOCKS
#include "adapted/m32x.cpp"
#include "guest/sh2-ops.cpp"
#include "sh2_poll.cpp"
#include "guest/sh2.cpp"
