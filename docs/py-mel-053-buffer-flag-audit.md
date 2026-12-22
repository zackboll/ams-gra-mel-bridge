# PY-MEL-053 — Python IR `BufferFlag` representation audit

The pinned IR MEL declaration is `enum class BufferFlag : std::uint32_t`
in `include/irmel/library/irmel-types/CommonIR_MEL.h:419` at upstream commit
`8d9224519f12b44e0b28815755c56a32a28d24a0`, tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`, blob
`0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`. The pinned inventory defines
exactly these public facets and no nested value dependency or sentinel:

| Facet ID | Pinned alternative | Implicit uint32 value | C ABI constant | Canonical Python member |
| --- | --- | ---: | --- | --- |
| `2e9c2f7521bb997b73ec` | `Host` | 0 | `AMS_MEL_IR_BUFFER_HOST` | `BufferFlag.HOST` |
| `45fcdb52b0e44c6c252b` | `GPU` | 1 | `AMS_MEL_IR_BUFFER_GPU` | `BufferFlag.GPU` |
| `9e510555ce8b3efb1d0c` | `RDMA` | 2 | `AMS_MEL_IR_BUFFER_RDMA` | `BufferFlag.RDMA` |

PY-MEL-044 introduced the public enum and exercised all three alternatives,
but did not qualify the representation. The prior name-only branch of the
Python facet checker did not prove pinned numeric correspondence or bind the
mapping to exact source scopes. The existing `getFlags` operation and its
mock regressions supply the carrier and conversion evidence; no Buffer
operation or neighboring representation is reclassified.

The audit checks the canonical `IntEnum`, maps each pinned alternative to an
actual member assignment, resolves the ctypes declaration and C ABI constant,
checks the exact discriminant and pinned order, and attests the carrier's
reconstruction scope. It adds a narrow static dialect (simple public integer
members, direct reviewed native constants, fixed `range(n)` unpacking), not a
Python evaluator. It retains the independent declaration, export, evidence
lineage and coverage-report checks. Ordinary Python class data currently lives
in `@context`; `export:`, `decl:`, `cabi:` and method units are used where
available. Dataclass, Rust, Ada and native audit behavior is unchanged.

The values describe bookkeeping only. They do not establish GPU allocation,
device-memory access, RDMA transport, access to provider addresses or
qualification with a commercial provider or real hardware.
