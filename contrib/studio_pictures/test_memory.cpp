// Test-only executable linked to the same picture.obj as the DLL. Apache-2.0.
// Refuse a real vector allocation on demand without consuming the machine's memory.
#define ASHEN_PICTURE_BUILD
#include "picture.h"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <thread>
#include <utility>

static thread_local bool refuse = false;
void *operator new(size_t n) {
    if (std::exchange(refuse, false)) throw std::bad_alloc();
    if (void *p = std::malloc(n ? n : 1)) return p;
    throw std::bad_alloc();
}
void operator delete(void *p) noexcept { std::free(p); }
void operator delete(void *p, size_t) noexcept { std::free(p); }

int main() {
    uint8_t rgba[64] = {}, hole[16] = {}, known[16] = {};
    std::array<float, 64> data;
    data.fill(7.f);
    const auto original = data;
    refuse = true;
    if (ashen_picture_moved(rgba, rgba, 4, 4, data.data()) != 0 || data != original) return 1;
    int other = -1;
    std::thread([&] { other = ashen_failed(); }).join();
    if (other || ashen_failed() != 1 || ashen_failed()) return 2;

    refuse = true;
    if (ashen_picture_fill(data.data(), hole, known, 4, 4) != -1 || data != original) return 3;
    if (ashen_failed() != 1 || ashen_failed()) return 4;

    refuse = true;
    ashen_picture_sharpen(data.data(), 4, 4, 2, .8f, 900.f);
    if (data != original || ashen_failed() != 1 || ashen_failed()) return 5;
    if (!ashen_picture_moved(rgba, rgba, 4, 4, data.data()) || ashen_failed() || data[0] != 0) return 6;
    std::puts("Injected allocation refusal: moved, fill, sharpen; output intact; thread-local read/clear and recovery OK");
    return 0;
}
