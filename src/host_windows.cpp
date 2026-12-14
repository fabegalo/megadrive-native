#include "host.hpp"
#include <algorithm>
#include <array>
#include <chrono>
#include <stdexcept>
#include <thread>
#ifndef _WIN32
#include <cstdio>
#include <unistd.h>
#endif
#ifdef _WIN32
#include <windows.h>
#include <mmsystem.h>
#include <xinput.h>
namespace mdn {
struct Host::State {
  HWND window{};
  HWAVEOUT audio{};
  std::array<WAVEHDR, 8> headers{};
  std::array<std::array<short, 2048>, 8> blocks{};
  unsigned block = 0, fill = 0;
  bool closed = false;
  const char *closeReason = "none";
  std::array<bool, 256> keys{};
  std::array<std::uint64_t, 256> pulseUntil{};
  std::uint64_t frame = 0;
  std::string title = "megadrive-native | Original | arrows, Z/X/C, Enter";
  std::chrono::steady_clock::time_point fpsStart = std::chrono::steady_clock::now();
  std::uint64_t fpsFrame = 0;
  // XInput user index 0 feeds controller port 1, index 1 port 2.
  std::array<XINPUT_STATE, 2> pad{};
  std::array<bool, 2> padConnected{};
};
static LRESULT CALLBACK windowProc(HWND w, UINT m, WPARAM p, LPARAM l) {
  auto *s = reinterpret_cast<Host::State *>(GetWindowLongPtrW(w, GWLP_USERDATA));
  if (m == WM_NCCREATE) {
    s = static_cast<Host::State *>(reinterpret_cast<CREATESTRUCTW *>(l)->lpCreateParams);
    SetWindowLongPtrW(w, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(s));
  }
  if (s && m == WM_KEYDOWN && p < 256) {
    s->keys[p] = true;
    s->pulseUntil[p] = s->frame + 2;
    return 0;
  }
  if (s && m == WM_KEYUP && p < 256) {
    s->keys[p] = false;
    return 0;
  }
  if (s && m == WM_KILLFOCUS) {
    s->keys.fill(false);
    s->pulseUntil.fill(0);
  }
  if (m == WM_CLOSE) {
    if (s)
      s->closeReason = "WM_CLOSE";
    DestroyWindow(w);
    return 0;
  }
  if (m == WM_DESTROY) {
    if (s)
      s->closed = true;
    PostQuitMessage(0);
    return 0;
  }
  return DefWindowProcW(w, m, p, l);
}
Host::Host(bool h) : headless(h), state(std::make_unique<State>()) {
  if (h)
    return;
  WNDCLASSW wc{};
  wc.lpfnWndProc = windowProc;
  wc.hInstance = GetModuleHandleW(nullptr);
  wc.lpszClassName = L"megadrive-native";
  wc.hCursor = LoadCursorW(nullptr, MAKEINTRESOURCEW(32512));
  RegisterClassW(&wc);
  state->window =
      CreateWindowW(wc.lpszClassName, L"megadrive-native | Original | arrows, Z/X/C, Enter",
                    WS_OVERLAPPEDWINDOW | WS_VISIBLE, CW_USEDEFAULT, CW_USEDEFAULT, 960, 720,
                    nullptr, nullptr, wc.hInstance, state.get());
  if (!state->window)
    throw std::runtime_error("CreateWindow failed");
  SetWindowPos(state->window, HWND_TOP, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW);
  WAVEFORMATEX f{};
  f.wFormatTag = WAVE_FORMAT_PCM;
  f.nChannels = 2;
  f.nSamplesPerSec = 48000;
  f.wBitsPerSample = 16;
  f.nBlockAlign = 4;
  f.nAvgBytesPerSec = 192000;
  if (waveOutOpen(&state->audio, WAVE_MAPPER, &f, 0, 0, CALLBACK_NULL) != MMSYSERR_NOERROR)
    throw std::runtime_error("No working waveOut audio device");
}
Host::~Host() {
  if (state->audio) {
    waveOutReset(state->audio);
    for (auto &h : state->headers)
      if (h.dwFlags & WHDR_PREPARED)
        waveOutUnprepareHeader(state->audio, &h, sizeof(h));
    waveOutClose(state->audio);
  }
  if (state->window && IsWindow(state->window))
    DestroyWindow(state->window);
}
bool Host::poll() {
  if (headless)
    return true;
  MSG msg;
  while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) {
    if (msg.message == WM_QUIT)
      state->closed = true;
    TranslateMessage(&msg);
    DispatchMessageW(&msg);
  }
  for (DWORD user = 0; user < 2; ++user)
    state->padConnected[user] = XInputGetState(user, &state->pad[user]) == ERROR_SUCCESS;
  return !state->closed;
}
bool Host::button(const std::string &name, unsigned port) {
  ++input_polls;
  if (headless)
    return false;
  static const std::pair<const char *, WORD> pad[] = {
      {"Up", XINPUT_GAMEPAD_DPAD_UP},       {"Down", XINPUT_GAMEPAD_DPAD_DOWN},
      {"Left", XINPUT_GAMEPAD_DPAD_LEFT},   {"Right", XINPUT_GAMEPAD_DPAD_RIGHT},
      {"A", XINPUT_GAMEPAD_X},              {"B", XINPUT_GAMEPAD_A},
      {"C", XINPUT_GAMEPAD_B},              {"Start", XINPUT_GAMEPAD_START},
      {"X", XINPUT_GAMEPAD_Y},              {"Y", XINPUT_GAMEPAD_LEFT_SHOULDER},
      {"Z", XINPUT_GAMEPAD_RIGHT_SHOULDER}, {"Mode", XINPUT_GAMEPAD_BACK}};
  WORD mask = 0;
  for (auto &[button, bit] : pad)
    if (name == button)
      mask = bit;
  const unsigned user = port == 2 ? 1 : 0;
  const auto &map = port == 2 ? keys2 : keys;
  auto bound = map.find(name);
  int key = bound == map.end() ? 0 : bound->second;
  return (GetForegroundWindow() == state->window && key &&
          (state->keys[key] || state->frame < state->pulseUntil[key])) ||
         (state->padConnected[user] && (state->pad[user].Gamepad.wButtons & mask));
}
void Host::video(const std::uint32_t *data, unsigned pitch, unsigned w, unsigned h) {
  width = w;
  height = h;
  pixels.resize(w * h);
  for (unsigned y = 0; y < h; y++)
    std::copy_n(
        reinterpret_cast<const std::uint32_t *>(reinterpret_cast<const char *>(data) + y * pitch),
        w, pixels.data() + y * w);
  ++frames;
  state->frame = frames;
  auto now = std::chrono::steady_clock::now();
  double elapsed = std::chrono::duration<double>(now - state->fpsStart).count();
  if (elapsed >= 1.0) {
    recent_fps = (frames - state->fpsFrame) / elapsed;
    if (!headless) {
      unsigned tenths = unsigned(recent_fps * 10 + 0.5);
      auto title = state->title + " | " + std::to_string(tenths / 10) + "." +
                   std::to_string(tenths % 10) + " fps";
      SetWindowTextA(state->window, title.c_str());
    }
    state->fpsStart = now;
    state->fpsFrame = frames;
  }
  if (headless)
    return;
  RECT rc;
  GetClientRect(state->window, &rc);
  BITMAPINFO bi{};
  bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
  bi.bmiHeader.biWidth = w;
  bi.bmiHeader.biHeight = -(int)h;
  bi.bmiHeader.biPlanes = 1;
  bi.bmiHeader.biBitCount = 32;
  bi.bmiHeader.biCompression = BI_RGB;
  HDC dc = GetDC(state->window);
  StretchDIBits(dc, 0, 0, rc.right, rc.bottom, 0, 0, w, h, pixels.data(), &bi, DIB_RGB_COLORS,
                SRCCOPY);
  ReleaseDC(state->window, dc);
}
void Host::audio(short l, short r) {
  ++samples;
  if (l || r)
    ++nonzero_audio;
  if (headless)
    return;
  auto &s = *state;
  auto &hdr = s.headers[s.block];
  if (s.fill == 0) {
    while ((hdr.dwFlags & WHDR_INQUEUE) && !s.closed) {
      poll();
      std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    if (s.closed)
      return;
    if (hdr.dwFlags & WHDR_PREPARED)
      waveOutUnprepareHeader(s.audio, &hdr, sizeof(hdr));
  }
  s.blocks[s.block][s.fill++] = l;
  s.blocks[s.block][s.fill++] = r;
  if (s.fill == 2048) {
    hdr = {};
    hdr.lpData = reinterpret_cast<char *>(s.blocks[s.block].data());
    hdr.dwBufferLength = 4096;
    if (waveOutPrepareHeader(s.audio, &hdr, sizeof(hdr)) ||
        waveOutWrite(s.audio, &hdr, sizeof(hdr))) {
      error = "waveOut submission failed";
      s.closed = true;
      return;
    }
    s.block = (s.block + 1) % 8;
    s.fill = 0;
  }
}
} // namespace mdn
#elif !defined(MDN_HOST_SDL) // Linux/macOS without SDL 3: headless sessions only
namespace mdn {
struct Host::State {};
Host::Host(bool h) : headless(h), state(std::make_unique<State>()) {
  if (!h)
    throw std::runtime_error("Interactive host is currently Windows only");
}
Host::~Host() = default;
bool Host::poll() { return true; }
bool Host::button(const std::string &, unsigned) {
  ++input_polls;
  return false;
}
void Host::video(const std::uint32_t *d, unsigned p, unsigned w, unsigned h) {
  width = w;
  height = h;
  pixels.resize(w * h);
  for (unsigned y = 0; y < h; y++)
    std::copy_n((const unsigned *)((const char *)d + y * p), w, pixels.data() + y * w);
  ++frames;
}
void Host::audio(short l, short r) {
  ++samples;
  if (l || r)
    ++nonzero_audio;
}
} // namespace mdn
#endif

void mdn::replaceFile(const std::filesystem::path &from, const std::filesystem::path &to) {
#ifdef _WIN32
  if (!MoveFileExW(from.c_str(), to.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
    throw std::runtime_error("Save memory atomic replacement failed");
#else
  std::filesystem::rename(from, to);
#endif
}

void mdn::writeDurably(const std::filesystem::path &path, const void *data, std::size_t size) {
#ifdef _WIN32
  HANDLE f = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS,
                         FILE_ATTRIBUTE_NORMAL, nullptr);
  DWORD written = 0;
  bool ok = f != INVALID_HANDLE_VALUE && WriteFile(f, data, (DWORD)size, &written, nullptr) &&
            written == size && FlushFileBuffers(f);
  if (f != INVALID_HANDLE_VALUE)
    CloseHandle(f);
#else
  std::FILE *f = std::fopen(path.c_str(), "wb");
  bool ok = f && std::fwrite(data, 1, size, f) == size && !std::fflush(f) && !fsync(fileno(f));
  if (f)
    std::fclose(f);
#endif
  if (!ok)
    throw std::runtime_error("Save memory write failed");
}

#ifndef MDN_HOST_SDL // host_sdl.cpp has its own title and close reason
void mdn::Host::status(const std::string &text) {
#ifdef _WIN32
  if (!headless) {
    state->title = "megadrive-native | " + text;
    SetWindowTextA(state->window, state->title.c_str());
  }
#else
  (void)text;
#endif
}

const char *mdn::Host::closeReason() const {
#ifdef _WIN32
  return state->closeReason;
#else
  return "none";
#endif
}
#endif
