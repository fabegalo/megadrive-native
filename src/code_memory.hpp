#pragma once

namespace mdn {
inline constexpr unsigned unmappedCode = ~0u;

inline unsigned m32xCartridgeCode(unsigned pc, bool enabled, bool romVisible, unsigned bank) {
  if (pc & 1)
    return unmappedCode;
  if (pc < 0x400000)
    return !enabled || romVisible ? pc : unmappedCode;
  if (enabled && !romVisible && pc >= 0x880000 && pc < 0x900000)
    return pc & 0x7ffff;
  if (enabled && !romVisible && pc >= 0x900000 && pc < 0xa00000)
    return (bank & 3) * 0x100000 + (pc & 0xfffff);
  return unmappedCode;
}

// Physical byte offsets follow the pinned provider's md/mcd bus address wiring.
inline unsigned mainWordCode(unsigned pc, unsigned mode, unsigned owner, unsigned bank) {
  if ((pc & 1) || pc < 0x200000 || pc >= 0x400000)
    return unmappedCode;
  unsigned address = pc & ~0x1c0000u;
  if (!mode)
    return owner ? unmappedCode : (address & 0x3ffff);
  // Cell-mapped execution needs its own preparation; ordinary data reads stay in the device.
  if (address >= 0x220000)
    return unmappedCode;
  return ((address & 0x1fffe) | (bank & 1)) * 2;
}

inline unsigned subWordCode(unsigned pc, unsigned mode, unsigned owner, unsigned bank) {
  if (pc & 1)
    return unmappedCode;
  if (!mode && pc >= 0x080000 && pc < 0x0c0000)
    return owner ? (pc & 0x3ffff) : unmappedCode;
  if (mode && pc >= 0x0c0000 && pc < 0x0e0000)
    return ((pc & 0x1fffe) | !(bank & 1)) * 2;
  // Dot-mapped execution is not exposed as a linear instruction image.
  return unmappedCode;
}
} // namespace mdn
