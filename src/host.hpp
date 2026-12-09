#pragma once
#include <cstdint>
#include <filesystem>
#include <map>
#include <memory>
#include <string>
#include <vector>
namespace mdn {
void replaceFile(const std::filesystem::path &from, const std::filesystem::path &to);
void writeDurably(const std::filesystem::path &path, const void *data, std::size_t size);
struct Host {
  Host(bool headless);
  ~Host();
  bool poll();
  bool button(const std::string &);
  void status(const std::string &);
  const char *closeReason() const;
  void video(const std::uint32_t *, unsigned pitch, unsigned w, unsigned h);
  void audio(std::int16_t left, std::int16_t right);
  // Keyboard binding per original controller input (Windows virtual-key codes).
  std::map<std::string, int> keys = {{"Up", 0x26},  {"Down", 0x28}, {"Left", 0x25}, {"Right", 0x27},
                                     {"A", 'Z'},    {"B", 'X'},     {"C", 'C'},     {"Start", 0x0d},
                                     {"X", 'A'},    {"Y", 'S'},     {"Z", 'D'},     {"Mode", 0x10},
                                     {"Reset", 0x70}};
  std::vector<std::uint32_t> pixels;
  unsigned width = 0, height = 0;
  std::uint64_t frames = 0, samples = 0, nonzero_audio = 0, input_polls = 0;
  double recent_fps = 0;
  bool headless = false;
  std::string error;
  struct State;
  std::unique_ptr<State> state;
};
} // namespace mdn
