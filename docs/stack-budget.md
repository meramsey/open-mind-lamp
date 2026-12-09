# ESP32-S3 stack budget

## Failure and correction

The optimized 0.3.0-dev.5 ELF reserved 2,240 bytes in `app_main`, 4,864 in
`Session::init`, and 4,144 in `recover_header_schema`. The footer reader's 4 KiB
array was inlined into `Session::init`; that frame remained live when the separate
header reader was called. These three frames alone required 11,248 bytes on an
8,192-byte main task, before cJSON, stdio, drivers or exception context. Native
UBSan does not model this target stack limit.

v0.3.0 retains the corrections validated on the Solo in 0.3.0-dev.6:
- Allocates one 4,096-byte nothrow/RAII recovery workspace, reused for both files
  and every record; frees it on all exits. Allocation failure leaves both records
  untouched and raw-exportable, uncommitted, with `recovery_unavailable`/`io_failed`.
- Separates the loop/render frame from startup with a non-inlined `run_lamp`.
- Passes diagnostic events by const reference, removing an approximately 784-byte
  duplicate from callers. The RAM ring owns the final copy; trace semantics remain
  unchanged.
- Uses one 2,049-byte static HTTP receive workspace. This is owned by the existing
  single HTTP server task, never retained by a request; cJSON owns copies of strings
  before the workspace is wiped/reused. Multiple parallel HTTP server tasks would
  require separate storage, not reuse of this assumption.
- Rejects persisted and HTTP JSON deeper than eight containers *before* cJSON
  parsing. This bounds parser and duplicate-key-validation recursion. Valid
  settings, Wi-Fi, Duo and schema-1/2 records retain the same formats.

## Optimized target measurements and sizing

The compiler uses ESP-IDF 6.1's Xtensa GCC 15.2.0, size optimization, no LTO.
`-fstack-usage` emits `.su` files; `-Wstack-usage=3072` is an error for application
code. The ELF checker also includes `$part$0` clones and literal-loaded calls;
checking only demangled function names would miss the large HTTP/stop bodies.

| Frame/path | Failed candidate | Corrected candidate |
|---|---:|---:|
| `app_main` | 2,240 | 208 |
| `Session::init` | 4,864 | 768 |
| `recover_header_schema` | 4,144 | 48 |
| Three-frame startup path | 11,248 | 1,024 |
| Startup including maximum duplicate-key depth | 11,536 | 1,312 |
| Diagnostic reset frame | 1,600 | 816 |
| Separate loop/render frame | included in app_main | 1,440 |

The largest **application-owned** main path is no longer recovery: it is the
recording I/O-failure/finalization path, at 3,584 bytes. We budget 3,072 additional
bytes for SDK/library dispatch, parser/stdio/driver work and interrupt context,
and require at least 25% of the configured main/HTTP stack to remain after both.
Thus the main requirement is `(3584 + 3072) / 0.75 = 8874.7` bytes; the next 1 KiB
allocation is **9,216 bytes**, leaving **2,560 bytes (27.8%)** of budgeted headroom.
This 1 KiB increase covers the reviewed runtime/error path, not the old 11 KiB bug.

| Task/callback | App path | SDK/dispatch allowance | Stack | Remaining budget |
|---|---:|---:|---:|---:|
| Main (including runtime error paths) | 3,584 | 3,072 | 9,216 | 2,560 |
| HTTP | 2,432 | 3,072 | 8,192 | 2,688 |
| System event handler | 64 | 1,024 | 2,304 | 1,216 |
| Reconnect timer callback | 32 | 1,536 | 3,584 | 2,016 |
| ESP-NOW receive/send callbacks | at most 112 | SDK-owned Wi-Fi task | SDK default | callback capped at 512 |

The allowance is a **reviewed budget, not a measured whole-SDK worst-case proof**.
For the pinned target, cJSON's optimized recursive `parse_value` frame is 64 bytes
and `print_value` 96 bytes; nine invocations (eight containers plus a leaf) take
576/864 bytes. Wrapper/string frames are 48–64 bytes; `snprintf`/`vsnprintf` and
`__dtoa_engine` frames are 112/96/160 bytes. A 2 KiB library/parser provision plus
1 KiB dispatch/driver/context provision is intentionally larger than these known
chains. ROM/proprietary Wi-Fi internals, libc callback chains, exceptional SDK
paths and all interrupt interleavings are not fully reconstructed by this tool.
Neither a static pass nor a brief hardware run proves every such path safe.

The event handler only updates state and schedules SDK work; the timer callback
calls `esp_wifi_connect`. Wi-Fi callbacks copy one small bounded message into a
queue or publish a completion flag; authentication runs in the main task, not the
Wi-Fi callback. There are no other application-created FreeRTOS tasks. IDF's
network, mDNS, USB and RMT tasks retain their upstream stack configuration.

## Regression gate and assumptions

Every normal `idf.py build` runs `tools/check-target-stack.py` on the optimized ELF
after linking and before the build can succeed. Its JSON report is a CI artifact.
It fails on oversized/unknown/dynamic application frames, insufficient budget,
missing task roots, new unreviewed indirect calls or unbounded application recursion.
The reviewed indirect calls are the existing stdio file-operation callbacks and
hardware-source/readiness calls. The only modeled reentrancy is JSON validation
(bounded depth) and the existing `Session::stop` I/O-failure reentry, whose
`stopping_` guard returns before another finalization. Changes to these assumptions
require reviewing the policy, not simply raising a limit.

The actual failed dev.5 ELF is rejected by the new gate. Repository tests include
its three exact frame sizes, clone/literal calls, budget versus mere fit, recursive
depth, unknown/dynamic frames and guarded finalization. Production recovery tests
cover valid legacy exports, repeated startup, allocation failure, corrupt/deep JSON,
and unchanged raw bytes. A private real legacy recording is checked locally only.

`/api/status.stack` reports main/HTTP configured stack sizes and minimum free stack
observed since task creation, in **bytes** (ESP-IDF semantics). Read these after
startup recovery, status/export traffic, normal rendering and permitted mode checks.
They are observed high-water measurements, not claims that every failure branch
was exercised. Physical validation must also check reset-free operation and the
preserved recording/settings before deployment is accepted.
