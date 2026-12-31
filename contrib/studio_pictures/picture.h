// Ashen Windows port. Apache-2.0; see LICENSE and NOTICE.
#pragma once
#include <stdint.h>

#ifdef ASHEN_PICTURE_BUILD
#define PICTURE_API __declspec(dllexport)
#else
#define PICTURE_API __declspec(dllimport)
#endif

#ifdef __cplusplus
extern "C" {
#endif

// All images are tightly packed, top row first. Storage belongs to the caller.
// Each side must be 1..8192; total at most 16 Mi pixels.
enum { PICTURE_SIDE = 8192, PICTURE_PIXELS = 16777216 };

// Studio 2.2: read and clear the calling thread's native failure flag. Check this
// immediately after each operation, including sharpen. Invalid input does not set it.
PICTURE_API int ashen_failed(void);

// RGBA8 in (alpha ignored); two float32s per source pixel out (right, down), in pixels.
// Distinct output buffer. Returns 1 on success, 0 on failure without writing output.
PICTURE_API int ashen_picture_moved(const uint8_t *from, const uint8_t *to, int w, int h, float *out);

// Studio compatibility: four floats per pixel (RGB in [0,1], fourth cleared), byte masks.
// In place. Disjoint hole/known masks. Studio's success code here is 0; -1 on failure.
PICTURE_API int ashen_picture_fill(float *rgb, const uint8_t *hole, const uint8_t *known, int w, int h);
// One brightness float per pixel, in place. Invalid arguments or allocation failure: no change.
PICTURE_API void ashen_picture_sharpen(float *light, int w, int h, int rounds, float width, float strength);

#ifdef __cplusplus
}
#endif
#undef PICTURE_API
