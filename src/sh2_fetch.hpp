#pragma once
namespace mdn {
// The hint chooses a way; instruction bytes and LRU always remain canonical.
inline bool try_native_fetch(ares::SH2 &c, unsigned pc, unsigned &word) {
  auto &cache = c.cache;
  if (!cache.enable || pc >> 29 != 0 || (pc & 1) || cache.nativeFetchKey != pc >> 4 ||
      cache.tags[cache.nativeFetchIndex] != (pc >> 10 & 0x7ffff))
    return false;
  unsigned index = cache.nativeFetchIndex, entry = index & 63;
  cache.lrus[entry] = cache.lruUpdate[index >> 6][cache.lrus[entry]];
  auto &line = cache.lines[index];
  word = unsigned(line.bytes[pc & 15]) << 8 | unsigned(line.bytes[(pc & 15) + 1]);
  return true;
}
inline void remember_native_fetch(ares::SH2 &c, unsigned pc) {
  c.cache.nativeFetchKey = 0xffffffff;
  if (!c.cache.enable || pc >> 29 != 0 || (pc & 1))
    return;
  unsigned entry = pc >> 4 & 63, tag = pc >> 10 & 0x7ffff;
  for (int way = 3; way >= 0; --way)
    if (c.cache.tags[unsigned(way) * 64 + entry] == tag) {
      c.cache.nativeFetchKey = pc >> 4;
      c.cache.nativeFetchIndex = unsigned(way) * 64 + entry;
      return;
    }
}
} // namespace mdn
