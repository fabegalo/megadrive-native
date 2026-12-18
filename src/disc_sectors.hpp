#pragma once

namespace mdn {
struct DiscSector {
  unsigned lba;
  const char *sha256;
};
const DiscSector *disc_sectors();
} // namespace mdn
