# NATIVE-QA-009 — Remaining IR concurrency qualification

## Scope and frozen baseline

`origin/main` was fetched at `c2695eebc2f95e8b1f35d652f59fc92fcc28c01c`
(tree `c39941a9147613714a2062fac91b8acfeb2b7043`, native tree
`713334d767f8b49b56136150487f609e9355f62e`). This includes NATIVE-QA-005
through NATIVE-QA-008 and PR #379. The only open PR against main at intake,
#380 (Rust Track detach outcomes), had no overlapping files. This task does
not qualify RF or real providers and does not change the native ABI, mock
provider, CMake registrations, or QA-007 shutdown predicates.

## Image Checkout — corrected test pointer-slot race

The old waiter loaded `receiver`, the global test slot that Close mutates by
`std::exchange`. Polling for the marker file is a progress witness, not a
C/pthread synchronization primitive for sharing that slot. The creator now
passes the handle **value** to `pthread_create`; the waiter never reads the
slot. The existing marker is written only after Receive has copied its own
graph reference and acquired the callback mutex. Close still overlaps that
already-entered Receive; the thread is joined only after Close. The test
still requires `AMS_MEL_STREAM_STOPPED`, no lease publication, and the same
callback release and provider unload ordering. No facade code changed.