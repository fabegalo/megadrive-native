// Offline cold-preparation probe for Z80 programs that modify their own RAM, such as the
// common init stub that clears RAM and plants a jump at $0000. Linked only into mdn-codegen.
// Same contract as static_probe.hpp: three lockstep probes with zero/one/random unknowns;
// only bytes all three agree on are known, and the result is an image of guarded candidates.
#include <array>
#include <cstdint>
#include <set>
#include <vector>
#include <component/processor/z80/z80.cpp>

namespace mdn {
namespace {
struct Memory : ares::Z80::Bus {
  unsigned lane = 0;
  std::uint64_t io = 0;
  bool ioRead = false;
  std::array<unsigned char, 8192> mem{}, dirtyMark{};
  std::vector<unsigned> dirty;
  unsigned unknown(std::uint64_t x) const {
    if (lane < 2)
      return lane ? 0xff : 0;
    x = x * 0x9e3779b97f4a7c15ull + 0x632be59bd9b4e019ull;
    return unsigned((x ^ x >> 29) * 0xbf58476d1ce4e5b9ull >> 56);
  }
  auto read(n16 a) -> n8 override {
    if (a < 0x4000)
      return mem[a & 0x1fff];
    ioRead = true;
    return unknown(a + (++io << 16));
  }
  auto write(n16 a, n8 d) -> void override {
    if (a >= 0x4000)
      return;
    unsigned i = a & 0x1fff;
    mem[i] = d;
    if (!dirtyMark[i])
      dirtyMark[i] = 1, dirty.push_back(i);
  }
  auto in(n16 a) -> n8 override { return ioRead = true, unknown(a + (++io << 16)); }
  auto out(n16, n8) -> void override {}
};
struct Probe : ares::Z80 {
  Memory memory;
  Probe() { bus = &memory; }
  auto step(u32) -> void override {}
  auto synchronizing() const -> bool override { return false; }
};
} // namespace

// From each known image, run its reset path; return the images left after Z80 self-writes.
std::set<std::vector<short>> z80SelfWritten(const std::set<std::vector<short>> &images, std::uint64_t &steps) {
  std::set<std::vector<short>> out;
  for (auto &image : images) {
    std::array<Probe, 3> p;
    for (unsigned n = 0; n < 3; ++n) {
      auto &q = p[n];
      q.memory.lane = n;
      for (unsigned i = 0; i < 8192; ++i)
        q.memory.mem[i] = image[i] >= 0 ? (unsigned char)image[i] : q.memory.unknown(i);
      q.power();
      unsigned k = 0;
      for (auto r : {&q.af, &q.bc, &q.de, &q.hl, &q.af_, &q.bc_, &q.de_, &q.hl_, &q.ix, &q.iy})
        r->word = q.memory.unknown(++k) * 0x101;
      q.SP = q.memory.unknown(99) * 0x101;
    }
    auto known = [&](unsigned i) {
      bool same = p[0].memory.mem[i] == p[1].memory.mem[i] && p[0].memory.mem[i] == p[2].memory.mem[i];
      bool written = p[0].memory.dirtyMark[i] && p[1].memory.dirtyMark[i] && p[2].memory.dirtyMark[i];
      return same && (written || image[i] >= 0);
    };
    std::array<unsigned, 32> history{};
    std::uint64_t step = 0, lastIo = 0, lastWrite = 0;
    size_t writes = 0;
    while (step - lastWrite < 200'000 && step < 4'000'000) {
      history[step & 31] = p[0].PC;
      for (auto &q : p)
        q.memory.ioRead = false, q.instruction();
      ++step, ++steps;
      if (p[0].memory.ioRead || p[1].memory.ioRead || p[2].memory.ioRead)
        lastIo = step;
      if (p[0].memory.dirty.size() != writes)
        writes = p[0].memory.dirty.size(), lastWrite = step;
      unsigned a = p[0].PC, b = p[1].PC, c = p[2].PC;
      if (a == b && a == c)
        continue;
      if (!(a == b || a == c || b == c))
        break;
      // A short loop that just read a device (YM busy, 68000 mailbox via bank) exits.
      unsigned other = a != b ? b : c;
      auto recent = [&](unsigned t) {
        for (auto h : history)
          if (h == t)
            return lastIo + 32 >= step;
        return false;
      };
      unsigned exit;
      if (recent(a) && !recent(other))
        exit = other;
      else if (recent(other) && !recent(a))
        exit = a;
      else
        break;
      for (auto &q : p)
        q.PC = exit, q.prefix = ares::Z80::Prefix::hl;
    }
    std::vector<short> result(8192, -1);
    bool changed = false;
    for (unsigned i = 0; i < 8192; ++i)
      if (known(i))
        result[i] = p[0].memory.mem[i], changed |= result[i] != image[i];
    if (changed)
      out.insert(std::move(result));
  }
  return out;
}
} // namespace mdn
