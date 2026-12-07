#undef NDEBUG
#include <cassert>
#include <vector>
#include "code_memory.hpp"
#include "sh2_events.hpp"

int main() {
  using namespace mdn;
  for (unsigned pending = 0; pending < 32; ++pending)
    for (unsigned mask = 0; mask < 16; ++mask) {
      bool reference = (pending & 16) || ((pending & 8) && mask < 12) ||
                       ((pending & 4) && mask < 10) || ((pending & 2) && mask < 8) ||
                       ((pending & 1) && mask < 6);
      assert(sh2_irq_eligible(pending, mask) == reference);
    }
  assert(m32xCartridgeCode(0x3f0, false, false, 0) == 0x3f0);
  assert(m32xCartridgeCode(0x3f0, true, false, 0) == unmappedCode);
  assert(m32xCartridgeCode(0x3f0, true, true, 0) == 0x3f0);
  assert(m32xCartridgeCode(0x8ffffe, true, false, 0) == 0x7fffe);
  assert(m32xCartridgeCode(0x8ffffe, true, true, 0) == unmappedCode);
  for (unsigned bank = 0; bank < 4; ++bank)
    assert(m32xCartridgeCode(0x912340, true, false, bank) == bank * 0x100000 + 0x12340);
  assert(m32xCartridgeCode(0x912341, true, false, 0) == unmappedCode);
  assert(m32xCartridgeCode(0xa00000, true, false, 0) == unmappedCode);
  for (unsigned mirror = 0; mirror < 8; ++mirror)
    assert(mainWordCode(0x200100 + mirror * 0x40000, 0, 0, 0) == 0x100);
  assert(mainWordCode(0x23fffe, 0, 0, 0) == 0x3fffe);
  assert(mainWordCode(0x200100, 0, 1, 0) == unmappedCode);
  assert(subWordCode(0x080100, 0, 1, 0) == 0x100);
  assert(subWordCode(0x080100, 0, 0, 0) == unmappedCode);
  assert(mainWordCode(0x200001, 0, 0, 0) == unmappedCode);
  assert(mainWordCode(0x1ffffe, 0, 0, 0) == unmappedCode);
  for (unsigned bank = 0; bank < 2; ++bank) {
    std::vector<bool> seen(131072);
    for (unsigned address = 0; address < 131072; address += 2) {
      unsigned main = mainWordCode(0x200000 + address, 1, 0, bank);
      unsigned sub = subWordCode(0x0c0000 + address, 1, 0, bank);
      assert(main < 262144 && sub < 262144 && main != sub);
      assert(!seen[main / 2] && !seen[sub / 2]);
      seen[main / 2] = seen[sub / 2] = true;
    }
    for (bool used : seen)
      assert(used);
  }
  assert(mainWordCode(0x220000, 1, 0, 0) == unmappedCode);
  assert(subWordCode(0x080000, 1, 1, 0) == unmappedCode);
}
