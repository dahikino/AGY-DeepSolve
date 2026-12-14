# Domain Pack — Systems, Storage, Native Code & CLIs (Rust / C / C++ / Go)

Load this pack **only** when working on systems software, storage engines, filesystems, native binaries, CLIs, or cross-OS libraries.

## 1. Crash Consistency, Persistence & Storage Engines
- **Fsync & Parent Directory Durability**: Atomic write-temp-rename is *not* crash-durable unless temp file data is fsynced *before* rename and the parent directory is fsynced *after* rename.
- **WAL / Journal Write vs. Replay Symmetry**: Validate state transitions at `append` time using the exact same rules enforced at recovery/replay time. Never let compaction retain stale reset/intent markers that roll back newer committed state on the next command.
- **No Swallowed Persistence Errors**: Ban silent error discarding (`let _ =`, `.ok()`, ignored `int` return codes) on WAL append, compaction, fsync, lock release, or atomic metadata updates.
- **Deterministic Simulation & Fault Injection**: Keep core state machines I/O-free and deterministic where feasible; inject intentional bugs (skipped replay, dropped barrier, torn write, reordered flush) to prove the test harness catches real regressions.

## 2. Cross-OS & Filesystem Boundaries
- **Windows**:
  - `FlushFileBuffers` (`File::sync_all`) fails with `ERROR_ACCESS_DENIED` on read-only handles (open read-write if syncing).
  - Open file handles block unlink/rename operations.
  - Default main thread stack is **1 MiB** — huge unboxed `async` futures or deep recursive frames trigger `STATUS_STACK_OVERFLOW` (box large futures or configure linker stack size).
  - `CTRL_CLOSE_EVENT` has a hard ~5s OS kill deadline: flush local state/WAL and release local locks *before* slow network teardown.
  - Win32 reserved filenames (`CON`, `NUL`, `AUX`, `PRN`, `COM1..9`, `LPT1..9`) and path-length / symlink privileges.
- **macOS (APFS) & Windows (NTFS)**: Case-insensitive filesystems cause collisions on sibling paths, case-only renames, symlinks, and pattern matching (`core.ignorecase`).
- **POSIX / NFS**: Exclusive lock files (`flock` / `fcntl`) may require `O_RDWR` open modes; handle `EINTR` / short reads & writes.

## 3. Memory, UTF-8 & Resource Bounds
- **UTF-8 Slicing**: Ban raw byte-index slicing (`&s[..k]`, `&s[k..]`) on unvalidated UTF-8 strings; test multi-byte characters (`é`, `€`, CJK) straddling indices `1..8`.
- **Bounded Memory & Fallible Allocation**: Reject untrusted length prefixes / array counts *before* allocating buffers; stream large blobs instead of buffering entire files in RAM; audit O(N) clones inside hot loops.
- **Concurrency & Signals**: Verify raw-mode terminal input loops (`enable_raw_mode` disables `ISIG` so `Ctrl+C` arrives as `0x03` bytes, not `SIGINT`); propagate cancellation tokens to *every* subcommand and blocking I/O call.
