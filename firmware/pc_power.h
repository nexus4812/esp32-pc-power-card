#pragma once
#include <atomic>
#include <cerrno>
#include <cstdint>
#include <fcntl.h>
#include <unistd.h>
#include "driver/gpio.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lwip/inet.h"
#include "lwip/sockets.h"

namespace pc_power {

// 押したピンを離す処理。ESPHomeのメインループが詰まっても動くよう、
// esp_timerの専用タスクから呼ばれる。
inline void release_cb(void *arg) {
  gpio_set_level(static_cast<gpio_num_t>(reinterpret_cast<intptr_t>(arg)), 0);
}

// pinをms間だけHIGHにする。離すタイマーを用意できなければ押さない。
// ピンの初期化はYAMLのoutputが行う。同時押しの防止は呼び出し側のscriptが行う。
inline bool press(int pin, uint32_t ms) {
  static esp_timer_handle_t timer = nullptr;
  if (timer != nullptr) {
    esp_timer_stop(timer);
    esp_timer_delete(timer);
    timer = nullptr;
  }
  esp_timer_create_args_t args = {};
  args.callback = release_cb;
  args.arg = reinterpret_cast<void *>(static_cast<intptr_t>(pin));
  args.name = "pc_release";
  if (esp_timer_create(&args, &timer) != ESP_OK) {
    timer = nullptr;
    return false;
  }
  if (esp_timer_start_once(timer, static_cast<uint64_t>(ms) * 1000ULL) != ESP_OK)
    return false;
  gpio_set_level(static_cast<gpio_num_t>(pin), 1);
  return true;
}

// --- PCの22番ポートの応答確認 ---
inline std::atomic<bool> ssh_open{false};
inline const char *probe_ip = nullptr;

inline bool probe_once(const char *ip, uint16_t port) {
  int fd = ::socket(AF_INET, SOCK_STREAM, 0);
  if (fd < 0)
    return false;
  fcntl(fd, F_SETFL, fcntl(fd, F_GETFL, 0) | O_NONBLOCK);
  sockaddr_in addr = {};
  addr.sin_family = AF_INET;
  addr.sin_port = htons(port);
  addr.sin_addr.s_addr = inet_addr(ip);
  bool ok = connect(fd, reinterpret_cast<sockaddr *>(&addr), sizeof(addr)) == 0;
  if (!ok && errno == EINPROGRESS) {
    fd_set wr;
    FD_ZERO(&wr);
    FD_SET(fd, &wr);
    timeval tv = {2, 0};
    if (select(fd + 1, nullptr, &wr, nullptr, &tv) > 0) {
      int err = 1;
      socklen_t len = sizeof(err);
      ok = getsockopt(fd, SOL_SOCKET, SO_ERROR, &err, &len) == 0 && err == 0;
    }
  }
  close(fd);
  return ok;
}

inline void probe_task(void *) {
  for (;;) {
    ssh_open = probe_once(probe_ip, 22);
    vTaskDelay(pdMS_TO_TICKS(15000));
  }
}

inline void start_probe(const char *ip) {
  if (probe_ip != nullptr)
    return;
  probe_ip = ip;
  xTaskCreate(probe_task, "ssh_probe", 4096, nullptr, 1, nullptr);
}

}  // namespace pc_power
