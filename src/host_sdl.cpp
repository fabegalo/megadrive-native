// Interactive Linux/macOS host adapter over SDL 3: the same window, title, 48 kHz audio pacing,
// keyboard bindings (Windows virtual-key codes, as the launcher stores them) and gamepad layout
// for controller ports 1 and 2 as the Win32 adapter. Hardware state is untouched.
#include "host.hpp"
#include <SDL3/SDL.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <map>
#include <stdexcept>
namespace mdn {
struct Host::State {
  SDL_Window *window{};
  SDL_Renderer *renderer{};
  SDL_Texture *texture{};
  SDL_AudioStream *audio{};
  // The first two connected gamepads feed controller ports 1 and 2.
  std::array<SDL_Gamepad *, 2> gamepads{};
  bool started = false, closed = false;
  const char *closeReason = "none";
  std::array<short, 2048> block{};
  unsigned fill = 0, textureWidth = 0, textureHeight = 0;
  std::array<bool, SDL_SCANCODE_COUNT> keys{};
  std::array<std::uint64_t, SDL_SCANCODE_COUNT> pulseUntil{};
  std::uint64_t frame = 0;
  std::string title = "megadrive-native | Original | arrows, Z/X/C, Enter";
  std::chrono::steady_clock::time_point fpsStart = std::chrono::steady_clock::now();
  std::uint64_t fpsFrame = 0;
  bool held(SDL_Scancode code) const { return keys[code] || frame < pulseUntil[code]; }
};
// The virtual-key codes the launcher can bind (launcher/src/console.cpp qt_key_to_vk).
// Shift, Control and Alt mean either side, like the Win32 virtual keys.
static bool keyDown(const Host::State &s, int vk) {
  auto either = [&](SDL_Scancode left, SDL_Scancode right) { return s.held(left) || s.held(right); };
  if (vk >= 'A' && vk <= 'Z')
    return s.held(SDL_Scancode(SDL_SCANCODE_A + (vk - 'A')));
  if (vk >= '1' && vk <= '9')
    return s.held(SDL_Scancode(SDL_SCANCODE_1 + (vk - '1')));
  if (vk >= 0x70 && vk <= 0x7b)
    return s.held(SDL_Scancode(SDL_SCANCODE_F1 + (vk - 0x70)));
  switch (vk) {
  case '0': return s.held(SDL_SCANCODE_0);
  case 0x25: return s.held(SDL_SCANCODE_LEFT);
  case 0x26: return s.held(SDL_SCANCODE_UP);
  case 0x27: return s.held(SDL_SCANCODE_RIGHT);
  case 0x28: return s.held(SDL_SCANCODE_DOWN);
  case 0x0d: return either(SDL_SCANCODE_RETURN, SDL_SCANCODE_KP_ENTER);
  case 0x20: return s.held(SDL_SCANCODE_SPACE);
  case 0x09: return s.held(SDL_SCANCODE_TAB);
  case 0x08: return s.held(SDL_SCANCODE_BACKSPACE);
  case 0x10: return either(SDL_SCANCODE_LSHIFT, SDL_SCANCODE_RSHIFT);
  case 0x11: return either(SDL_SCANCODE_LCTRL, SDL_SCANCODE_RCTRL);
  case 0x12: return either(SDL_SCANCODE_LALT, SDL_SCANCODE_RALT);
  default: return false;
  }
}
static std::runtime_error sdlError(const char *what) { return std::runtime_error(std::string(what) + ": " + SDL_GetError()); }
Host::Host(bool h) : headless(h), state(std::make_unique<State>()) {
  if (h)
    return;
  if (!SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMEPAD))
    throw sdlError("SDL initialization failed");
  state->started = true;
  if (!SDL_CreateWindowAndRenderer(state->title.c_str(), 960, 720, SDL_WINDOW_RESIZABLE, &state->window, &state->renderer)) {
    auto e = sdlError("SDL window creation failed");
    SDL_Quit();
    throw e;
  }
  const SDL_AudioSpec spec{SDL_AUDIO_S16, 2, 48000};
  state->audio = SDL_OpenAudioDeviceStream(SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, &spec, nullptr, nullptr);
  if (!state->audio || !SDL_ResumeAudioStreamDevice(state->audio)) {
    auto e = sdlError("No working audio device");
    if (state->audio)
      SDL_DestroyAudioStream(state->audio);
    SDL_DestroyRenderer(state->renderer);
    SDL_DestroyWindow(state->window);
    SDL_Quit();
    throw e;
  }
}
Host::~Host() {
  if (!state->started)
    return;
  for (auto *gamepad : state->gamepads)
    if (gamepad)
      SDL_CloseGamepad(gamepad);
  SDL_DestroyAudioStream(state->audio);
  if (state->texture)
    SDL_DestroyTexture(state->texture);
  SDL_DestroyRenderer(state->renderer);
  SDL_DestroyWindow(state->window);
  SDL_Quit();
}
bool Host::poll() {
  if (headless)
    return true;
  auto &s = *state;
  SDL_Event e;
  while (SDL_PollEvent(&e)) {
    switch (e.type) {
    case SDL_EVENT_QUIT:
      s.closed = true;
      break;
    case SDL_EVENT_WINDOW_CLOSE_REQUESTED:
      s.closeReason = "WINDOW_CLOSE";
      s.closed = true;
      break;
    case SDL_EVENT_KEY_DOWN:
      if (e.key.scancode < SDL_SCANCODE_COUNT) {
        s.keys[e.key.scancode] = true;
        s.pulseUntil[e.key.scancode] = s.frame + 2; // a tap shorter than a frame still reaches the game
      }
      break;
    case SDL_EVENT_KEY_UP:
      if (e.key.scancode < SDL_SCANCODE_COUNT)
        s.keys[e.key.scancode] = false;
      break;
    case SDL_EVENT_WINDOW_FOCUS_LOST:
      s.keys.fill(false);
      s.pulseUntil.fill(0);
      break;
    case SDL_EVENT_GAMEPAD_ADDED:
      for (auto &gamepad : s.gamepads)
        if (!gamepad) {
          gamepad = SDL_OpenGamepad(e.gdevice.which);
          break;
        }
      break;
    case SDL_EVENT_GAMEPAD_REMOVED:
      for (auto &gamepad : s.gamepads)
        if (gamepad && SDL_GetGamepadID(gamepad) == e.gdevice.which) {
          SDL_CloseGamepad(gamepad);
          gamepad = nullptr;
        }
      break;
    default:
      break;
    }
  }
  return !s.closed;
}
bool Host::button(const std::string &name, unsigned port) {
  ++input_polls;
  if (headless)
    return false;
  // Positional layout, as the XInput map: A/B/C = west/south/east, X = north, Y/Z = shoulders.
  static const std::map<std::string, SDL_GamepadButton> pad = {
      {"Up", SDL_GAMEPAD_BUTTON_DPAD_UP},          {"Down", SDL_GAMEPAD_BUTTON_DPAD_DOWN},
      {"Left", SDL_GAMEPAD_BUTTON_DPAD_LEFT},      {"Right", SDL_GAMEPAD_BUTTON_DPAD_RIGHT},
      {"A", SDL_GAMEPAD_BUTTON_WEST},              {"B", SDL_GAMEPAD_BUTTON_SOUTH},
      {"C", SDL_GAMEPAD_BUTTON_EAST},              {"Start", SDL_GAMEPAD_BUTTON_START},
      {"X", SDL_GAMEPAD_BUTTON_NORTH},             {"Y", SDL_GAMEPAD_BUTTON_LEFT_SHOULDER},
      {"Z", SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER},    {"Mode", SDL_GAMEPAD_BUTTON_BACK}};
  auto &s = *state;
  const auto &map = port == 2 ? keys2 : keys;
  auto bound = map.find(name);
  if (bound != map.end() && keyDown(s, bound->second))
    return true;
  auto mapped = pad.find(name);
  auto *gamepad = s.gamepads[port == 2 ? 1 : 0];
  return mapped != pad.end() && gamepad && SDL_GetGamepadButton(gamepad, mapped->second);
}
void Host::video(const std::uint32_t *data, unsigned pitch, unsigned w, unsigned h) {
  width = w;
  height = h;
  pixels.resize(w * h);
  for (unsigned y = 0; y < h; y++)
    std::copy_n(reinterpret_cast<const std::uint32_t *>(reinterpret_cast<const char *>(data) + y * pitch), w,
                pixels.data() + y * w);
  ++frames;
  auto &s = *state;
  s.frame = frames;
  auto now = std::chrono::steady_clock::now();
  double elapsed = std::chrono::duration<double>(now - s.fpsStart).count();
  if (elapsed >= 1.0) {
    recent_fps = (frames - s.fpsFrame) / elapsed;
    if (!headless) {
      unsigned tenths = unsigned(recent_fps * 10 + 0.5);
      auto title = s.title + " | " + std::to_string(tenths / 10) + "." + std::to_string(tenths % 10) + " fps";
      SDL_SetWindowTitle(s.window, title.c_str());
    }
    s.fpsStart = now;
    s.fpsFrame = frames;
  }
  if (headless)
    return;
  if (!s.texture || s.textureWidth != w || s.textureHeight != h) {
    if (s.texture)
      SDL_DestroyTexture(s.texture);
    // Same memory layout as the Win32 32-bit BI_RGB DIB.
    s.texture = SDL_CreateTexture(s.renderer, SDL_PIXELFORMAT_XRGB8888, SDL_TEXTUREACCESS_STREAMING, int(w), int(h));
    if (!s.texture) {
      error = std::string("SDL texture creation failed: ") + SDL_GetError();
      s.closed = true;
      return;
    }
    SDL_SetTextureScaleMode(s.texture, SDL_SCALEMODE_NEAREST);
    s.textureWidth = w;
    s.textureHeight = h;
  }
  SDL_UpdateTexture(s.texture, nullptr, pixels.data(), int(w * 4));
  SDL_RenderClear(s.renderer);
  SDL_RenderTexture(s.renderer, s.texture, nullptr, nullptr);
  SDL_RenderPresent(s.renderer);
}
void Host::audio(short l, short r) {
  ++samples;
  if (l || r)
    ++nonzero_audio;
  if (headless)
    return;
  auto &s = *state;
  s.block[s.fill++] = l;
  s.block[s.fill++] = r;
  if (s.fill < s.block.size())
    return;
  s.fill = 0;
  // At most eight 1,024-frame blocks queued, as the waveOut adapter: audio paces the session.
  while (!s.closed && SDL_GetAudioStreamQueued(s.audio) >= int(7 * sizeof(s.block))) {
    poll();
    SDL_Delay(1);
  }
  if (!s.closed && !SDL_PutAudioStreamData(s.audio, s.block.data(), int(sizeof(s.block)))) {
    error = std::string("SDL audio submission failed: ") + SDL_GetError();
    s.closed = true;
  }
}
void Host::status(const std::string &text) {
  if (!headless) {
    state->title = "megadrive-native | " + text;
    SDL_SetWindowTitle(state->window, state->title.c_str());
  }
}
const char *Host::closeReason() const { return state->closeReason; }
} // namespace mdn
