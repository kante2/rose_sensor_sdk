#pragma once

#include <atomic>
#include <chrono>
#include <diagnostic_updater/diagnostic_updater.hpp>

namespace livox_ros {

// One writer (the polling thread) and one reader (the diagnostic updater).
// Use steady time even when the ROS clock is paused or adjusted.
class PublicationHealth {
 public:
  using Clock = std::chrono::steady_clock;

  explicit PublicationHealth(Clock::time_point start = Clock::now()) : start_(start) {}

  void published(Clock::time_point now = Clock::now()) {
    last_.store(now, std::memory_order_relaxed);
  }

  void report(diagnostic_updater::DiagnosticStatusWrapper &status,
              Clock::time_point now = Clock::now()) const {
    using Status = diagnostic_msgs::msg::DiagnosticStatus;
    const auto last = last_.load(std::memory_order_relaxed);
    const bool waiting = last == Clock::time_point::min();
    const auto age = now - (waiting ? start_ : last);
    status.add(waiting ? "waiting_seconds" : "age_seconds",
               std::chrono::duration<double>(age).count());
    if (age >= std::chrono::seconds(5)) {
      status.summary(Status::ERROR, waiting ? "No data since startup" : "Publication stopped");
    } else if (waiting) {
      status.summary(Status::WARN, "Waiting for first message");
    } else if (age >= std::chrono::seconds(2)) {
      status.summary(Status::WARN, "Publication delayed");
    } else {
      status.summary(Status::OK, "Publishing");
    }
  }

 private:
  const Clock::time_point start_;
  std::atomic<Clock::time_point> last_{Clock::time_point::min()};
};

}  // namespace livox_ros
