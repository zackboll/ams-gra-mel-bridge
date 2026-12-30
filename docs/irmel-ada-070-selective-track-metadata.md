# IRMEL-ADA-070 — Selective Track metadata

`AMS.MEL.IR.Track.Metadata.Open` accepts a `Metadata_Selection`, an array of
Boolean indexed by the existing `Metadata_Kind`. Both overloads default to 16
events. The public example in `docs/examples/src/track_metadata.adb` uses the
selective overload:

```ada
Consumer : Metadata.Metadata_Channel :=
  Metadata.Open
    (Channel,
     Queue_Capacity => 3,
     Selection =>
       [Metadata.IRST_Track_Report_Event | Metadata.Request_System_Track_Data_Event => True,
        others => False]);
```

## Registration contract

| Family (registration order) | Mask bit | Legacy `Open` | Selective `Open` |
| --- | ---: | --- | --- |
| `IRSTTrackReport` | 1 | Required; any refusal fails | Register only when selected |
| `CandidateObjectMessage` | 2 | Register only when advertised; any refusal fails | Reject selection before registration if unadvertised |
| `RequestSystemTrackData` | 4 | Attempt; tolerate only `NotSupported` | Attempt only when selected; `NotSupported` fails |
| `CandidateObjectPreProcMessage` | 8 | Attempt; tolerate only `NotSupported` | Attempt only when selected; `NotSupported` fails |

The pinned `TrackChannel.h` requires providers that support tracking to
implement the report registration (`@RequiredIfTrack`), requires candidate
registration when the detection condition applies
(`@RequiredIfDetectCandidateObjects`), and marks request and PreProc
registration `@Optional`. Those are provider obligations, not instructions to
consumers to subscribe. There is no cross-registration prerequisite in the
pin. All 15 nonempty subsets work when the selected callbacks are available;
a successful subset subscription does not validate any unselected callback.
Track attach and its capability checks are unchanged. PreProc availability
is determined by its registration result, not inferred from a capability enum.

Empty selections, unknown C mask bits and an explicitly selected unadvertised
candidate do not consume the single attempt shared by both overloads. Once
admitted, Open stops on the first fatal refusal, exception or allocation
failure. It publishes no owner and stops retained callbacks from copying or
enqueueing new payloads. The provider has no unregister operation. Legacy
family-specific refusal messages and status mapping remain unchanged;
selective optional `NotSupported` reports the affected family and refusal in
the diagnostic (`AMS_MEL_PROVIDER_FAILED`; Ada `Provider_Error`).

## Ownership and reentry

One counted Track claim spans registration, with the queue active before the
first provider call and no lifecycle lock held across provider code. A
provider-reentrant Close consumes the Track handle but cannot detach or release
the provider during registration. Open uses local state, skips subsequent
registrations if closed, discards the temporary provider reference before
finishing the claim and does not publish an owner. The existing detach
observation reports whether deferred cleanup succeeded or retained the graph
after refusal. A registration error takes precedence over cleanup failure.
Public callers still serialize Track owner operations except for competing
metadata opens with separate output storage in C.

The same bounded FIFO, drop-incoming policy, counters, deep copies and draining
rules apply. A standalone Disable followed by Enable preserves the registration
and queue. Image candidate and PreProc owners, inherited ChannelCommsTestRep,
and outbound TrackDataUpdate and SystemTrackDataResponse remain independent.

## ABI and provider boundary

Compared with exact main `3112ba704a4cc6e77c2be2fe1d8de6a4269ce487`, tree
`96b047face6e51bb2779d105064eea8ccf778e25`, the tests-disabled native build has
408 → 409 versioned functions. The only addition is
`ams_mel_ir_track_metadata_open_v2@@AMS_MEL_0.1`; none were removed. No
existing record, signature or SONAME (`libams_mel_c.so.0`) changed. Python
ctypes and Rust sys mirror the ABI; Python and safe Rust APIs are unchanged.

The pinned Squall `b1015728f904c799fa0c07489fce48e78f67845f` attach switch
supports Image, C2 and HealthStatus, not Track. The SDK-free GigE pin used
by IRMEL-ADA-069, `452075e33399ff80089dcd83515b2d09d35363a9`, also rejects
Track before attachment. Qualification uses the repository mock provider.
No positive real-provider or hardware Track qualification is claimed; vendor
pins, upstream interfaces and companion providers were not changed.

The four upstream registrations already have bindings. This is scoped source
revalidation only: no semantic coverage or qualification-tier change. Ada IR
remains 76/84 complete operations (7 partial, 1 missing), 114/117 complete
representations and 56/56 complete inherited exposures.
