# NATIVE-QA-010 — RF sanitizer qualification

The frozen starting main is `6fdef202c39ebed61608a028f534b47a709be59c`
(tree `26a8e5f5b5770b2a8ce59e092abb1db3019b2d12`, native subtree
`36ca5df588d0941f729ca3cf236a8c682c259a13`). The only open PR at intake
was #382, an Ada IR audit with no overlapping files. QA-004 and QA-007
through QA-009 are historical evidence, not the current baseline. No IR,
production or public interface source is changed by QA-010.

## Fixture changes

- **RF job observations:** use the same mutex to destroy the vector storage
  as to update or observe the per-owner counters. The mock keeps its existing
  IDs, counters and notifications; there is no new reference to the provider.
  The C11 `rf-job-request-v2` abandonment case releases the observer pin,
  waits on the existing bounded quiescence probe, checks `RTLD_NOLOAD`, and
  requires exactly one C2 destruction and unload, in order after shutdown.
  The probe is not a join or a replacement for the QA-007 shutdown fence.
- **ProductRx guard pages:** the fixture now tests one byte via a self
  `process_vm_readv` and requires `-1/EFAULT`. Success or any other error
  fails. The five historical fault probes used an intentional volatile read
  in a child and required the kernel `SIGSEGV` wait status; sanitizer signal
  handling returned a different status. No page extent, protection,
  production callback read, release ordering, or regular/negative control
  assertion changes. Linux self-process memory read support is required for
  this mock test; a policy denial is not accepted as an inaccessible page.
- **Interval-event controls:** samples of the frozen GCC TSan process found
  work in the sanitizer's loader interceptors in the per-byte observer loop.
  The test now resolves the same accessor once per span and still compares
  every byte. The reference is scoped to a synchronous check, not kept
  through provider teardown. The repeat count and CTest timeout are unchanged.

The production QA-007 acceptance predicates, retention manifest, negative
control status checks and prior IR corrections are unchanged. This is
mock-provider qualification, not real-provider or hardware qualification.

Raw qualification evidence is retained under
`/home/zboll/git/ams-native-qa-010/build/qa010/log`.