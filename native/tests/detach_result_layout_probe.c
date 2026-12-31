#include <ams_mel/abi.h>

#include <stddef.h>
#include <stdio.h>

typedef ams_mel_ir_detach_result_v1 Result;
typedef ams_mel_ir_detach_observation Observation;
typedef ams_mel_status_t (*Close)(ams_mel_ir_stacked **, Result *, Observation **);
typedef ams_mel_status_t (*CloseC2)(ams_mel_ir_c2 **, Result *, Observation **);
typedef ams_mel_status_t (*CloseHealth)(ams_mel_ir_health **, Result *, Observation **);
typedef ams_mel_status_t (*Read)(const Observation *, uint32_t, Result *);
typedef ams_mel_status_t (*Drop)(Observation **);

_Static_assert(_Generic(&ams_mel_ir_stacked_close_with_result_v1, Close: 1, default: 0), "close");
_Static_assert(_Generic(&ams_mel_ir_c2_close_with_result_v1, CloseC2: 1, default: 0), "c2 close");
_Static_assert(_Generic(&ams_mel_ir_health_close_with_result_v1, CloseHealth: 1, default: 0), "health close");
typedef ams_mel_status_t (*CloseInstrumentation)(ams_mel_ir_instrumentation **, Result *,
                                                 ams_mel_ir_detach_observation **);
_Static_assert(_Generic(&ams_mel_ir_instrumentation_close_with_result_v1, CloseInstrumentation: 1,
                        default: 0), "instrumentation close");
typedef ams_mel_status_t (*CloseScheduling)(ams_mel_ir_scheduling **, Result *, Observation **);
_Static_assert(_Generic(&ams_mel_ir_scheduling_close_with_result_v1, CloseScheduling: 1,
                        default: 0), "scheduling close");
typedef ams_mel_status_t (*CloseTrack)(ams_mel_ir_track **, Result *, Observation **);
_Static_assert(_Generic(&ams_mel_ir_track_close_with_result_v1, CloseTrack: 1,
                        default: 0), "track close");
typedef ams_mel_status_t (*CloseImage)(ams_mel_ir_stream **, Result *, Observation **);
_Static_assert(_Generic(&ams_mel_ir_stream_close_with_result_v1, CloseImage: 1,
                        default: 0), "image close");
typedef ams_mel_status_t (*StopImage)(ams_mel_ir_stream *, Result *, Observation **);
_Static_assert(_Generic(&ams_mel_ir_stream_stop_with_result_v1, StopImage: 1,
                        default: 0), "image stop");
_Static_assert(_Generic(&ams_mel_ir_detach_observation_read_v1, Read: 1, default: 0), "read");
_Static_assert(_Generic(&ams_mel_ir_detach_observation_close_v1, Drop: 1, default: 0), "drop");
_Static_assert(sizeof(Result) == 20 && _Alignof(Result) == 4, "detach record layout");

int main(void)
{
    printf("%zu %zu %zu %zu %zu %zu %zu\n", sizeof(Result), _Alignof(Result),
           offsetof(Result, owner_disposition), offsetof(Result, detach_state),
           offsetof(Result, provider_return), offsetof(Result, cleanup_state),
           offsetof(Result, disable_failed));
    return 0;
}
