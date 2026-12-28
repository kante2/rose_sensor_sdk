#pragma once

#include <array>
#include <cstdint>

namespace livox_ros {

// MID-360 interleaves returns from different lines. Give each line its own
// fractional counter to preserve coverage, scan endpoints and point order.
class PointSampler {
 public:
  explicit PointSampler(std::uint32_t percent) : percent_(percent) {
    credit_.fill(100 - percent);
  }

  bool keep(std::uint8_t line, bool last) {
    auto& credit = credit_[line];
    credit += percent_;
    if (credit < 100) return last;
    credit -= 100;
    return true;
  }

 private:
  const std::uint32_t percent_;
  std::array<std::uint32_t, 256> credit_;
};

}  // namespace livox_ros
