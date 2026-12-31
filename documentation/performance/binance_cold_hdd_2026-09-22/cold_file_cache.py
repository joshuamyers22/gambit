"""macOS-only file-cache controls and physical-device observation for benchmarks.

Only a read-only mapping of the selected regular file is invalidated. No global
cache purge, file write, hardware-cache command or administrator privilege is used.
"""

from __future__ import annotations

import ctypes
import os
import plistlib
import stat
import subprocess
import sys
import time


def file_cache(path, *, invalidate=False):
    if sys.platform != "darwin":
        raise RuntimeError("file-cache validation requires macOS")
    libc = ctypes.CDLL(None, use_errno=True)
    libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int,
                          ctypes.c_int, ctypes.c_int, ctypes.c_longlong]
    libc.mmap.restype = ctypes.c_void_p
    libc.mincore.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
    libc.msync.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
    libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    started = time.perf_counter()
    fd = os.open(path, os.O_RDONLY)
    address = None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size <= 0:
            raise ValueError("cache control requires a nonempty regular file")
        page_size = os.sysconf("SC_PAGE_SIZE")
        pages = (info.st_size + page_size - 1) // page_size
        # macOS PROT_READ=1, MAP_SHARED=1, MS_SYNC=16, MS_INVALIDATE=2.
        address = libc.mmap(None, info.st_size, 1, 1, fd, 0)
        if address == ctypes.c_void_p(-1).value:
            address = None
            raise OSError(ctypes.get_errno(), "mmap failed")
        residency = (ctypes.c_ubyte * pages)()

        def resident():
            if libc.mincore(address, info.st_size, residency) != 0:
                raise OSError(ctypes.get_errno(), "mincore failed")
            return sum(bool(value & 1) for value in residency)

        before = resident()
        if invalidate and libc.msync(address, info.st_size, 18) != 0:
            raise OSError(ctypes.get_errno(), "file-cache invalidation failed")
        after = resident()
        if invalidate and after:
            raise RuntimeError(f"cache invalidation left {after} resident pages")
        return dict(bytes=info.st_size, page_size=page_size, pages=pages,
                    resident_before=before, resident_after=after,
                    method="read-only mmap + msync(MS_SYNC|MS_INVALIDATE) + mincore"
                    if invalidate else "read-only mmap + mincore",
                    seconds=time.perf_counter() - started)
    finally:
        if address is not None:
            libc.munmap(address, info.st_size)
        os.close(fd)


def disk_counters(entry_id):
    result = subprocess.run(["/usr/sbin/ioreg", "-r", "-c", "IOBlockStorageDriver", "-a"],
                            check=True, capture_output=True, timeout=10)
    nodes = plistlib.loads(result.stdout)
    matches = [node for node in nodes if node.get("IORegistryEntryID") == entry_id]
    if len(matches) != 1:
        raise RuntimeError("physical HDD counter identity is missing or ambiguous")
    values = matches[0]["Statistics"]
    return {key: int(values[key]) for key in
            ("Bytes (Read)", "Bytes (Write)", "Operations (Read)", "Operations (Write)",
             "Errors (Read)", "Errors (Write)", "Retries (Read)", "Retries (Write)")}


def delta(before, after):
    result = {key: after[key] - value for key, value in before.items()}
    if any(value < 0 for value in result.values()):
        raise RuntimeError("physical disk counters reset during observation")
    return result


class StorageProbe:
    """Replay boundary observation; kernel cache state is independently checked."""

    def __init__(self, source, mode, entry_id):
        self.source, self.mode, self.entry_id = source, mode, entry_id
        before = disk_counters(entry_id)
        time.sleep(.5)
        self.quiet_delta = delta(before, disk_counters(entry_id))
        if self.quiet_delta["Bytes (Read)"] > 1048576 or self.quiet_delta["Bytes (Write)"] > 1048576:
            raise RuntimeError("HDD background activity exceeded the pretrial screen")
        self.cache = file_cache(source, invalidate=mode == "cold")
        if mode == "warm" and self.cache["resident_after"] != self.cache["pages"]:
            raise RuntimeError("warm control is not fully resident")
        self.before = disk_counters(entry_id)

    def finish(self, projected_bytes, replay_seconds):
        if projected_bytes <= 0 or replay_seconds <= 0:
            raise ValueError("invalid storage measurement boundary")
        changes = delta(self.before, disk_counters(self.entry_id))
        errors = sum(changes[key] for key in changes if key.startswith(("Errors", "Retries")))
        physical = changes["Bytes (Read)"]
        # Cold starts must reach the physical device for the projected payload;
        # warm controls must show negligible physical reads. Counters are device-
        # wide, so writes/background checks and residency are also retained.
        read_gate = (physical >= .95 * projected_bytes if self.mode == "cold"
                     else physical <= max(1048576, .01 * projected_bytes))
        return dict(mode=self.mode, disk_entry_id=self.entry_id, cache_before=self.cache,
                    cache_after=file_cache(self.source), quiet_delta=self.quiet_delta,
                    counter_before=self.before, counter_delta=changes,
                    projected_compressed_bytes=projected_bytes,
                    device_read_mb_per_replay_second=physical / replay_seconds / 1e6,
                    cache_and_io_gate=bool(read_gate and not errors and changes["Bytes (Write)"] <= 1048576),
                    hardware_cache="uncontrolled; OS-cache-cold, not power-on/spin-up cold")
