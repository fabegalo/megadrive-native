#undef NDEBUG
#include <cassert>
#include <vector>
#include "code_memory.hpp"

int main() {
  using namespace mdn;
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
