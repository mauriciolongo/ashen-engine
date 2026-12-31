// Ashen Windows port. Apache-2.0; see LICENSE and NOTICE.
// Decode two pictures with Windows Imaging Component; write a Middlebury .flo file.
#include "picture.h"
#include <windows.h>
#include <wincodec.h>
#include <wrl/client.h>
#include <cstdio>
#include <new>
#include <stdexcept>
#include <vector>

namespace {
using Microsoft::WRL::ComPtr;

void check(HRESULT result, const char *what) {
    if (FAILED(result)) {
        std::fprintf(stderr, "HRESULT 0x%08lx: ", static_cast<unsigned long>(result));
        throw std::runtime_error(what);
    }
}

struct Com {
    Com() { check(CoInitializeEx(nullptr, COINIT_MULTITHREADED), "cannot initialize COM"); }
    ~Com() { CoUninitialize(); }
};

struct Image {
    UINT w, h;
    std::vector<uint8_t> rgba;
};

Image read(IWICImagingFactory *wic, const wchar_t *path) {
    ComPtr<IWICBitmapDecoder> decoder;
    check(wic->CreateDecoderFromFilename(path, nullptr, GENERIC_READ, WICDecodeMetadataCacheOnDemand,
                                         &decoder), "cannot open or decode input");
    ComPtr<IWICBitmapFrameDecode> frame;
    check(decoder->GetFrame(0, &frame), "cannot read first frame");
    Image image;
    check(frame->GetSize(&image.w, &image.h), "cannot read dimensions");
    if (!image.w || !image.h || image.w > PICTURE_SIDE || image.h > PICTURE_SIDE ||
        image.w * image.h > PICTURE_PIXELS) throw std::runtime_error("unsupported dimensions");
    ComPtr<IWICBitmapSource> source;
    check(WICConvertBitmapSource(GUID_WICPixelFormat32bppRGBA, frame.Get(), &source), "cannot convert to RGBA");
    const UINT bytes = 4 * image.w * image.h;
    image.rgba.resize(bytes);
    check(source->CopyPixels(nullptr, 4 * image.w, bytes, image.rgba.data()), "cannot decode pixels");
    return image;
}

void write(const wchar_t *path, UINT w, UINT h, const std::vector<float> &flow) {
    static_assert(sizeof(UINT) == 4 && sizeof(float) == 4);
    HANDLE file = CreateFileW(path, GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) throw std::runtime_error("cannot create output (use a new file)");
    auto put = [file](const void *p, DWORD size) {
        DWORD count;
        return WriteFile(file, p, size, &count, nullptr) && count == size;
    };
    const UINT size[] = {w, h};
    const bool ok = put("PIEH", 4) && put(size, sizeof size) && put(flow.data(), 8 * w * h);
    if (!CloseHandle(file) || !ok) {
        DeleteFileW(path);
        throw std::runtime_error("cannot write flow");
    }
}
} // namespace

int wmain(int argc, wchar_t **argv) try {
    if (argc != 4) {
        std::fprintf(stderr, "usage: studio-flow BEFORE AFTER NEW.flo\n");
        return 2;
    }
    Com com;
    ComPtr<IWICImagingFactory> wic;
    check(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&wic)),
          "cannot initialize WIC");
    const Image a = read(wic.Get(), argv[1]), b = read(wic.Get(), argv[2]);
    if (a.w != b.w || a.h != b.h) throw std::runtime_error("pictures must have the same size");
    std::vector<float> flow(2 * a.w * a.h);
    const int ok = ashen_picture_moved(a.rgba.data(), b.rgba.data(), a.w, a.h, flow.data());
    if (ashen_failed()) throw std::bad_alloc();
    if (!ok) throw std::runtime_error("motion estimation failed");
    write(argv[3], a.w, a.h, flow);
    return 0;
} catch (const std::bad_alloc &) {
    std::fprintf(stderr, "studio-flow: insufficient memory; try smaller pictures\n");
    return 1;
} catch (const std::exception &error) {
    std::fprintf(stderr, "studio-flow: %s\n", error.what());
    return 1;
}
