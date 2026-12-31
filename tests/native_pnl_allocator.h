/* Test-only, single-threaded raw-buffer accounting. Not shipped in Gambit. */
#ifndef GAMBIT_PNL_ALLOCATOR_PROBE_H
#define GAMBIT_PNL_ALLOCATOR_PROBE_H
#include <cstdlib>
#include <stdexcept>

static long pnl_fail_at = -1;
static long pnl_attempts = 0, pnl_allocated = 0, pnl_freed = 0;
static void* pnl_pointers[8] = {};

static long pnl_probe_live() {
    long result = 0;
    for (void* pointer : pnl_pointers) if (pointer) ++result;
    return result;
}
static void pnl_probe_arm(long index) {
    if (pnl_probe_live()) throw std::runtime_error("probe still owns raw buffers");
    pnl_fail_at = index;
    pnl_attempts = pnl_allocated = pnl_freed = 0;
}
static void* pnl_probe_malloc(std::size_t bytes) {
    const long index = pnl_attempts++;
    if (index == pnl_fail_at) return nullptr;
    void* result = std::malloc(bytes);
    if (result) {
        for (void*& pointer : pnl_pointers) {
            if (!pointer) { pointer = result; ++pnl_allocated; return result; }
        }
        std::abort();
    }
    return result;
}
static void pnl_probe_free(void* value) {
    if (!value) return;
    for (void*& pointer : pnl_pointers) {
        if (pointer == value) {
            pointer = nullptr;
            ++pnl_freed;
            std::free(value);
            return;
        }
    }
    std::abort(); /* double/untracked free must fail the diagnostic */
}
static long pnl_probe_attempts() { return pnl_attempts; }
static long pnl_probe_allocated() { return pnl_allocated; }
static long pnl_probe_freed() { return pnl_freed; }
#endif
