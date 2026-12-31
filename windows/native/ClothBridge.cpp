// Windows DLL boundary for the unmodified Studio City 2.2 solver.
#define ashen_cloth step_unchecked
#include "Cloth.cpp"
#undef ashen_cloth

extern "C" int ashen_cloth_abi() { return 2; }
extern "C" void ashen_cloth(const ClothStep *input) noexcept try {
    ashen_dispatch::failed() = false;
    step_unchecked(input);
} catch (...) {
    if (input->touch) ashen_cloth_forget(input->touch->kept);
    ashen_dispatch::failed() = true;
}
