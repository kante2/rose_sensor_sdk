// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <atomic>
#include <chrono>
#include <cstdint>

namespace insta360_x5_ros2
{
// A pipeline restart does not count as a frame. Only the streaming callback
// updates the counter. The single-threaded ROS executor owns the sampled state.
class FrameHealth
{
public:
  using Clock = std::chrono::steady_clock;

  explicit FrameHealth(Clock::time_point start = Clock::now())
  : last_sample_(start), last_frame_(start) {}

  void published() {++frames_;}

  void sample(Clock::time_point now)
  {
    const double seconds = std::chrono::duration<double>(now - last_sample_).count();
    if (seconds <= 0) {return;}
    const auto count = frames_.exchange(0);
    fps_ = count / seconds;
    last_sample_ = now;
    if (count) {last_frame_ = now;}
  }

  double fps() const {return fps_;}
  bool stalled(Clock::time_point now) const
  {
    return now - last_frame_ >= std::chrono::seconds(5);
  }

private:
  std::atomic<uint64_t> frames_{0};
  Clock::time_point last_sample_;
  Clock::time_point last_frame_;
  double fps_{0};
};
}  // namespace insta360_x5_ros2
