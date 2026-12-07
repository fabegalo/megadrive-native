#include <array>
#include <fstream>
#include <stdexcept>
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <cassert>
#include "aot.hpp"
#include <md/md.hpp>
#include "sh2_fetch.hpp"
#undef register
void mdnsh2_25088(ares::SH2 &); // MOV.B @R0,R2
void mdnsh2_25089(ares::SH2 &); // MOV.W @R0,R2
void mdnsh2_25090(ares::SH2 &); // MOV.L @R0,R2
void mdnsh2_25128(ares::SH2 &); // SWAP.B R2,R2
unsigned fixture_fetch(ares::SH2 &, unsigned);
void fixture_address(ares::SH2 &, unsigned, unsigned);
void fixture_data(ares::SH2 &, unsigned, unsigned);
void fixture_purge(ares::SH2 &, unsigned);
namespace mdn {
void run_prepared_sh2(ares::SH2 &, bool, unsigned, unsigned);
bool poll_enabled = false;
std::uint64_t poll_iterations = 0;
std::uint64_t cached_poll_instructions = 0;
bool run_sh2_block(ares::SH2 &, bool) { return false; }
std::uint64_t shm_retired = 0, shs_retired = 0;
[[noreturn]] void missing(const char *, std::uint32_t) { throw std::runtime_error("AOT miss"); }
void sh2_tick(ares::SH2 &c, std::uint32_t n) { c.step(n); }
void sh2_trace(ares::SH2 &c, std::uint16_t op) { c.instructionPrologue(op); }
std::uint32_t sh2_bus_read_byte(ares::SH2 &c, std::uint32_t a) { return c.busReadByte(a); }
std::uint32_t sh2_bus_read_word(ares::SH2 &c, std::uint32_t a) { return c.busReadWord(a); }
std::uint32_t sh2_bus_read_long(ares::SH2 &c, std::uint32_t a) { return c.busReadLong(a); }
void sh2_bus_write_byte(ares::SH2 &c, std::uint32_t a, std::uint32_t v) { c.busWriteByte(a, v); }
void sh2_bus_write_word(ares::SH2 &c, std::uint32_t a, std::uint32_t v) { c.busWriteWord(a, v); }
void sh2_bus_write_long(ares::SH2 &c, std::uint32_t a, std::uint32_t v) { c.busWriteLong(a, v); }
} // namespace mdn
struct TestCPU : ares::SH2 {
  std::array<unsigned char, 2048> boot{};
  std::array<unsigned char, 65536> ram{};
  unsigned clocks = 0, fetches = 0;
  TestCPU() {
    std::ifstream f(SH2_TEST_BOOT, std::ios::binary);
    assert(f.read((char *)boot.data(), boot.size()));
    power(false);
  }
  void instructionPrologue(u16) override { ++fetches; }
  void step(u32 n) override { clocks += n; }
  auto byte(unsigned a) -> unsigned char & { return a < boot.size() ? boot[a] : ram[a & 65535]; }
  u32 busReadByte(u32 a) override { return byte(a); }
  u32 busReadWord(u32 a) override { return byte(a) << 8 | byte(a + 1); }
  u32 busReadLong(u32 a) override { return busReadWord(a) << 16 | busReadWord(a + 2); }
  void busWriteByte(u32 a, u32 v) override { byte(a) = v; }
  void busWriteWord(u32 a, u32 v) override {
    byte(a) = v >> 8;
    byte(a + 1) = v;
  }
  void busWriteLong(u32 a, u32 v) override {
    busWriteWord(a, v >> 16);
    busWriteWord(a + 2, v);
  }
};
int main() {
  static_assert(!ares::SH2::Accuracy::Recompiler);
  {
    TestCPU reference, optimized;
    constexpr unsigned pc = 0x20, entry = pc >> 4;
    for (auto *c : {&reference, &optimized}) {
      c->cache.enable = 1;
      fixture_purge(*c, pc);
      c->cache.lrus[entry] = 0x38; // force initial allocation in way zero
      assert(fixture_fetch(*c, pc) == 0xe001);
    }
    mdn::remember_native_fetch(optimized, pc);
    assert(optimized.cache.nativeFetchIndex == entry);
    auto compare = [&] {
      unsigned word = 0;
      assert(mdn::try_native_fetch(optimized, pc, word));
      assert(word == fixture_fetch(reference, pc));
      assert(optimized.clocks == reference.clocks);
      for (unsigned i = 0; i < 64; ++i)
        assert(optimized.cache.lrus[i] == reference.cache.lrus[i]);
      for (unsigned i = 0; i < 256; ++i)
        assert(optimized.cache.tags[i] == reference.cache.tags[i]);
    };
    compare();
    for (auto *c : {&reference, &optimized})
      fixture_data(*c, entry * 16, 0xe009);
    compare(); // cache data-array writes must be observed without refreshing SDRAM
    for (auto *c : {&reference, &optimized}) {
      fixture_data(*c, (3 * 64 + entry) * 16, 0xe004);
      c->cache.waySelect = 3;
      fixture_address(*c, pc | 4, 0); // a software-created higher-way duplicate
    }
    unsigned word = 0;
    assert(!mdn::try_native_fetch(optimized, pc, word));
    assert(fixture_fetch(optimized, pc) == 0xe004);
    mdn::remember_native_fetch(optimized, pc);
    assert(optimized.cache.nativeFetchIndex == 3 * 64 + entry);
    compare();
    for (auto *c : {&reference, &optimized})
      fixture_purge(*c, pc);
    assert(!mdn::try_native_fetch(optimized, pc, word));
    assert(fixture_fetch(optimized, pc) == 0xe001);
    mdn::remember_native_fetch(optimized, pc);
    compare();
    unsigned victim = optimized.cache.nativeFetchIndex >> 6, replacement = 0;
    while (replacement < 64 && unsigned(reference.cache.lruSelect[replacement]) != victim)
      ++replacement;
    assert(replacement < 64);
    for (auto *c : {&reference, &optimized}) {
      c->cache.lrus[entry] = replacement; // evict the hinted line through an ordinary miss
      fixture_fetch(*c, pc + 0x400);
    }
    assert(!mdn::try_native_fetch(optimized, pc, word));
    fixture_fetch(optimized, pc);
    mdn::remember_native_fetch(optimized, pc);
    compare();
    nall::serializer referenceState, optimizedState;
    reference.serialize(referenceState);
    optimized.serialize(optimizedState);
    assert(!mdn::try_native_fetch(optimized, pc, word));
    assert(referenceState.size() == optimizedState.size());
    for (unsigned i = 0; i < referenceState.size(); ++i)
      assert(referenceState.data()[i] == optimizedState.data()[i]);
  }
  // Prescaler rewrites must retain division/remainder and interrupt boundary behavior.
  const unsigned frequencies[] = {8, 32, 128, 1};
  for (unsigned select = 0; select < 4; ++select)
    for (unsigned initial : {0u, 7u, 31u, 127u, 0xfffffff0u})
      for (unsigned cycles : {0u, 1u, 8u, 64u, 65536u, 1000000u}) {
        TestCPU probe;
        probe.frt.tcr.cks = select;
        probe.frt.counter = initial;
        probe.frt.frc = 0xfffd;
        probe.frt.ocra = 2;
        probe.frt.ocrb = 0xffff;
        probe.frt.tier.ovie = 1;
        probe.frt.tier.ociae = 1;
        probe.frt.tier.ocibe = 1;
        unsigned total = initial + cycles, ticks = total / frequencies[select];
        probe.frt.run(cycles);
        assert(probe.frt.counter == total % frequencies[select]);
        assert(probe.frt.frc == ((0xfffd + ticks) & 0xffff));
        bool overflow = ((0xfffd + ticks) & 0xffff) < 0xfffd;
        bool compareA = unsigned(2u - 1u - 0xfffdu) < ticks,
             compareB = unsigned(0xffffu - 1u - 0xfffdu) < ticks;
        assert(probe.frt.ftcsr.ovf == overflow && probe.frt.ftcsr.ocfa == compareA &&
               probe.frt.ftcsr.ocfb == compareB);
        assert(bool(probe.frt.pendingOutputIRQ) == (overflow || compareA || compareB));
      }
  const unsigned watchdogFrequencies[] = {2, 64, 128, 256, 512, 1024, 4096, 8192};
  for (unsigned select = 0; select < 8; ++select)
    for (unsigned initial : {0u, 127u, 8191u, 0xfffffff0u})
      for (unsigned cycles : {0u, 1u, 64u, 8192u, 1000000u}) {
        TestCPU probe;
        probe.wdt.wtcsr.tme = 1;
        probe.wdt.wtcsr.wtit = 0;
        probe.wdt.wtcsr.cks = select;
        probe.wdt.counter = initial;
        probe.wdt.wtcnt = 0xfe;
        unsigned total = initial + cycles, ticks = total / watchdogFrequencies[select];
        probe.wdt.run(cycles);
        assert(probe.wdt.counter == total % watchdogFrequencies[select]);
        assert(probe.wdt.wtcnt == ((0xfe + ticks) & 255));
        assert(bool(probe.wdt.pendingIRQ) == (((0xfe + ticks) & 255) < 0xfe));
      }
  // Register-only batches may contain one FRT increment, including compare/clear and wrap.
  for (unsigned select = 0; select < 4; ++select)
    for (unsigned counter = 0; counter < frequencies[select]; ++counter)
      for (unsigned count : {2u, 3u, 5u, 9u, 31u})
        for (unsigned clear : {0u, 1u})
          for (unsigned sticky : {0u, 1u})
            for (unsigned frc : {0u, 1u, 0xfffeu, 0xffffu})
              for (unsigned compare : {0u, 1u, 2u, 0xffffu}) {
                unsigned ticks = (counter + count) / frequencies[select];
                if (ticks > 1 && (clear || frc + ticks > 0xffff))
                  continue;
                ares::SH2::FRT batched{};
                batched.tcr.cks = select;
                batched.counter = counter;
                batched.frc = frc;
                batched.ocra = compare;
                batched.ocrb = compare + 1;
                batched.ftcsr.cclra = clear;
                batched.ftcsr.ovf = sticky;
                batched.ftcsr.ocfa = sticky;
                batched.ftcsr.ocfb = sticky;
                batched.pendingOutputIRQ = sticky;
                batched.tier.ovie = batched.tier.ociae = batched.tier.ocibe = 1;
                auto sequential = batched;
                batched.run(count);
                for (unsigned i = 0; i < count; ++i)
                  sequential.run(1);
                assert(batched.counter == sequential.counter && batched.frc == sequential.frc &&
                       batched.ftcsr.ovf == sequential.ftcsr.ovf &&
                       batched.ftcsr.ocfa == sequential.ftcsr.ocfa &&
                       batched.ftcsr.ocfb == sequential.ftcsr.ocfb &&
                       batched.pendingOutputIRQ == sequential.pendingOutputIRQ);
              }
  for (unsigned select = 0; select < 8; ++select)
    for (unsigned counter : {0u, watchdogFrequencies[select] - 1})
      for (unsigned count : {2u, 3u, 5u, 9u, 31u})
        for (unsigned initial : {0u, 1u, 240u, 241u, 254u, 255u}) {
          ares::SH2::WDT batched{};
          batched.wtcsr.tme = 1;
          batched.wtcsr.cks = select;
          batched.counter = counter;
          batched.wtcnt = initial;
          auto sequential = batched;
          batched.run(count);
          for (unsigned i = 0; i < count; ++i)
            sequential.run(1);
          assert(batched.counter == sequential.counter && batched.wtcnt == sequential.wtcnt &&
                 batched.wtcsr.ovf == sequential.wtcsr.ovf &&
                 batched.pendingIRQ == sequential.pendingIRQ);
        }
  TestCPU priorities;
  for (unsigned length = 1; length <= 5; ++length)
    for (unsigned pattern = 0; pattern < (1u << (2 * length)); ++pattern)
      for (unsigned initial = 0; initial < 64; ++initial) {
        auto apply = [&](unsigned lru) {
          for (unsigned i = 0; i < length; ++i)
            lru = priorities.cache.lruUpdate[pattern >> (2 * i) & 3][lru];
          return lru;
        };
        assert(apply(apply(initial)) == apply(initial));
      }
  for (unsigned raw : {0u, 0x7f000001u, 0x80000000u, 0xff000080u, 0xffff0000u, 0x80ff01feu}) {
    priorities.regs.R[0] = 0x06000004;
    priorities.busWriteLong(0x06000004, raw);
    mdnsh2_25088(priorities);
    assert((mdn::sh2_poll_value<1, false>(raw >> 24) == priorities.regs.R[2]));
    mdnsh2_25128(priorities);
    assert((mdn::sh2_poll_value<1, true>(raw >> 24) == priorities.regs.R[2]));
    mdnsh2_25089(priorities);
    assert((mdn::sh2_poll_value<2, false>(raw >> 16) == priorities.regs.R[2]));
    mdnsh2_25128(priorities);
    assert((mdn::sh2_poll_value<2, true>(raw >> 16) == priorities.regs.R[2]));
    mdnsh2_25090(priorities);
    assert((mdn::sh2_poll_value<4, false>(raw) == priorities.regs.R[2]));
    auto observed = priorities.regs.R[2];
    priorities.busWriteLong(0x06000004, raw ^ 1);
    assert((mdn::sh2_poll_value<4, false>(raw ^ 1) != observed));
  }
  for (unsigned way = 0; way < 4; ++way)
    for (unsigned lru = 0; lru < 64; ++lru) {
      unsigned once = priorities.cache.lruUpdate[way][lru];
      assert(priorities.cache.lruUpdate[way][once] == once);
    }
  for (unsigned value = 0; value < 256; ++value) {
    for (unsigned address : {0xfffffe60u, 0xfffffee2u, 0xfffffee3u}) {
      priorities.internalWriteByte(address, value);
      unsigned expected = 0;
      for (unsigned level :
           {unsigned(priorities.intc.iprb.frtip), unsigned(priorities.intc.iprb.sciip),
            unsigned(priorities.intc.ipra.dmacip), unsigned(priorities.intc.ipra.wdtip)})
        expected = std::max(expected, level);
      assert(priorities.intc.highestPriority == expected);
    }
  }
  priorities.power(false);
  priorities.regs.R[15] = 0x0600fff0;
  priorities.frt.pendingOutputIRQ = 1;
  priorities.regs.SR.I = 0;
  auto spBefore = priorities.regs.R[15];
  priorities.intc.run();
  assert(priorities.frt.pendingOutputIRQ && priorities.regs.R[15] == spBefore);
  priorities.internalWriteByte(0xfffffe60, 1);
  priorities.regs.SR.I = 1;
  priorities.intc.run();
  assert(priorities.frt.pendingOutputIRQ && priorities.regs.R[15] == spBefore);
  priorities.regs.SR.I = 0;
  priorities.intc.run();
  assert(!priorities.frt.pendingOutputIRQ && priorities.regs.R[15] == spBefore - 8);
  TestCPU master, slave;
  auto step = [&] { mdn::step_sh2(master, true); };
  step();
  assert(master.regs.R[0] == 1 && master.regs.PC == 0x26);
  step();
  assert(master.inDelaySlot() && master.regs.PC == 0x28);
  step();
  assert(!master.inDelaySlot() && master.regs.R[0] == 3 && master.regs.PC == 0x2c);
  step();
  assert(master.regs.R[0] == 7);
  mdn::step_sh2(slave, false);
  assert(slave.regs.R[0] == 1 && master.regs.R[0] == 7);
  assert(mdn::shm_retired == 4 && mdn::shs_retired == 1 && master.clocks >= 4);
  auto savedPC = master.regs.PC, savedSP = master.regs.R[15];
  master.regs.SR.I = 0;
  master.interrupt(8, 64);
  assert(master.regs.PC == 0x44 && master.regs.R[15] == savedSP - 8 && master.regs.SR.I == 8);
  step();
  step();
  assert(master.inDelaySlot());
  step();
  assert(master.regs.R[2] == 8 && master.regs.PC == savedPC && master.regs.R[15] == savedSP &&
         master.regs.SR.I == 0);
  master.busWriteWord(0x06000000, 0xe10a);
  master.jump(0x06000004);
  step();
  assert(master.regs.R[1] == 10);
  master.cache.lines[0].bytes[0] = 0xe3;
  master.cache.lines[0].bytes[1] = 0x05;
  master.jump(0xc0000004);
  step();
  assert(master.regs.R[3] == 5);
  master.busWriteWord(0x06000000, 0xe10b);
  master.jump(0x06000004);
  auto retired = mdn::shm_retired;
  bool missed = false;
  try {
    step();
  } catch (const std::runtime_error &) {
    missed = true;
  }
  assert(missed && mdn::shm_retired == retired && master.regs.R[1] == 10);
  missed = false;
  try {
    master.instruction();
  } catch (const std::runtime_error &) {
    missed = true;
  }
  assert(missed);
  missed = false;
  try {
    master.execute(0x0009);
  } catch (const std::runtime_error &) {
    missed = true;
  }
  assert(missed);
  // Prepared mappings must not expand a small ROM's address range.
  mdn::run_prepared_sh2(master, true, 0x02000000, 0x0000);
  missed = false;
  retired = mdn::shm_retired;
  try {
    mdn::run_prepared_sh2(master, true, 0x02000400, 0x0000);
  } catch (const std::runtime_error &) {
    missed = true;
  }
  assert(missed && mdn::shm_retired == retired);
}
