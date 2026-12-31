#ifndef AMS_MEL_ABI_H
#define AMS_MEL_ABI_H

#include <stddef.h>
#include <stdint.h>

/* This is our experimental C ABI, not an upstream MEL/provider version. */
#define AMS_MEL_ABI_VERSION_MAJOR UINT32_C(0)
#define AMS_MEL_ABI_VERSION_MINOR UINT32_C(1)

typedef int32_t ams_mel_status_t;
#define AMS_MEL_OK               INT32_C(0)
#define AMS_MEL_INVALID_ARGUMENT INT32_C(1)
#define AMS_MEL_LIBRARY_LOAD_FAILED INT32_C(2)
#define AMS_MEL_SYMBOL_NOT_FOUND    INT32_C(3)
#define AMS_MEL_FACTORY_FAILED      INT32_C(4)
#define AMS_MEL_INITIALIZATION_FAILED INT32_C(5)
#define AMS_MEL_PROVIDER_EXCEPTION  INT32_C(6)
#define AMS_MEL_BUFFER_TOO_SMALL    INT32_C(7)
#define AMS_MEL_INTERNAL_ERROR      INT32_C(8)
#define AMS_MEL_TIMEOUT             INT32_C(9)
#define AMS_MEL_STREAM_STOPPED      INT32_C(10)
#define AMS_MEL_PROVIDER_FAILED     INT32_C(11)
#define AMS_MEL_COMMAND_REJECTED    INT32_C(12)
#define AMS_MEL_RESOURCE_EXHAUSTED  INT32_C(13)

#if defined(_WIN32)
#  if defined(AMS_MEL_BUILDING_LIBRARY)
#    define AMS_MEL_API __declspec(dllexport)
#  else
#    define AMS_MEL_API __declspec(dllimport)
#  endif
#elif defined(__GNUC__) || defined(__clang__)
#  define AMS_MEL_API __attribute__((visibility("default")))
#else
#  define AMS_MEL_API
#endif

#ifdef __cplusplus
#  define AMS_MEL_NOEXCEPT noexcept
extern "C" {
#else
#  define AMS_MEL_NOEXCEPT
#endif

/* In-process ABI value record; never serialize its raw bytes as a wire format.
 * The layout is fixed for this versioned type. Do not append fields to it.
 */
typedef struct ams_mel_abi_version_v1 {
    uint32_t major;
    uint32_t minor;
} ams_mel_abi_version_v1;

typedef struct ams_mel_session ams_mel_session;
/* Standalone, unregistered provider Buffer backed by zero-initialized bridge
 * host storage. Serialize handle lifetime (including close) with all uses;
 * operations on a live handle are internally serialized. Never calls release.
 * Flags are bookkeeping only: GPU/RDMA do not change the host allocation. */
typedef struct ams_mel_ir_buffer ams_mel_ir_buffer;
typedef uint32_t ams_mel_ir_buffer_flag_t;
#define AMS_MEL_IR_BUFFER_HOST UINT32_C(0)
#define AMS_MEL_IR_BUFFER_GPU UINT32_C(1)
#define AMS_MEL_IR_BUFFER_RDMA UINT32_C(2)
#define AMS_MEL_IR_BUFFER_IMAGE_NULL UINT32_C(0)
#define AMS_MEL_IR_BUFFER_IMAGE_IN_STORAGE UINT32_C(1)
#define AMS_MEL_IR_BUFFER_IMAGE_OUTSIDE_STORAGE UINT32_C(2)
/* No pointer or image layout is exposed. image_location classifies only the
 * starting address, not an accessible image span. provider_size/context are
 * actual provider getters, not substituted initialization values. */
typedef struct ams_mel_ir_buffer_info_v1 {
    uint64_t storage_size;
    int64_t initialized_context;
    int64_t provider_size;
    int64_t provider_context;
    uint32_t buffer_address_matches;
    uint32_t image_location;
} ams_mel_ir_buffer_info_v1;

#define AMS_MEL_IR_BUFFER_ADDRESS_NULL UINT32_C(0)
#define AMS_MEL_IR_BUFFER_ADDRESS_IN_STORAGE UINT32_C(1)
#define AMS_MEL_IR_BUFFER_ADDRESS_OUTSIDE_STORAGE UINT32_C(2)
/* Independent, pointer-free observations of the two provider starting
 * addresses. Offsets are zero-based bytes from the original host allocation,
 * strictly less than its size when IN_STORAGE, and zero otherwise. A one-past
 * address is OUTSIDE_STORAGE. No span, alignment or access is established. */
typedef struct ams_mel_ir_buffer_addresses_v1 {
    uint64_t buffer_offset;
    uint64_t image_offset;
    uint32_t buffer_location;
    uint32_t image_location;
} ams_mel_ir_buffer_addresses_v1;
/* init/getFlags publish the exact upstream Return in provider_return; UINT32_MAX
 * means no Return was obtained (including exception). Void setters have only
 * bridge status. All outputs are committed only on success except Return/count.
 * get_flags copies a fresh vector each call, preserves order/duplicates, writes
 * required count even on BUFFER_TOO_SMALL, and never publishes partial flags.
 * NULL flags with capacity zero is a count query. Empty lists are valid.
 * Storage spans allow zero length at capacity; NULL requires zero length.
 * Close is idempotent. Extra provider shared ownership fails Close and retains
 * the handle/graph for retry; do not discard it as proof of cleanup. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_buffer_open(
    ams_mel_session *session, uint64_t size, int64_t context,
    ams_mel_ir_buffer **output, uint32_t *provider_return,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_buffer_get_info(
    ams_mel_ir_buffer *buffer, ams_mel_ir_buffer_info_v1 *output,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Refuses active or unresolved registration or outstanding provider shared
 * ownership. Does not touch output on failure; the value survives Close. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_buffer_observe_addresses_v1(
    ams_mel_ir_buffer *buffer, ams_mel_ir_buffer_addresses_v1 *output,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_buffer_get_flags(
    ams_mel_ir_buffer *buffer, ams_mel_ir_buffer_flag_t *flags, size_t capacity,
    size_t *count, uint32_t *provider_return,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_buffer_set_flags(
    ams_mel_ir_buffer *buffer, const ams_mel_ir_buffer_flag_t *flags, size_t count,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_buffer_add_flag(
    ams_mel_ir_buffer *buffer, ams_mel_ir_buffer_flag_t flag,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_buffer_read_storage(
    ams_mel_ir_buffer *buffer, uint64_t offset, uint8_t *bytes, size_t count,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_buffer_write_storage(
    ams_mel_ir_buffer *buffer, uint64_t offset, const uint8_t *bytes, size_t count,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_buffer_close(
    ams_mel_ir_buffer **buffer,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Zero preserves unlimited asynchronous RequestFor admission. */
typedef struct ams_mel_session_options_v1 {
    uint32_t max_async_requests;
} ams_mel_session_options_v1;
typedef struct ams_mel_ir_stream ams_mel_ir_stream;
typedef struct ams_mel_ir_image_checkout ams_mel_ir_image_checkout;
typedef struct ams_mel_ir_image_checkout_lease ams_mel_ir_image_checkout_lease;
/* Opaque notifications only: no header, address, size, format or sample view.
 * Cumulative saturating counters include rejected/null callbacks and releases
 * after receiver closure. Read before closing the receiver. */
typedef struct ams_mel_ir_image_checkout_counters_v1 {
    uint64_t callbacks_received;
    uint64_t checkouts_accepted;
    uint64_t queue_overflow;
    uint64_t callbacks_rejected;
    uint64_t releases_succeeded;
    uint64_t releases_uncertain;
} ams_mel_ir_image_checkout_counters_v1;
/* One-shot installation on an Attached control-only Image, before first Start.
 * queue_capacity and max_checkouts are positive; queue_capacity <= max_checkouts.
 * max_checkouts bounds queued + leased HOLD owners, not overlapping release
 * generations. Preallocates max_checkouts + 2 HOLD, deferred and uncertain slots;
 * excess deliveries are rejected/released or conservatively retained. No pool
 * of image buffers is allocated. Creation slots must contain NULL and remain
 * unchanged on failure. No additional provider listener is installed.
 *
 * Externally serialize public handle admission/destruction. One Receive at a
 * time. Close may overlap an already-entered Receive (which captures its own
 * graph); no new operation may begin on that handle once Close starts. Leases
 * and channel Disable may run independently. Timeout is not cancellation.
 * Receiver Close stops admission, wakes waiters and drains queued wrappers;
 * live leases survive it. Neither Close disables/unregisters/detaches.
 * Lease Close consumes the handle even on failure, never retries release, and
 * reports actual provider Return separately (UINT32_MAX if none obtained).
 * Uncertain release permanently retains wrapper/storage/provider graph. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_checkout_open(
    ams_mel_ir_stream *image, size_t queue_capacity, size_t max_checkouts,
    ams_mel_ir_image_checkout **output,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_checkout_receive(
    ams_mel_ir_image_checkout *receiver, uint32_t timeout_ms,
    ams_mel_ir_image_checkout_lease **output,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_checkout_get_counters(
    const ams_mel_ir_image_checkout *receiver, ams_mel_ir_image_checkout_counters_v1 *output,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_checkout_close(
    ams_mel_ir_image_checkout **receiver,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_checkout_lease_close(
    ams_mel_ir_image_checkout_lease **lease, uint32_t *provider_return,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Observations of this close only. Refusal/exception does not establish that
 * the provider took back ownership. UNCERTAIN means no provider result was
 * obtained and a hand-back could not be established. */
#define AMS_MEL_IR_RELEASE_NO_OPERATION UINT32_C(0)
#define AMS_MEL_IR_RELEASE_SUCCEEDED UINT32_C(1)
#define AMS_MEL_IR_RELEASE_REFUSED UINT32_C(2)
#define AMS_MEL_IR_RELEASE_EXCEPTION UINT32_C(3)
#define AMS_MEL_IR_RELEASE_UNCERTAIN UINT32_C(4)
#define AMS_MEL_IR_RELEASE_CLEANUP_NOT_OBSERVED UINT32_C(0)
#define AMS_MEL_IR_RELEASE_CLEANUP_DEFERRED UINT32_C(1)
#define AMS_MEL_IR_RELEASE_CLEANUP_SUCCEEDED UINT32_C(2)
#define AMS_MEL_IR_RELEASE_CLEANUP_FAILED UINT32_C(3)
typedef struct ams_mel_ir_release_result_v1 {
    uint32_t release_kind;
    uint32_t has_provider_return; /* exactly 0 or 1 */
    uint32_t provider_return;     /* exact Return when present; otherwise zero */
    uint32_t image_cleanup;       /* not a Session shutdown status */
} ams_mel_ir_release_result_v1;
/* Non-OK reports local ABI rejection, leaving the lease and result unchanged.
 * OK publishes an observation and consumes a non-null lease even on provider
 * failure; a null lease gives NO_OPERATION. Checkout lease closure does not
 * run Image cleanup (always NOT_OBSERVED). No retry or delayed notification. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_checkout_lease_close_v1(
    ams_mel_ir_image_checkout_lease **lease, ams_mel_ir_release_result_v1 *result,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
typedef struct ams_mel_ir_frame_snapshot ams_mel_ir_frame_snapshot;
typedef struct ams_mel_ir_image_release_observer ams_mel_ir_image_release_observer;

#define AMS_MEL_IR_IMAGE_RELEASE_OWNED_COPY UINT32_C(1)
#define AMS_MEL_IR_IMAGE_RELEASE_SNAPSHOT_CLEANUP UINT32_C(2)
#define AMS_MEL_IR_IMAGE_RELEASE_CALLBACK_REJECTED UINT32_C(3)
#define AMS_MEL_IR_IMAGE_RELEASE_MALFORMED UINT32_C(4)
#define AMS_MEL_IR_IMAGE_RELEASE_QUEUE_OVERFLOW UINT32_C(5)
#define AMS_MEL_IR_IMAGE_RELEASE_ADMISSION_STOPPED UINT32_C(6)
#define AMS_MEL_IR_IMAGE_RELEASE_QUEUE_DRAIN UINT32_C(7)
#define AMS_MEL_IR_IMAGE_RELEASE_LEASE_FINALIZED UINT32_C(8)

typedef struct ams_mel_ir_image_release_event_v1 {
    uint32_t reason;
    uint32_t attempted; /* Exactly 0 or 1; a null delivery is NO_OPERATION. */
    ams_mel_ir_release_result_v1 result; /* Image cleanup is always NOT_OBSERVED. */
} ams_mel_ir_image_release_event_v1;

/* One live observer per ordinary Image (including control-only Image).
 * Open on a live handle; capacity must be positive and output must contain
 * NULL. Failure leaves output unchanged. No provider calls or registrations.
 * Poll removes the oldest published value; TIMEOUT means currently empty and
 * leaves event untouched. Both OK and TIMEOUT write the cumulative number of
 * dropped incoming observations (saturates at UINT64_MAX). Poll never waits
 * for a record. Only automatic outcomes published while subscribed are kept;
 * ordering is publication order, not callback arrival order. External callers
 * must serialize operations on each public observer handle. The observer owns
 * only data and remains readable after Image/Session close. Close discards the
 * queue, clears the handle (NULL is idempotent), and does not affect returns. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_release_observer_open_v1(
    ams_mel_ir_stream *image, size_t capacity,
    ams_mel_ir_image_release_observer **output) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_release_observer_poll_v1(
    ams_mel_ir_image_release_observer *observer, ams_mel_ir_image_release_event_v1 *event,
    uint64_t *lost) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_release_observer_close_v1(
    ams_mel_ir_image_release_observer **observer) AMS_MEL_NOEXCEPT;

/* Automatic-return entry points for language binding cleanup. Snapshot reason
 * must be OWNED_COPY, SNAPSHOT_CLEANUP or LEASE_FINALIZED. Checkout finalization
 * always uses LEASE_FINALIZED. A null owner is idempotent; provider failure does
 * not prevent consumption. These do not replay an explicit close result. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_frame_snapshot_return_v1(
    ams_mel_ir_frame_snapshot **snapshot, uint32_t reason) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_checkout_lease_finalize_v1(
    ams_mel_ir_image_checkout_lease **lease) AMS_MEL_NOEXCEPT;
typedef struct ams_mel_ir_image_metadata ams_mel_ir_image_metadata;
typedef struct ams_mel_ir_image_metadata_event ams_mel_ir_image_metadata_event;
typedef struct ams_mel_ir_navigation_request ams_mel_ir_navigation_request;
typedef uint32_t ams_mel_ir_image_flag_t;
#define AMS_MEL_IR_IMAGE_FLAG_SCAN_FIRST UINT32_C(0)
#define AMS_MEL_IR_IMAGE_FLAG_SCAN_LAST UINT32_C(1)
#define AMS_MEL_IR_IMAGE_FLAG_STARE_SNAPSHOT UINT32_C(2)
#define AMS_MEL_IR_IMAGE_FLAG_STARE_ROLLING UINT32_C(3)
#define AMS_MEL_IR_IMAGE_RESERVED13 UINT32_C(2)
typedef struct ams_mel_ir_c2 ams_mel_ir_c2;
typedef struct ams_mel_ir_mode_request ams_mel_ir_mode_request;
typedef struct ams_mel_ir_return_request ams_mel_ir_return_request;
typedef struct ams_mel_ir_track_list_request ams_mel_ir_track_list_request;
typedef struct ams_mel_ir_channel_comms_request ams_mel_ir_channel_comms_request;
typedef struct ams_mel_ir_channel_capability ams_mel_ir_channel_capability;
typedef struct ams_mel_ir_capability_list ams_mel_ir_capability_list;
/* Task 032B1: a WEAK common Channel view of an existing typed family owner
 * (C2, Image stream, Health, Instrumentation, Track, or Scheduling). It is not a provider
 * Channel attachment, not a strong owner, and not a replacement for the typed
 * owner. See ams_mel_ir_channel_from_c2. */
typedef struct ams_mel_ir_channel ams_mel_ir_channel;
typedef struct ams_mel_ir_channel_comms_metadata ams_mel_ir_channel_comms_metadata;
typedef struct ams_mel_ir_c2_metadata ams_mel_ir_c2_metadata;
typedef struct ams_mel_ir_c2_metadata_event ams_mel_ir_c2_metadata_event;
typedef struct ams_mel_ir_health ams_mel_ir_health;
typedef struct ams_mel_ir_health_metadata ams_mel_ir_health_metadata;
typedef struct ams_mel_ir_health_metadata_event ams_mel_ir_health_metadata_event;
/* IRMEL-ADA-002: opt-in @Optional NUC_TempData owner, opened independently
 * from an Image stream or a Health channel, and its copied event. */
typedef struct ams_mel_ir_nuc_metadata ams_mel_ir_nuc_metadata;
typedef struct ams_mel_ir_nuc_event ams_mel_ir_nuc_event;
/* IRMEL-ADA-003: one asynchronous CameraCommand request type shared by the
 * independent C2Channel and ImageChannel sends, plus the opt-in Image
 * CameraCommandResp metadata owner and its copied event. */
typedef struct ams_mel_ir_camera_command_request ams_mel_ir_camera_command_request;
typedef struct ams_mel_ir_camera_response_metadata ams_mel_ir_camera_response_metadata;
typedef struct ams_mel_ir_camera_response_event ams_mel_ir_camera_response_event;
/* IRMEL-ADA-004: asynchronous C2 CameraProtectCmd request, plus the opt-in
 * C2 CameraProtectCmdResp metadata owner and its copied event. */
typedef struct ams_mel_ir_camera_protect_request ams_mel_ir_camera_protect_request;
typedef struct ams_mel_ir_camera_protect_metadata ams_mel_ir_camera_protect_metadata;
typedef struct ams_mel_ir_camera_protect_event ams_mel_ir_camera_protect_event;
/* IRMEL-ADA-009: opt-in @Optional Image OpticalDistortionMap owner, opened
 * independently from an Image stream, and its deep-copied event. */
typedef struct ams_mel_ir_image_odm_metadata ams_mel_ir_image_odm_metadata;
typedef struct ams_mel_ir_image_odm_event ams_mel_ir_image_odm_event;
/* IRMEL-ADA-010: opt-in @RequiredIfLOSQuaternion Image LineOfSightQuaternion
 * owner, opened independently from an Image stream, and its copied event. */
typedef struct ams_mel_ir_image_los_quaternion_metadata ams_mel_ir_image_los_quaternion_metadata;
typedef struct ams_mel_ir_image_los_quaternion_event ams_mel_ir_image_los_quaternion_event;
typedef struct ams_mel_ir_instrumentation ams_mel_ir_instrumentation;
typedef struct ams_mel_ir_instrumentation_request ams_mel_ir_instrumentation_request;
typedef struct ams_mel_ir_instrumentation_metadata ams_mel_ir_instrumentation_metadata;
typedef struct ams_mel_ir_instrumentation_metadata_event
    ams_mel_ir_instrumentation_metadata_event;
/* Conditionally required Track channel (@RequiredIfTrack) owner. This release
 * implements channel ownership/lifecycle (Open, Enable, ChannelCapability,
 * Close) plus exactly the @RequiredIfTrack IRSTTrackReport metadata callback
 * and the @RequiredIfTrackUpdate TrackDataUpdate send. SystemTrackDataResponse
 * is not implemented. */
typedef struct ams_mel_ir_track ams_mel_ir_track;
/* Required StackedImage channel ownership only, without stack acquisition. */
typedef struct ams_mel_ir_stacked ams_mel_ir_stacked;
typedef struct ams_mel_ir_stack_header ams_mel_ir_stack_header;
/* IRMEL-ADA-011: conditionally required (@RequiredIfIRSTTrackTasking)
 * SchedulingChannel owner. This release implements the channel
 * ownership/lifecycle foundation (Open, Enable, ChannelCapability, Close), the
 * inherited common Channel view, (IRMEL-ADA-012) the opt-in ExecuteTaskAck
 * metadata callback and (IRMEL-ADA-013) the opt-in TaskExecutingRep metadata
 * callback only. No Scheduling exec or send and no other Scheduling metadata
 * registration exists; no task submission payload or task request owner. */
typedef struct ams_mel_ir_scheduling ams_mel_ir_scheduling;
/* IRMEL-ADA-012: opt-in Scheduling ExecuteTaskAck owner, opened independently
 * from a Scheduling owner, and its copied event. */
typedef struct ams_mel_ir_scheduling_execute_task_ack_metadata
    ams_mel_ir_scheduling_execute_task_ack_metadata;
typedef struct ams_mel_ir_scheduling_execute_task_ack_event
    ams_mel_ir_scheduling_execute_task_ack_event;
/* IRMEL-ADA-013: opt-in Scheduling TaskExecutingRep owner, opened
 * independently of (and never implied by) the ExecuteTaskAck owner, and its
 * copied event. */
typedef struct ams_mel_ir_scheduling_task_executing_metadata
    ams_mel_ir_scheduling_task_executing_metadata;
typedef struct ams_mel_ir_scheduling_task_executing_event
    ams_mel_ir_scheduling_task_executing_event;
typedef struct ams_mel_ir_scheduling_schedule_created_metadata
    ams_mel_ir_scheduling_schedule_created_metadata;
typedef struct ams_mel_ir_scheduling_schedule_created_event
    ams_mel_ir_scheduling_schedule_created_event;
typedef struct ams_mel_ir_scheduling_update_track_list_metadata
    ams_mel_ir_scheduling_update_track_list_metadata;
typedef struct ams_mel_ir_scheduling_update_track_list_event
    ams_mel_ir_scheduling_update_track_list_event;
typedef struct ams_mel_ir_scheduling_task_events_metadata
    ams_mel_ir_scheduling_task_events_metadata;
typedef struct ams_mel_ir_scheduling_task_events_event
    ams_mel_ir_scheduling_task_events_event;
typedef struct ams_mel_ir_scheduling_scan_performance_metadata
    ams_mel_ir_scheduling_scan_performance_metadata;
typedef struct ams_mel_ir_scheduling_scan_performance_event
    ams_mel_ir_scheduling_scan_performance_event;
/* Owns public consumption of the retained IRSTTrackReport callback queue. The
 * callback-accessible state itself belongs to the Track channel, not to this
 * wrapper, because upstream provides no unregister operation. */
typedef struct ams_mel_ir_track_metadata ams_mel_ir_track_metadata;
typedef struct ams_mel_ir_track_metadata_event ams_mel_ir_track_metadata_event;
/* Owns one asynchronous TrackChannel::send(TrackDataUpdate)
 * (@RequiredIfTrackUpdate) outcome. It owns a shared terminal completion state
 * and never a raw ams_mel_ir_track pointer, so it remains valid independently
 * of the public Track and Session owners. */
typedef struct ams_mel_ir_track_update_request ams_mel_ir_track_update_request;
/* Opaque owner of one asynchronous send(SystemTrackDataResponse) outcome
 * (@Optional). It is a deliberately distinct public type from the
 * TrackDataUpdate request, because the two carry different upstream semantics;
 * the TrackDataUpdate request type is never reused under a System-response
 * name. Like that request it owns a shared terminal completion state and never
 * a raw ams_mel_ir_track pointer. */
typedef struct ams_mel_ir_track_system_response_request
    ams_mel_ir_track_system_response_request;

typedef uint32_t ams_mel_ir_channel_type_t;
#define AMS_MEL_IR_CHANNEL_IRST_TRACK UINT32_C(0)
#define AMS_MEL_IR_CHANNEL_IRST_IMAGE UINT32_C(1)
#define AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL UINT32_C(2)
#define AMS_MEL_IR_CHANNEL_SCHEDULING UINT32_C(3)
#define AMS_MEL_IR_CHANNEL_HEALTH_AND_STATUS UINT32_C(4)
#define AMS_MEL_IR_CHANNEL_INSTRUMENTATION UINT32_C(5)
#define AMS_MEL_IR_CHANNEL_STACKED_IMAGE UINT32_C(6)
#define AMS_MEL_IR_CHANNEL_RESERVED_1 UINT32_C(7)
#define AMS_MEL_IR_CHANNEL_RESERVED_2 UINT32_C(8)
typedef uint32_t ams_mel_ir_mfa_mode_t;
#define AMS_MEL_IR_MFA_MODE_UNUSED UINT32_C(0)
#define AMS_MEL_IR_MFA_MODE_TASK_SCHED UINT32_C(1)
#define AMS_MEL_IR_MFA_MODE_SCAN_VOLUME_SCHED UINT32_C(2)
#define AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED UINT32_C(3)
typedef uint32_t ams_mel_ir_mfa_state_t;
/* RF Admin uses the identical published Common MEL MFA_State domain. */
typedef ams_mel_ir_mfa_state_t ams_mel_rf_mfa_state_t;
#define AMS_MEL_IR_MFA_STATE_NOT_SET UINT32_C(0)
#define AMS_MEL_IR_MFA_STATE_UNKNOWN UINT32_C(1)
#define AMS_MEL_IR_MFA_STATE_NOT_INSTALLED UINT32_C(2)
#define AMS_MEL_IR_MFA_STATE_OFF UINT32_C(3)
#define AMS_MEL_IR_MFA_STATE_PRE_INITIALIZATION UINT32_C(4)
#define AMS_MEL_IR_MFA_STATE_INITIALIZATION UINT32_C(5)
#define AMS_MEL_IR_MFA_STATE_STANDBY UINT32_C(6)
#define AMS_MEL_IR_MFA_STATE_OPERATE UINT32_C(7)
#define AMS_MEL_IR_MFA_STATE_OPERATE_RX_ONLY UINT32_C(8)
#define AMS_MEL_IR_MFA_STATE_OPERATE_TX_ONLY UINT32_C(9)
#define AMS_MEL_IR_MFA_STATE_MAINTENANCE UINT32_C(10)
#define AMS_MEL_IR_MFA_STATE_CALIBRATION UINT32_C(11)
#define AMS_MEL_IR_MFA_STATE_INITIATED_BIT UINT32_C(12)
#define AMS_MEL_IR_MFA_STATE_SHUTDOWN UINT32_C(13)
#define AMS_MEL_IR_MFA_STATE_DEGRADED UINT32_C(14)
#define AMS_MEL_IR_MFA_STATE_MAX_EXCLUSIVE UINT32_C(15)
typedef uint32_t ams_mel_state_transition_status_t;
#define AMS_MEL_STATE_TRANSITION_NOT_SET UINT32_C(0)
#define AMS_MEL_STATE_TRANSITION_NOT_TRANSITIONING UINT32_C(1)
#define AMS_MEL_STATE_TRANSITION_SHUTTING_DOWN UINT32_C(2)
#define AMS_MEL_STATE_TRANSITION_TRANSITIONING UINT32_C(3)
typedef uint32_t ams_mel_component_state_t;
#define AMS_MEL_COMPONENT_STATE_NOT_SET UINT32_C(0)
#define AMS_MEL_COMPONENT_STATE_UNKNOWN UINT32_C(1)
#define AMS_MEL_COMPONENT_STATE_NOT_INSTALLED UINT32_C(2)
#define AMS_MEL_COMPONENT_STATE_OFF UINT32_C(3)
#define AMS_MEL_COMPONENT_STATE_INITIALIZING UINT32_C(4)
#define AMS_MEL_COMPONENT_STATE_OPERATIONAL UINT32_C(5)
#define AMS_MEL_COMPONENT_STATE_DEGRADED UINT32_C(6)
#define AMS_MEL_COMPONENT_STATE_DISABLED UINT32_C(7)
#define AMS_MEL_COMPONENT_STATE_FAULTED UINT32_C(8)
typedef uint32_t ams_mel_temperature_state_t;
#define AMS_MEL_TEMPERATURE_STATE_NOT_SET UINT32_C(0)
#define AMS_MEL_TEMPERATURE_STATE_UNDER_TEMP UINT32_C(1)
#define AMS_MEL_TEMPERATURE_STATE_NORMAL UINT32_C(2)
#define AMS_MEL_TEMPERATURE_STATE_OVER_TEMP_WARNING UINT32_C(3)
#define AMS_MEL_TEMPERATURE_STATE_OVER_TEMP_DEGRADED UINT32_C(4)
#define AMS_MEL_TEMPERATURE_STATE_OVER_TEMP_SHUTDOWN UINT32_C(5)
typedef uint32_t ams_mel_ir_failure_t;
#define AMS_MEL_IR_FAILURE_NA UINT32_C(0)
#define AMS_MEL_IR_FAILURE_CRITICAL UINT32_C(1)
#define AMS_MEL_IR_FAILURE_MAJOR UINT32_C(2)
#define AMS_MEL_IR_FAILURE_PARAMETRIC UINT32_C(3)
#define AMS_MEL_IR_FAILURE_INFORMATIONAL UINT32_C(4)
#define AMS_MEL_IR_FAILURE_AVAILABLE UINT32_C(5)
#define AMS_MEL_IR_FAILURE_NOT_PRESENT UINT32_C(6)
typedef uint32_t ams_mel_ir_csci_mode_t;
#define AMS_MEL_IR_CSCI_MODE_UNKNOWN UINT32_C(0)
#define AMS_MEL_IR_CSCI_MODE_UNUSED UINT32_C(1)
#define AMS_MEL_IR_CSCI_MODE_INITIALIZATION UINT32_C(2)
#define AMS_MEL_IR_CSCI_MODE_MAINTENANCE UINT32_C(3)
#define AMS_MEL_IR_CSCI_MODE_IDLE UINT32_C(4)
#define AMS_MEL_IR_CSCI_MODE_OPERATIONAL UINT32_C(5)
#define AMS_MEL_IR_CSCI_MODE_VSA UINT32_C(6)
#define AMS_MEL_IR_CSCI_MODE_QUICK_LOOK UINT32_C(7)
#define AMS_MEL_IR_CSCI_MODE_TRACK UINT32_C(8)
#define AMS_MEL_IR_CSCI_MODE_IMAGING UINT32_C(9)
#define AMS_MEL_IR_CSCI_MODE_NOISE UINT32_C(10)
typedef uint32_t ams_mel_security_event_kind_t;
#define AMS_MEL_SECURITY_EVENT_NONE UINT32_C(0)
#define AMS_MEL_SECURITY_EVENT_AUTHENTICATION UINT32_C(1)
#define AMS_MEL_SECURITY_EVENT_INTEGRITY UINT32_C(2)
#define AMS_MEL_SECURITY_EVENT_FILE_MANAGEMENT UINT32_C(3)
#define AMS_MEL_SECURITY_EVENT_KEY_MANAGEMENT UINT32_C(4)
#define AMS_MEL_SECURITY_EVENT_SYSTEM UINT32_C(5)
#define AMS_MEL_SECURITY_EVENT_SANITIZATION UINT32_C(6)
typedef uint32_t ams_mel_security_outcome_t;
#define AMS_MEL_SECURITY_OUTCOME_NOT_SET UINT32_C(0)
#define AMS_MEL_SECURITY_OUTCOME_FAILURE UINT32_C(1)
#define AMS_MEL_SECURITY_OUTCOME_SUCCESS UINT32_C(2)
typedef uint32_t ams_mel_security_severity_t;
#define AMS_MEL_SECURITY_SEVERITY_NOT_SET UINT32_C(0)
#define AMS_MEL_SECURITY_SEVERITY_CRITICAL UINT32_C(1)
#define AMS_MEL_SECURITY_SEVERITY_ERROR UINT32_C(2)
#define AMS_MEL_SECURITY_SEVERITY_INFORMATIONAL UINT32_C(3)
#define AMS_MEL_SECURITY_SEVERITY_WARNING UINT32_C(4)
typedef uint32_t ams_mel_security_category_t;
typedef uint32_t ams_mel_ir_coord_frame_ref_t;
#define AMS_MEL_IR_COORD_FRAME_INERTIAL UINT32_C(0)
#define AMS_MEL_IR_COORD_FRAME_AIRCRAFT UINT32_C(1)
typedef uint32_t ams_mel_ir_degradation_method_t;
#define AMS_MEL_IR_DEGRADATION_CAPACITY UINT32_C(0)
#define AMS_MEL_IR_DEGRADATION_VOLUME UINT32_C(1)
#define AMS_MEL_IR_DEGRADATION_RANGE UINT32_C(2)
#define AMS_MEL_IR_DEGRADATION_REVISIT UINT32_C(3)
typedef uint32_t ams_mel_ir_return_t;
#define AMS_MEL_IR_RETURN_SUCCESS UINT32_C(0)
#define AMS_MEL_IR_RETURN_BAD_POINTER UINT32_C(1)
#define AMS_MEL_IR_RETURN_FAIL UINT32_C(2)
#define AMS_MEL_IR_RETURN_NOT_SUPPORTED UINT32_C(3)
#define AMS_MEL_IR_RETURN_NOT_IMPLEMENTED UINT32_C(4)
typedef uint32_t ams_mel_error_code_t;
#define AMS_MEL_ERROR_NONE UINT32_C(0)
#define AMS_MEL_ERROR_INVALID_ID UINT32_C(1)
#define AMS_MEL_ERROR_INVALID_STATE UINT32_C(2)
#define AMS_MEL_ERROR_INVALID_PARAMETERS UINT32_C(3)
#define AMS_MEL_ERROR_INSUFFICIENT_PERMISSIONS UINT32_C(4)
#define AMS_MEL_ERROR_INSUFFICIENT_RESOURCES UINT32_C(5)
#define AMS_MEL_ERROR_INSUFFICIENT_LOCAL_RESOURCES UINT32_C(6)
#define AMS_MEL_ERROR_INSUFFICIENT_REMOTE_RESOURCES UINT32_C(7)
#define AMS_MEL_ERROR_UNSUPPORTED UINT32_C(8)
typedef uint32_t ams_mel_ir_pixel_format_t;
#define AMS_MEL_IR_PIXEL_MONO UINT32_C(0)
#define AMS_MEL_IR_PIXEL_RGB UINT32_C(1)
#define AMS_MEL_IR_PIXEL_BAYER UINT32_C(2)
typedef uint32_t ams_mel_ir_sensor_type_t;
#define AMS_MEL_IR_SENSOR_UNSPECIFIED UINT32_C(0)
#define AMS_MEL_IR_SENSOR_GIMBAL_HORIZONTAL UINT32_C(1)
#define AMS_MEL_IR_SENSOR_GIMBAL_VERTICAL UINT32_C(2)
#define AMS_MEL_IR_SENSOR_GIMBAL_ROTATION UINT32_C(3)
#define AMS_MEL_IR_SENSOR_STEP_STARE UINT32_C(4)
typedef uint32_t ams_mel_ir_band_type_t;
#define AMS_MEL_IR_BAND_INVALID UINT32_C(0)
#define AMS_MEL_IR_BAND_MULTIBAND UINT32_C(1)
#define AMS_MEL_IR_BAND_IR_FAR UINT32_C(2)
#define AMS_MEL_IR_BAND_IR_NEAR UINT32_C(3)
#define AMS_MEL_IR_BAND_IR_LONGWAVE UINT32_C(4)
#define AMS_MEL_IR_BAND_IR_MIDWAVE UINT32_C(5)
#define AMS_MEL_IR_BAND_IR_SHORTWAVE UINT32_C(6)
#define AMS_MEL_IR_BAND_VISIBLE_WHITE UINT32_C(7)
#define AMS_MEL_IR_BAND_VISIBLE_RED UINT32_C(8)
#define AMS_MEL_IR_BAND_VISIBLE_GREEN UINT32_C(9)
#define AMS_MEL_IR_BAND_VISIBLE_BLUE UINT32_C(10)
#define AMS_MEL_IR_BAND_UVA UINT32_C(11)
#define AMS_MEL_IR_BAND_UVB UINT32_C(12)
#define AMS_MEL_IR_BAND_UVC UINT32_C(13)
#define AMS_MEL_IR_BAND_UV_VACUUM UINT32_C(14)
typedef uint32_t ams_mel_ir_coordinate_system_type_t;
#define AMS_MEL_IR_COORDINATE_LLA UINT32_C(0)
#define AMS_MEL_IR_COORDINATE_ECEF UINT32_C(1)
#define AMS_MEL_IR_COORDINATE_NED_PLATFORM UINT32_C(2)
#define AMS_MEL_IR_COORDINATE_NED_SENSOR UINT32_C(3)
typedef uint32_t ams_mel_ir_channel_metadata_capability_t;
#define AMS_MEL_IR_METADATA_BAD_PIXEL_LIST UINT32_C(0)
#define AMS_MEL_IR_METADATA_OPTICAL_DISTORTION_MAP UINT32_C(1)
#define AMS_MEL_IR_METADATA_LF_STATUS UINT32_C(2)
#define AMS_MEL_IR_METADATA_LINE_OF_SIGHT_REPORT UINT32_C(3)
#define AMS_MEL_IR_METADATA_LINE_OF_SIGHT_QUATERNION UINT32_C(4)
#define AMS_MEL_IR_METADATA_LINE_OF_SIGHT_EULER UINT32_C(5)
#define AMS_MEL_IR_METADATA_MFA_STATUS UINT32_C(6)
#define AMS_MEL_IR_METADATA_MFA_STATUS_DETAILED UINT32_C(7)
#define AMS_MEL_IR_METADATA_BIT_CONFIGURATION UINT32_C(8)
#define AMS_MEL_IR_METADATA_COMMAND_STATUS UINT32_C(9)
#define AMS_MEL_IR_METADATA_BIT_STATUS UINT32_C(10)
#define AMS_MEL_IR_METADATA_CANDIDATE_OBJECT_MESSAGE UINT32_C(11)
#define AMS_MEL_IR_METADATA_TASK_EXECUTING_REP UINT32_C(12)
#define AMS_MEL_IR_METADATA_SUBSYSTEM_STATUS_RESP UINT32_C(13)
#define AMS_MEL_IR_METADATA_EXECUTE_TASK_ACK UINT32_C(14)
#define AMS_MEL_IR_METADATA_SCHED_CREATED_REP UINT32_C(15)
#define AMS_MEL_IR_METADATA_IRST_TRACK_REPORT UINT32_C(16)
#define AMS_MEL_IR_METADATA_CHANNEL_COMMS_TEST_REP UINT32_C(17)
#define AMS_MEL_IR_METADATA_CAMERA_COMMAND_RESP UINT32_C(18)
#define AMS_MEL_IR_METADATA_CAMERA_PROTECT_CMD_RESP UINT32_C(19)
#define AMS_MEL_IR_METADATA_INSTRUMENTATION_REPORT UINT32_C(20)
#define AMS_MEL_IR_METADATA_NAVIGATION_REPORT_RESP UINT32_C(21)
#define AMS_MEL_IR_METADATA_REQUEST_SYSTEM_TRACK_DATA UINT32_C(22)
#define AMS_MEL_IR_METADATA_UPDATE_TRACK_LIST_RESPONSE UINT32_C(23)
#define AMS_MEL_IR_METADATA_LOS_3D_KINEMATICS_TYPE UINT32_C(24)
#define AMS_MEL_IR_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE UINT32_C(25)
#define AMS_MEL_IR_METADATA_TASK_EVENTS UINT32_C(26)
#define AMS_MEL_IR_METADATA_SCAN_PERFORMANCE_REPORT UINT32_C(27)
#define AMS_MEL_IR_METADATA_RESERVED_3 UINT32_C(28)
#define AMS_MEL_IR_METADATA_RESERVED_5 UINT32_C(29)
#define AMS_MEL_IR_METADATA_RESERVED_9 UINT32_C(30)
#define AMS_MEL_IR_METADATA_RESERVED_10 UINT32_C(31)
typedef uint32_t ams_mel_ir_image_type_t;
#define AMS_MEL_IR_IMAGE_STARING UINT32_C(0)
#define AMS_MEL_IR_IMAGE_SCANNING UINT32_C(1)
typedef uint32_t ams_mel_ir_image_flip_t;
#define AMS_MEL_IR_FLIP_NONE UINT32_C(0)
#define AMS_MEL_IR_FLIP_VERTICAL UINT32_C(1)
#define AMS_MEL_IR_FLIP_HORIZONTAL UINT32_C(2)
#define AMS_MEL_IR_FLIP_BOTH UINT32_C(3)

typedef uint32_t ams_mel_ir_c2_metadata_kind_t;
#define AMS_MEL_IR_C2_METADATA_COMMAND_STATUS UINT32_C(1)
#define AMS_MEL_IR_C2_METADATA_BIT_CONFIGURATION UINT32_C(2)
#define AMS_MEL_IR_C2_METADATA_BIT_STATUS UINT32_C(3)
#define AMS_MEL_IR_C2_METADATA_CHANNEL_COMMS_TEST UINT32_C(4)
typedef uint32_t ams_mel_ir_image_metadata_kind_t;
/* Append future Image metadata kinds without changing BadPixelList. */
#define AMS_MEL_IR_IMAGE_METADATA_BAD_PIXEL_LIST UINT32_C(1)
#define AMS_MEL_IR_IMAGE_METADATA_LINE_OF_SIGHT_REPORT UINT32_C(2)
#define AMS_MEL_IR_IMAGE_METADATA_LINE_OF_SIGHT_EULER UINT32_C(3)
#define AMS_MEL_IR_IMAGE_METADATA_NAVIGATION_RESPONSE UINT32_C(4)
typedef uint32_t ams_mel_ir_bad_pixel_reason_t;
#define AMS_MEL_IR_BAD_PIXEL_REASON_UNKNOWN UINT32_C(0)
typedef uint32_t ams_mel_ir_command_state_t;
#define AMS_MEL_IR_COMMAND_NOT_SET UINT32_C(0)
#define AMS_MEL_IR_COMMAND_RECEIVED UINT32_C(1)
#define AMS_MEL_IR_COMMAND_ACCEPTED UINT32_C(2)
#define AMS_MEL_IR_COMMAND_REJECTED UINT32_C(3)
#define AMS_MEL_IR_COMMAND_CANCELLED UINT32_C(4)
typedef uint32_t ams_mel_ir_cannot_comply_t;
#define AMS_MEL_IR_CANNOT_COMPLY_NOT_SET UINT32_C(0)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ATTEMPTS UINT32_C(1)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ENDURANCE UINT32_C(2)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_CLASSIFICATION UINT32_C(3)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_FOR_FOV_LIMIT UINT32_C(4)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_GATING UINT32_C(5)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_MANEUVER_LIMIT UINT32_C(6)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_OP UINT32_C(7)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_OCCLUSION UINT32_C(8)
#define AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_RANGE UINT32_C(9)
#define AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_PERFORMANCE UINT32_C(10)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_RF UINT32_C(11)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ROUTE UINT32_C(12)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_SAFETY UINT32_C(13)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_TARGET_ANGLE UINT32_C(14)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_TIME UINT32_C(15)
#define AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_SYSTEM UINT32_C(16)
#define AMS_MEL_IR_CANNOT_COMPLY_INFEASIBLE_ROUTE UINT32_C(17)
#define AMS_MEL_IR_CANNOT_COMPLY_MISSION_EVENT UINT32_C(18)
#define AMS_MEL_IR_CANNOT_COMPLY_STATE_OR_SETTINGS UINT32_C(19)
#define AMS_MEL_IR_CANNOT_COMPLY_STATE_OR_SETTINGS_CHANGE UINT32_C(20)
#define AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_UNAVAILABLE UINT32_C(21)
#define AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_FAULT UINT32_C(22)
#define AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_CONFLICT UINT32_C(23)
#define AMS_MEL_IR_CANNOT_COMPLY_SUBSYSTEM_UNAVAILABLE UINT32_C(24)
#define AMS_MEL_IR_CANNOT_COMPLY_SUBSYSTEM_FAULT UINT32_C(25)
#define AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_FAULT UINT32_C(26)
#define AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_PRECEDENCE UINT32_C(27)
#define AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_UNAVAILABLE UINT32_C(28)
#define AMS_MEL_IR_CANNOT_COMPLY_INSUFFICIENT_RESOURCES UINT32_C(29)
#define AMS_MEL_IR_CANNOT_COMPLY_RANKING UINT32_C(30)
#define AMS_MEL_IR_CANNOT_COMPLY_WEATHER UINT32_C(31)
#define AMS_MEL_IR_CANNOT_COMPLY_INELIGIBLE_CONTROL_SOURCE UINT32_C(32)
#define AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_PREDECESSOR UINT32_C(33)
#define AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_ALL_OR_NOTHING UINT32_C(34)
#define AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_EITHER_OR UINT32_C(35)
#define AMS_MEL_IR_CANNOT_COMPLY_INIT_CRITERIA_NOT_MET UINT32_C(36)
#define AMS_MEL_IR_CANNOT_COMPLY_UNKNOWN_ID UINT32_C(37)
#define AMS_MEL_IR_CANNOT_COMPLY_INVALID_INPUT_PARAMETER UINT32_C(38)
#define AMS_MEL_IR_CANNOT_COMPLY_INPUT_OTHER UINT32_C(39)
#define AMS_MEL_IR_CANNOT_COMPLY_MDF_ACTIVATION_ERROR UINT32_C(40)
#define AMS_MEL_IR_CANNOT_COMPLY_MULTIPLE UINT32_C(41)
#define AMS_MEL_IR_CANNOT_COMPLY_CANCELLED UINT32_C(42)
#define AMS_MEL_IR_CANNOT_COMPLY_OTHER UINT32_C(43)
#define AMS_MEL_IR_CANNOT_COMPLY_UNKNOWN UINT32_C(44)
#define AMS_MEL_IR_CANNOT_COMPLY_ABORTED UINT32_C(45)
#define AMS_MEL_IR_CANNOT_COMPLY_ALIGNMENT_MANEUVER UINT32_C(46)
typedef uint32_t ams_mel_bit_control_interface_t;
#define AMS_MEL_BIT_CONTROL_NOT_SET UINT32_C(0)
#define AMS_MEL_BIT_CONTROL_SUBSYSTEM_BIT_COMMAND UINT32_C(1)
#define AMS_MEL_BIT_CONTROL_SUBSYSTEM_STATE_COMMAND UINT32_C(2)
#define AMS_MEL_BIT_CONTROL_SUBSYSTEM_INITIATED UINT32_C(3)
typedef uint32_t ams_mel_bit_result_t;
#define AMS_MEL_BIT_RESULT_NOT_SET UINT32_C(0)
#define AMS_MEL_BIT_RESULT_PASS UINT32_C(1)
#define AMS_MEL_BIT_RESULT_FAIL UINT32_C(2)
#define AMS_MEL_BIT_RESULT_INTERRUPTED UINT32_C(3)
#define AMS_MEL_BIT_RESULT_NOT_TESTED UINT32_C(4)
typedef uint32_t ams_mel_fault_severity_t;
#define AMS_MEL_FAULT_SEVERITY_NOT_SET UINT32_C(0)
#define AMS_MEL_FAULT_SEVERITY_NOMINAL UINT32_C(1)
#define AMS_MEL_FAULT_SEVERITY_CAUTION UINT32_C(2)
#define AMS_MEL_FAULT_SEVERITY_WARNING UINT32_C(3)
#define AMS_MEL_FAULT_SEVERITY_FAILED UINT32_C(4)
typedef uint32_t ams_mel_fault_state_t;
#define AMS_MEL_FAULT_STATE_NOT_SET UINT32_C(0)
#define AMS_MEL_FAULT_STATE_SET UINT32_C(1)
#define AMS_MEL_FAULT_STATE_CLEARED UINT32_C(2)
#define AMS_MEL_FAULT_STATE_UNKNOWN UINT32_C(3)

typedef struct ams_mel_string_view_v1 {
    const char *data;
    size_t size;
} ams_mel_string_view_v1;

typedef struct ams_mel_u32_span_v1 {
    const uint32_t *data;
    size_t size;
} ams_mel_u32_span_v1;

typedef struct ams_mel_u64_span_v1 {
    const uint64_t *data;
    size_t size;
} ams_mel_u64_span_v1;

typedef struct ams_mel_u8_span_v1 {
    const uint8_t *data;
    size_t size;
} ams_mel_u8_span_v1;

typedef struct ams_mel_string_view_span_v1 {
    const ams_mel_string_view_v1 *data;
    size_t size;
} ams_mel_string_view_span_v1;

typedef struct ams_mel_ir_scan_type_v1 {
    uint32_t continuous_scan;
    uint32_t returning;
    uint32_t agile_scan;
} ams_mel_ir_scan_type_v1;

typedef struct ams_mel_ir_scan_param_v1 {
    uint32_t elevation_defined_with_range_and_altitude;
    double center_az_rad;
    double center_el_rad;
    ams_mel_ir_coord_frame_ref_t center_frame_ref_el;
    ams_mel_ir_coord_frame_ref_t center_frame_ref_az;
    double scan_width_rad;
    double scan_height_rad;
    ams_mel_ir_scan_type_v1 scan_type;
    uint32_t scan_id;
    double scan_rate_rad_per_second;
    double preferred_revisit_interval_seconds;
    double required_revisit_interval_seconds;
    uint32_t max_range_of_interest_m;
    uint32_t min_range_of_interest_m;
    uint32_t elevation_scan_center_altitude_m;
    uint32_t elevation_scan_center_range_m;
    ams_mel_ir_degradation_method_t degradation_method;
} ams_mel_ir_scan_param_v1;

typedef struct ams_mel_ir_mode_command_v1 {
    uint32_t command_id;
    ams_mel_ir_mfa_state_t state;
    ams_mel_ir_mfa_mode_t mode;
    ams_mel_ir_scan_param_v1 scan_parameters;
} ams_mel_ir_mode_command_v1;

typedef struct ams_mel_ir_bit_command_v1 {
    uint32_t command_id;
    ams_mel_u32_span_v1 initiate_bit_ids;
    ams_mel_u32_span_v1 cancel_bit_ids;
    ams_mel_string_view_span_v1 clear_fault_codes;
} ams_mel_ir_bit_command_v1;

typedef struct ams_mel_ir_config_set_command_v1 {
    uint32_t command_id;
    int64_t system_time_ns;
    ams_mel_string_view_v1 config;
} ams_mel_ir_config_set_command_v1;

typedef struct ams_mel_uci_id_v1 {
    uint8_t uuid[16];
    ams_mel_string_view_v1 descriptive_label;
} ams_mel_uci_id_v1;

#define AMS_MEL_DECLARE_SPAN(name, element) \
    typedef struct name { const element *data; size_t size; } name
AMS_MEL_DECLARE_SPAN(ams_mel_uci_id_span_v1, ams_mel_uci_id_v1);

typedef struct ams_mel_ir_command_status_v1 {
    uint32_t command_id;
    ams_mel_ir_command_state_t state;
    ams_mel_ir_cannot_comply_t reason_id;
    ams_mel_string_view_v1 reason_description;
} ams_mel_ir_command_status_v1;
typedef struct ams_mel_bit_type_v1 {
    ams_mel_uci_id_v1 bit_id;
    ams_mel_bit_control_interface_t accepted_interface;
    ams_mel_string_view_span_v1 bit_item_names;
    ams_mel_uci_id_span_v1 subsystem_component_ids;
    int64_t expected_duration_ns;
} ams_mel_bit_type_v1;
AMS_MEL_DECLARE_SPAN(ams_mel_bit_type_span_v1, ams_mel_bit_type_v1);
typedef struct ams_mel_bit_configuration_v1 {
    ams_mel_bit_type_span_v1 bit_types;
} ams_mel_bit_configuration_v1;
typedef struct ams_mel_active_bit_v1 {
    ams_mel_uci_id_v1 bit_id;
    int64_t estimated_completion_time_ns;
    double estimated_percent_complete;
} ams_mel_active_bit_v1;
AMS_MEL_DECLARE_SPAN(ams_mel_active_bit_span_v1, ams_mel_active_bit_v1);
typedef struct ams_mel_completed_bit_item_v1 {
    ams_mel_string_view_v1 bit_item_name;
    ams_mel_bit_result_t result;
    ams_mel_string_view_v1 fail_reason;
} ams_mel_completed_bit_item_v1;
AMS_MEL_DECLARE_SPAN(ams_mel_completed_bit_item_span_v1, ams_mel_completed_bit_item_v1);
typedef struct ams_mel_completed_bit_v1 {
    ams_mel_uci_id_v1 bit_id;
    int64_t time_tag_ns;
    ams_mel_bit_result_t result;
    ams_mel_string_view_v1 fail_reason;
    ams_mel_completed_bit_item_span_v1 bit_items;
} ams_mel_completed_bit_v1;
AMS_MEL_DECLARE_SPAN(ams_mel_completed_bit_span_v1, ams_mel_completed_bit_v1);
typedef struct ams_mel_fault_data_v1 {
    ams_mel_string_view_v1 key, value, format, units;
} ams_mel_fault_data_v1;
AMS_MEL_DECLARE_SPAN(ams_mel_fault_data_span_v1, ams_mel_fault_data_v1);
typedef struct ams_mel_fault_ambiguity_group_v1 {
    ams_mel_uci_id_span_v1 diagnostic_test_ids;
    ams_mel_uci_id_span_v1 component_ids;
} ams_mel_fault_ambiguity_group_v1;
AMS_MEL_DECLARE_SPAN(ams_mel_fault_ambiguity_group_span_v1, ams_mel_fault_ambiguity_group_v1);
typedef struct ams_mel_fault_v1 {
    ams_mel_uci_id_v1 fault_id;
    ams_mel_fault_severity_t severity;
    ams_mel_fault_state_t state;
    ams_mel_fault_data_span_v1 fault_data;
    int64_t detection_time_ns;
    ams_mel_string_view_v1 fault_code;
    ams_mel_string_view_v1 fault_description;
    ams_mel_uci_id_span_v1 component_ids;
    ams_mel_fault_ambiguity_group_span_v1 ambiguity_groups;
} ams_mel_fault_v1;
AMS_MEL_DECLARE_SPAN(ams_mel_fault_span_v1, ams_mel_fault_v1);
typedef struct ams_mel_bit_status_v1 {
    ams_mel_active_bit_span_v1 active_bits;
    ams_mel_completed_bit_span_v1 completed_bits;
    ams_mel_fault_span_v1 faults;
} ams_mel_bit_status_v1;
typedef struct ams_mel_ir_channel_comms_test_report_v1 {
    uint32_t command_id;
    uint32_t request_id;
} ams_mel_ir_channel_comms_test_report_v1;
typedef struct ams_mel_ir_c2_metadata_event_v1 {
    ams_mel_ir_c2_metadata_kind_t kind;
    ams_mel_ir_command_status_v1 command_status;
    ams_mel_bit_configuration_v1 bit_configuration;
    ams_mel_bit_status_v1 bit_status;
    ams_mel_ir_channel_comms_test_report_v1 channel_comms_test;
} ams_mel_ir_c2_metadata_event_v1;
typedef struct ams_mel_ir_bad_pixel_v1 {
    uint32_t row;
    uint32_t column;
    ams_mel_ir_bad_pixel_reason_t reason;
} ams_mel_ir_bad_pixel_v1;
AMS_MEL_DECLARE_SPAN(ams_mel_ir_bad_pixel_span_v1, ams_mel_ir_bad_pixel_v1);
typedef struct ams_mel_ir_bad_pixel_list_v1 {
    uint32_t reported_size;
    uint32_t reported_count;
    ams_mel_ir_bad_pixel_span_v1 pixels;
} ams_mel_ir_bad_pixel_list_v1;
typedef struct ams_mel_euler_v1 { double roll, pitch, yaw; } ams_mel_euler_v1;
typedef struct ams_mel_ir_az_el_v1 {
    double azimuth_rad;
    double elevation_rad;
} ams_mel_ir_az_el_v1;
typedef struct ams_mel_ir_line_of_sight_report_v1 {
    int64_t system_time_ns;
    ams_mel_ir_az_el_v1 pointing_angle;
    ams_mel_ir_az_el_v1 pointing_angle_rates;
    uint8_t at_speed;
    uint8_t in_tolerance;
    ams_mel_euler_v1 platform_attitude;
    uint32_t validity_flag_bitfield;
    double image_rotation_rad;
} ams_mel_ir_line_of_sight_report_v1;
typedef struct ams_mel_ir_line_of_sight_euler_v1 {
    int64_t system_time_ns;
    ams_mel_euler_v1 attitude;
    ams_mel_euler_v1 attitude_rates;
} ams_mel_ir_line_of_sight_euler_v1;
typedef struct ams_mel_ir_navigation_response_v1 {
    int64_t system_time_ns;
    uint32_t command_id;
    uint32_t request_id;
} ams_mel_ir_navigation_response_v1;

/* Complete published mel::PositionSolutionState. Only values >= MaxExclusive
 * are rejected; every other value, including NotSet, is accepted as-is. */
typedef uint32_t ams_mel_position_solution_state_t;
#define AMS_MEL_POSITION_SOLUTION_NOT_SET       UINT32_C(0)
#define AMS_MEL_POSITION_SOLUTION_ALIGNING      UINT32_C(1)
#define AMS_MEL_POSITION_SOLUTION_FREE_INERTIAL UINT32_C(2)
#define AMS_MEL_POSITION_SOLUTION_GPS           UINT32_C(3)
#define AMS_MEL_POSITION_SOLUTION_BLENDED       UINT32_C(4)
#define AMS_MEL_POSITION_SOLUTION_MAX_EXCLUSIVE UINT32_C(5)

typedef struct ams_mel_north_east_down_v1 {
    double north;
    double east;
    double down;
} ams_mel_north_east_down_v1;

typedef struct ams_mel_attitude_rate_v1 {
    ams_mel_euler_v1 attitude_rate;
    int64_t attitude_rate_time_ns;
} ams_mel_attitude_rate_v1;

/* Complete published mel::PositionVelocityCovariance. All 18 terms are named
 * explicitly to avoid matrix-order mistakes; none are represented as an
 * anonymous array. */
typedef struct ams_mel_position_velocity_covariance_v1 {
    double position_position_pn_pn;
    double position_position_pn_pe;
    double position_position_pn_pd;
    double position_position_pe_pe;
    double position_position_pe_pd;
    double position_position_pd_pd;
    double position_velocity_pn_vn;
    double position_velocity_pn_ve;
    double position_velocity_pn_vd;
    double position_velocity_pe_ve;
    double position_velocity_pe_vd;
    double position_velocity_pd_vd;
    double velocity_velocity_vn_vn;
    double velocity_velocity_vn_ve;
    double velocity_velocity_vn_vd;
    double velocity_velocity_ve_ve;
    double velocity_velocity_ve_vd;
    double velocity_velocity_vd_vd;
} ams_mel_position_velocity_covariance_v1;

/* Complete published mel::NavigationReport. No unit is invented for a field
 * whose upstream declaration does not state one (wander_angle_rad and
 * magnetic_heading/altitude_msl retain upstream naming exactly). Only
 * state >= AMS_MEL_POSITION_SOLUTION_MAX_EXCLUSIVE is rejected; other
 * floating-point values, including negative, NaN, or infinite, are copied
 * as-is. */
typedef struct ams_mel_navigation_report_v1 {
    int64_t system_time_ns;
    ams_mel_position_solution_state_t state;

    double latitude_rad;
    double longitude_rad;
    double altitude_m;

    ams_mel_euler_v1 attitude;
    ams_mel_attitude_rate_v1 attitude_rate;

    ams_mel_north_east_down_v1 speed;
    ams_mel_north_east_down_v1 acceleration;

    double wander_angle_rad;
    double magnetic_heading;
    double altitude_msl;

    ams_mel_position_velocity_covariance_v1
        position_velocity_covariance_uncertainty;
} ams_mel_navigation_report_v1;

/* Terminal NavigationReport request outcome. On AMS_MEL_OK, response is valid
 * and error_code is AMS_MEL_ERROR_NONE. On AMS_MEL_COMMAND_REJECTED,
 * error_code is valid, the per-call diagnostic contains the provider
 * rejection description, and response must be ignored. */
typedef struct ams_mel_ir_navigation_result_v1 {
    ams_mel_ir_navigation_response_v1 response;
    ams_mel_error_code_t error_code;
} ams_mel_ir_navigation_result_v1;

typedef struct ams_mel_ir_image_metadata_event_v1 {
    ams_mel_ir_image_metadata_kind_t kind;
    ams_mel_ir_bad_pixel_list_v1 bad_pixel_list;
    ams_mel_ir_line_of_sight_report_v1 line_of_sight_report;
    ams_mel_ir_line_of_sight_euler_v1 line_of_sight_euler;
    ams_mel_ir_navigation_response_v1 navigation_response;
} ams_mel_ir_image_metadata_event_v1;

typedef struct ams_mel_ir_c2_metadata_counters_v1 {
    uint64_t events_received;
    uint64_t events_dropped_queue_full;
    uint64_t malformed_or_unsupported;
} ams_mel_ir_c2_metadata_counters_v1;
typedef ams_mel_ir_c2_metadata_counters_v1 ams_mel_ir_metadata_counters_v1;
#undef AMS_MEL_DECLARE_SPAN

typedef struct ams_mel_component_location_v1 {
    double offset_x_m;
    double offset_y_m;
    double offset_z_m;
    ams_mel_string_view_v1 key;
    ams_mel_string_view_v1 system_name;
} ams_mel_component_location_v1;

typedef struct ams_mel_ir_channel_comms_test_request_v1 {
    uint32_t command_id;
    uint32_t channel_id;
    uint32_t request_id;
} ams_mel_ir_channel_comms_test_request_v1;
typedef struct ams_mel_ir_channel_comms_test_result_v1 {
    uint32_t command_id;
    uint32_t request_id;
    ams_mel_error_code_t error_code;
} ams_mel_ir_channel_comms_test_result_v1;
typedef struct ams_mel_ir_band_info_v1 {
    ams_mel_ir_band_type_t type;
    double min_wavelength_m;
    double max_wavelength_m;
} ams_mel_ir_band_info_v1;
typedef struct ams_mel_ir_band_info_span_v1 {
    const ams_mel_ir_band_info_v1 *data;
    size_t size;
} ams_mel_ir_band_info_span_v1;
/* IRMEL-ADA-002: pinned TempPoint / NUC_TempData (@Optional on ImageChannel
 * and HealthStatusChannel). Separate new records; no *_v1 event above changes.
 *
 * TempPointType: exactly the three pinned alternatives. */
typedef uint32_t ams_mel_ir_temp_point_type_t;
#define AMS_MEL_IR_TEMP_POINT_NUC_POINT UINT32_C(0)
#define AMS_MEL_IR_TEMP_POINT_MFA_ESTIMATE UINT32_C(1)
#define AMS_MEL_IR_TEMP_POINT_OTHER UINT32_C(2)
/* PixelValue is std::variant<uint8_t,uint16_t,uint32_t>. kind records which
 * alternative was active; value holds that alternative's exact value and never
 * exceeds the alternative's maximum. Consumers must not infer width from the
 * magnitude: kind is authoritative. Zero is not a valid kind. */
typedef uint32_t ams_mel_ir_pixel_value_kind_t;
#define AMS_MEL_IR_PIXEL_VALUE_UINT8 UINT32_C(1)
#define AMS_MEL_IR_PIXEL_VALUE_UINT16 UINT32_C(2)
#define AMS_MEL_IR_PIXEL_VALUE_UINT32 UINT32_C(3)
typedef struct ams_mel_ir_pixel_value_v1 {
    ams_mel_ir_pixel_value_kind_t kind;
    uint32_t value;
} ams_mel_ir_pixel_value_v1;
/* Every publicly readable TempPoint field. timestamp_ns is the unconverted
 * std::chrono::nanoseconds count (clock/epoch unspecified upstream).
 * temperature_k is Kelvin as documented upstream. The pinned private optional
 * tempError has NO public accessor, so it is deliberately absent: the bridge
 * neither reads private storage nor reports a value or presence for it. */
typedef struct ams_mel_ir_temp_point_v1 {
    int64_t timestamp_ns;
    ams_mel_ir_band_info_v1 frame_band;
    ams_mel_ir_pixel_value_v1 pixel_value;
    double temperature_k;
    ams_mel_ir_temp_point_type_t point_type;
} ams_mel_ir_temp_point_v1;
typedef struct ams_mel_ir_temp_point_span_v1 {
    const ams_mel_ir_temp_point_v1 *data;
    size_t size;
} ams_mel_ir_temp_point_span_v1;
/* Complete ordered getTempPoints() vector. An empty message is data NULL,
 * size 0; storage is event-owned until ams_mel_ir_nuc_event_close. */
typedef struct ams_mel_ir_nuc_temp_data_event_v1 {
    ams_mel_ir_temp_point_span_v1 temp_points;
} ams_mel_ir_nuc_temp_data_event_v1;
/* IRMEL-ADA-003: pinned CameraCommand / CameraCommandResp (@RequiredIfCameraCtrl
 * on C2Channel::send, ImageChannel::send and ImageChannel CameraCommandResp
 * registration). New records only; no existing *_v1 record changes.
 *
 * ScanDir: exactly the two pinned alternatives. */
typedef uint32_t ams_mel_ir_scan_dir_t;
#define AMS_MEL_IR_SCAN_DIR_NEG_TO_POS_AZ UINT32_C(0)
#define AMS_MEL_IR_SCAN_DIR_POS_TO_NEG_AZ UINT32_C(1)
/* Every CameraCommand field, losslessly. image_type accepts only
 * AMS_MEL_IR_IMAGE_STARING or AMS_MEL_IR_IMAGE_SCANNING: the upstream reserved
 * discriminator AMS_MEL_IR_IMAGE_RESERVED13 and every unknown value are
 * rejected with AMS_MEL_INVALID_ARGUMENT before any provider call, as is any
 * direction other than the two ScanDir alternatives. The two signed
 * nanosecond counts are passed unconverted (clock/epoch unspecified upstream).
 * No dimension, rate, offset or stage limit is imposed by the bridge. */
typedef struct ams_mel_ir_camera_command_v1 {
    uint32_t command_id;
    int64_t system_time_ns;
    ams_mel_ir_image_type_t image_type;
    uint32_t width;
    uint32_t height;
    uint32_t frame_rate_hz;
    int64_t integration_time_ns;
    uint32_t row_offset;
    uint32_t column_offset;
    ams_mel_ir_scan_dir_t direction;
    uint32_t number_of_stages;
} ams_mel_ir_camera_command_v1;
/* Every CameraCommandResp field. command_success is 1 for true and 0 for
 * false; false is an ordinary successful response in which the MFA reports it
 * could not satisfy every requested parameter, never a MEL rejection. */
typedef struct ams_mel_ir_camera_command_response_v1 {
    uint32_t command_id;
    uint32_t size;
    int64_t timestamp_ns;
    uint32_t command_success;
} ams_mel_ir_camera_command_response_v1;
/* Terminal CameraCommand request outcome. On AMS_MEL_OK, response is valid
 * (including command_success == 0) and error_code is AMS_MEL_ERROR_NONE. On
 * AMS_MEL_COMMAND_REJECTED, error_code is valid, the per-call diagnostic holds
 * the provider description, and response must be ignored. */
typedef struct ams_mel_ir_camera_command_result_v1 {
    ams_mel_ir_camera_command_response_v1 response;
    ams_mel_error_code_t error_code;
} ams_mel_ir_camera_command_result_v1;
/* IRMEL-ADA-004: pinned CameraProtectCmd / CmdResp / CameraProtectCmdResp
 * (@RequiredIfCameraProtect on C2Channel::send(CameraProtectCmd) and the C2
 * CameraProtectCmdResp callback). New records only; no existing *_v1 record
 * changes.
 *
 * CmdResp: exactly the three pinned alternatives, all successful responses.
 * UNAVAILABLE and UNSUPPORTED report the MFA's protection capability; they are
 * never MEL rejections (AMS_MEL_COMMAND_REJECTED) or registration
 * NOT_SUPPORTED results. Unknown provider values are never remapped. */
typedef uint32_t ams_mel_ir_camera_protect_status_t;
#define AMS_MEL_IR_CAMERA_PROTECT_OK UINT32_C(0)
#define AMS_MEL_IR_CAMERA_PROTECT_UNAVAILABLE UINT32_C(1)
#define AMS_MEL_IR_CAMERA_PROTECT_UNSUPPORTED UINT32_C(2)
/* Every CameraProtectCmd field. protect_flag accepts only 1 (enable) or 0
 * (disable); any other value is rejected with AMS_MEL_INVALID_ARGUMENT before
 * any provider call. response_time_ns is the signed nanosecond count passed
 * unconverted; the bridge imposes no deadline. */
typedef struct ams_mel_ir_camera_protect_command_v1 {
    uint32_t command_id;
    int64_t response_time_ns;
    uint32_t protect_flag;
} ams_mel_ir_camera_protect_command_v1;
/* Every CameraProtectCmdResp field; command_response is one
 * AMS_MEL_IR_CAMERA_PROTECT_* value. */
typedef struct ams_mel_ir_camera_protect_response_v1 {
    uint32_t command_id;
    int64_t response_time_ns;
    ams_mel_ir_camera_protect_status_t command_response;
} ams_mel_ir_camera_protect_response_v1;
/* Terminal CameraProtectCmd request outcome. On AMS_MEL_OK, response is valid
 * (including UNAVAILABLE or UNSUPPORTED) and error_code is AMS_MEL_ERROR_NONE.
 * On AMS_MEL_COMMAND_REJECTED, error_code is valid, the per-call diagnostic
 * holds the provider description, and response must be ignored. */
typedef struct ams_mel_ir_camera_protect_result_v1 {
    ams_mel_ir_camera_protect_response_v1 response;
    ams_mel_error_code_t error_code;
} ams_mel_ir_camera_protect_result_v1;

/* IRMEL-ADA-005: complete optional CalibrationConfiguration. All spans are
 * independent ordered collections. Strings are UTF-8 without NUL; counts and
 * string sizes must fit INT32_MAX and checked pointer arithmetic. MaxExclusive
 * (3) and unknown accepted-interface values are invalid provider data. */
typedef struct ams_mel_ir_calibration_configuration_request ams_mel_ir_calibration_configuration_request;
typedef struct ams_mel_ir_calibration_configuration_metadata ams_mel_ir_calibration_configuration_metadata;
typedef struct ams_mel_ir_calibration_configuration_event ams_mel_ir_calibration_configuration_event;
typedef uint32_t ams_mel_ir_calibration_interface_t;
#define AMS_MEL_IR_CALIBRATION_NOT_SET UINT32_C(0)
#define AMS_MEL_IR_CALIBRATION_COMMAND UINT32_C(1)
#define AMS_MEL_IR_CALIBRATION_STATE_COMMAND UINT32_C(2)
typedef struct ams_mel_ir_calibration_configuration_command_v1 {
    uint32_t command_id;
    uint32_t request_id;
} ams_mel_ir_calibration_configuration_command_v1;
typedef struct ams_mel_ir_subsystem_calibration_v1 {
    ams_mel_uci_id_v1 calibration_id;
    ams_mel_ir_calibration_interface_t accepted_interface;
    ams_mel_string_view_span_v1 calibration_item_names;
    ams_mel_uci_id_span_v1 subsystem_component_ids;
    ams_mel_uci_id_span_v1 capability_ids;
} ams_mel_ir_subsystem_calibration_v1;
typedef struct ams_mel_ir_calibration_configuration_v1 {
    const ams_mel_ir_subsystem_calibration_v1 *data;
    size_t size;
} ams_mel_ir_calibration_configuration_v1;
typedef struct ams_mel_ir_calibration_configuration_result_v1 {
    ams_mel_ir_calibration_configuration_v1 configuration;
    ams_mel_error_code_t error_code;
} ams_mel_ir_calibration_configuration_result_v1;

/* IRMEL-ADA-006: complete optional CalibrationStatus. Both outer spans and every
 * nested item span are independent ordered collections; no equal lengths,
 * correspondence, uniqueness or ordering relationship is implied. Strings are
 * UTF-8 without NUL; counts and string sizes must fit INT32_MAX and checked
 * pointer arithmetic. time_tag_ns is the exact signed std::chrono::nanoseconds
 * count with no epoch asserted. Result values 0..4 are meaningful; MaxExclusive
 * (5) and unknown values are invalid provider data, never remapped. */
typedef struct ams_mel_ir_calibration_status_request ams_mel_ir_calibration_status_request;
typedef struct ams_mel_ir_calibration_status_metadata ams_mel_ir_calibration_status_metadata;
typedef struct ams_mel_ir_calibration_status_event ams_mel_ir_calibration_status_event;
typedef uint32_t ams_mel_ir_calibration_result_t;
#define AMS_MEL_IR_CALIBRATION_RESULT_NOT_SET UINT32_C(0)
#define AMS_MEL_IR_CALIBRATION_RESULT_COMPLETED UINT32_C(1)
#define AMS_MEL_IR_CALIBRATION_RESULT_FAILED UINT32_C(2)
#define AMS_MEL_IR_CALIBRATION_RESULT_INTERRUPTED UINT32_C(3)
#define AMS_MEL_IR_CALIBRATION_RESULT_NOT_CALIBRATED UINT32_C(4)
typedef struct ams_mel_ir_calibration_status_command_v1 {
    uint32_t command_id;
    uint32_t request_id;
} ams_mel_ir_calibration_status_command_v1;
typedef struct ams_mel_ir_completed_calibration_item_v1 {
    ams_mel_string_view_v1 item_name;
    ams_mel_ir_calibration_result_t result;
    ams_mel_string_view_v1 fail_reason;
} ams_mel_ir_completed_calibration_item_v1;
typedef struct ams_mel_ir_completed_calibration_item_span_v1 {
    const ams_mel_ir_completed_calibration_item_v1 *data;
    size_t size;
} ams_mel_ir_completed_calibration_item_span_v1;
typedef struct ams_mel_ir_completed_calibration_v1 {
    ams_mel_uci_id_v1 calibration_id;
    int64_t time_tag_ns;
    ams_mel_ir_calibration_result_t result;
    ams_mel_string_view_v1 fail_reason;
    ams_mel_ir_completed_calibration_item_span_v1 calibration_items;
} ams_mel_ir_completed_calibration_v1;
typedef struct ams_mel_ir_completed_calibration_span_v1 {
    const ams_mel_ir_completed_calibration_v1 *data;
    size_t size;
} ams_mel_ir_completed_calibration_span_v1;
typedef struct ams_mel_ir_calibration_status_v1 {
    ams_mel_uci_id_span_v1 active_calibration_ids;
    ams_mel_ir_completed_calibration_span_v1 completed_calibrations;
} ams_mel_ir_calibration_status_v1;
typedef struct ams_mel_ir_calibration_status_result_v1 {
    ams_mel_ir_calibration_status_v1 status;
    ams_mel_error_code_t error_code;
} ams_mel_ir_calibration_status_result_v1;

typedef struct ams_mel_ir_image_band_v1 {
    uint32_t band_index;
    ams_mel_ir_band_info_span_v1 bands;
} ams_mel_ir_image_band_v1;
typedef struct ams_mel_ir_image_band_span_v1 {
    const ams_mel_ir_image_band_v1 *data;
    size_t size;
} ams_mel_ir_image_band_span_v1;
typedef struct ams_mel_ir_channel_capability_v1 {
    ams_mel_uci_id_v1 channel_id;
    uint32_t height, width, bit_depth, row_pitch, buffer_size, image_size;
    uint32_t number_of_bands;
    ams_mel_ir_pixel_format_t pixel_format;
    ams_mel_u32_span_v1 sensor_types;
    ams_mel_uci_id_v1 platform_id;
    ams_mel_component_location_v1 sensor_location;
    ams_mel_u32_span_v1 channel_types;
    uint32_t task_schedule_depth;
    uint32_t odc_available;
    uint32_t nuc_available;
    ams_mel_u32_span_v1 metadata_capabilities;
    ams_mel_ir_image_band_span_v1 image_bands;
    ams_mel_u32_span_v1 nav_frames;
} ams_mel_ir_channel_capability_v1;

/* Host-memory-only IRSTImage configuration. Labels and location strings are
 * UTF-8 byte views, need not be NUL-terminated, and are copied during open.
 * buffer_count and buffer_size describe the internal pool. Application buffers
 * are additional and must be at least buffer_size. queue_capacity uses DROP-INCOMING.
 */
typedef struct ams_mel_ir_stream_config_v1 {
    ams_mel_ir_channel_type_t channel_type;
    ams_mel_uci_id_v1 channel_id;
    ams_mel_uci_id_v1 platform_id;
    ams_mel_component_location_v1 sensor_location;
    size_t buffer_count;
    size_t buffer_size;
    size_t queue_capacity;
} ams_mel_ir_stream_config_v1;

/* Command/metadata attachment has no acquisition storage configuration. */
typedef struct ams_mel_ir_image_control_config_v1 {
    ams_mel_ir_channel_type_t channel_type;
    ams_mel_uci_id_v1 channel_id;
    ams_mel_uci_id_v1 platform_id;
    ams_mel_component_location_v1 sensor_location;
} ams_mel_ir_image_control_config_v1;

/* Command-and-control configuration. No image listener or image-buffer fields
 * belong to this channel. String views are copied during open and use the same
 * UTF-8/no-embedded-NUL contract as the image configuration. */
typedef struct ams_mel_ir_c2_config_v1 {
    ams_mel_ir_channel_type_t channel_type;
    ams_mel_uci_id_v1 channel_id;
    ams_mel_uci_id_v1 platform_id;
    ams_mel_component_location_v1 sensor_location;
} ams_mel_ir_c2_config_v1;

typedef struct ams_mel_ir_health_config_v1 {
    ams_mel_uci_id_v1 channel_id;
    ams_mel_ir_channel_type_t channel_type;
    ams_mel_uci_id_v1 platform_id;
    ams_mel_component_location_v1 sensor_location;
} ams_mel_ir_health_config_v1;

/* Conditionally required Instrumentation family (@RequiredIfInstrumentation).
 * Upstream Priority has exactly Normal=0 and Debug=1 and defines no
 * MaxExclusive value; any value above Debug is rejected. */
typedef uint32_t ams_mel_ir_priority_t;
#define AMS_MEL_IR_PRIORITY_NORMAL UINT32_C(0)
#define AMS_MEL_IR_PRIORITY_DEBUG  UINT32_C(1)

/* Complete InstrumentationLevelCmd: commandID and instrumentationPriority. */
typedef struct ams_mel_ir_instrumentation_level_command_v1 {
    uint32_t command_id;
    ams_mel_ir_priority_t priority;
} ams_mel_ir_instrumentation_level_command_v1;

/* Complete InstrumentationReport: commandID, size, timestamp, and
 * instrumentationPriority. timestamp_ns preserves signed
 * std::chrono::nanoseconds; command_id and size preserve full uint32 values.
 * This one canonical record carries both RequestFor<InstrumentationReport>
 * completions and InstrumentationReport metadata callbacks. */
typedef struct ams_mel_ir_instrumentation_report_v1 {
    uint32_t command_id;
    uint32_t size;
    int64_t timestamp_ns;
    ams_mel_ir_priority_t priority;
} ams_mel_ir_instrumentation_report_v1;

/* Terminal Instrumentation request outcome. On AMS_MEL_OK, report is valid and
 * error_code is AMS_MEL_ERROR_NONE. On AMS_MEL_COMMAND_REJECTED, error_code is
 * valid, the per-call diagnostic carries the provider rejection description,
 * and report must be ignored. AMS_MEL_TIMEOUT leaves the request pending. */
typedef struct ams_mel_ir_instrumentation_result_v1 {
    ams_mel_ir_instrumentation_report_v1 report;
    ams_mel_error_code_t error_code;
} ams_mel_ir_instrumentation_result_v1;

typedef uint32_t ams_mel_ir_instrumentation_metadata_kind_t;
#define AMS_MEL_IR_INSTRUMENTATION_METADATA_REPORT UINT32_C(1)

/* Stable event representation even though the Instrumentation-specific
 * conditional surface currently defines exactly one callback datatype. */
typedef struct ams_mel_ir_instrumentation_metadata_event_v1 {
    ams_mel_ir_instrumentation_metadata_kind_t kind;
    ams_mel_ir_instrumentation_report_v1 report;
} ams_mel_ir_instrumentation_metadata_event_v1;

/* Instrumentation channel configuration; follows the Health/C2 pattern.
 * channel_type must be AMS_MEL_IR_CHANNEL_INSTRUMENTATION. String views are
 * UTF-8 byte views copied during open. No image buffer fields belong here. */
typedef struct ams_mel_ir_instrumentation_config_v1 {
    ams_mel_uci_id_v1 channel_id;
    ams_mel_ir_channel_type_t channel_type;
    ams_mel_uci_id_v1 platform_id;
    ams_mel_component_location_v1 sensor_location;
} ams_mel_ir_instrumentation_config_v1;

/* The one canonical IR XYZ representation, shared by FrameHeader sensor/nav
 * state, by the TrackDataUpdate ECEF position/velocity, and by the
 * CandidateObject sensor-relative unit vector. No second XYZ representation
 * exists in this ABI. Declared here so the Track metadata event can reuse it;
 * the layout is unchanged. */
typedef struct ams_mel_ir_directional_v1 { double x, y, z; } ams_mel_ir_directional_v1;

/* The one canonical IR quaternion, uncertainty pair, and SensorInertialState.
 * These are shared verbatim between the FrameHeader snapshot and the
 * CandidateObjectMessage inertial state; no duplicate representation exists.
 * The declarations were relocated ahead of the Track metadata event so that
 * reuse is possible. No layout changed. */
typedef struct ams_mel_ir_quaternion_v1 { double x, y, z, w; } ams_mel_ir_quaternion_v1;
typedef struct ams_mel_ir_uncertainty_v1 {
    uint32_t sensor_uncertainties;
    uint32_t platform_uncertainties;
} ams_mel_ir_uncertainty_v1;
typedef struct ams_mel_ir_sensor_inertial_state_v1 {
    int64_t system_time_ns;
    ams_mel_ir_quaternion_v1 q_xyzw;
    ams_mel_ir_quaternion_v1 q_ecef_xyzw;
    ams_mel_ir_directional_v1 sensor_position;
    ams_mel_ir_directional_v1 sensor_velocity;
    ams_mel_ir_uncertainty_v1 uncertainties;
} ams_mel_ir_sensor_inertial_state_v1;

/* Track channel configuration; follows the Health/Instrumentation pattern.
 * channel_type must be AMS_MEL_IR_CHANNEL_IRST_TRACK. String views are UTF-8
 * byte views, need not be NUL-terminated, and are copied during open. No image
 * buffer or metadata queue fields belong here. */
typedef struct ams_mel_ir_track_config_v1 {
    ams_mel_uci_id_v1 channel_id;
    ams_mel_ir_channel_type_t channel_type;
    ams_mel_uci_id_v1 platform_id;
    ams_mel_component_location_v1 sensor_location;
} ams_mel_ir_track_config_v1;

/* IRMEL-ADA-016: copied UTF-8 identity/location configuration. channel_type
 * must be AMS_MEL_IR_CHANNEL_STACKED_IMAGE = 6. No buffer or layout fields. */
typedef struct ams_mel_ir_stacked_config_v1 {
    ams_mel_uci_id_v1 channel_id;
    ams_mel_ir_channel_type_t channel_type;
    ams_mel_uci_id_v1 platform_id;
    ams_mel_component_location_v1 sensor_location;
} ams_mel_ir_stacked_config_v1;

/* A copy of the pinned StackFrameHeader getters, not a pixel layout. */
typedef struct ams_mel_ir_stack_header_v1 {
    ams_mel_uci_id_v1 capability_id;
    ams_mel_uci_id_v1 activity_id;
    uint32_t stack_id, packed_pixels_size, width, height, dead_pixel_mask;
    uint16_t platform_id, stack_depth;
    uint8_t txa_fom, bit_depth, pixel_depth;
} ams_mel_ir_stack_header_v1;

/* IRMEL-ADA-011 Scheduling channel configuration. Same field order and layout
 * convention as the Health, Instrumentation and Track configurations.
 * channel_type must be AMS_MEL_IR_CHANNEL_SCHEDULING (upstream
 * ChannelType::Scheduling = 3). String views are UTF-8 byte views, need not be
 * NUL-terminated, and are copied during open. No task, queue or priority field
 * belongs here. */
typedef struct ams_mel_ir_scheduling_config_v1 {
    ams_mel_uci_id_v1 channel_id;
    ams_mel_ir_channel_type_t channel_type;
    ams_mel_uci_id_v1 platform_id;
    ams_mel_component_location_v1 sensor_location;
} ams_mel_ir_scheduling_config_v1;

/* IRMEL-ADA-012 complete ExecuteTaskAck: upstream getCommandID() and getReqId(),
 * both std::uint32_t, copied in that order with all 32 bits. Neither value is
 * a completion status: a received acknowledgement does not prove that task
 * execution completed or succeeded. The bridge does not correlate either
 * identifier with a local request, reorder them, or require them to be
 * nonzero, unique or equal to each other. Fixed size, no indirection. */
typedef struct ams_mel_ir_execute_task_ack_v1 {
    uint32_t command_id;
    uint32_t request_id;
} ams_mel_ir_execute_task_ack_v1;

/* IRMEL-ADA-013 pinned upstream Task (enum class : std::uint32_t). Values
 * 0..10 are the meaningful operational task kinds. Reserved1..Reserved6
 * (11..16) are preserved in received reports but carry no operational meaning
 * and are not supported, executable task kinds. NumTaskTypes (17) is an
 * upstream count sentinel, not a task: it and every larger value are malformed
 * in a received report and the whole report is rejected. */
typedef uint32_t ams_mel_ir_task_t;
#define AMS_MEL_IR_TASK_NO_TASK        UINT32_C(0)
#define AMS_MEL_IR_TASK_ABORT_TASK     UINT32_C(1)
#define AMS_MEL_IR_TASK_IRST_CAM_CAL   UINT32_C(2)
#define AMS_MEL_IR_TASK_CAM_CAL        UINT32_C(3)
#define AMS_MEL_IR_TASK_IRST_BORESIGHT UINT32_C(4)
#define AMS_MEL_IR_TASK_IDLE           UINT32_C(5)
#define AMS_MEL_IR_TASK_IRST_SCAN      UINT32_C(6)
#define AMS_MEL_IR_TASK_IRST_POSITION  UINT32_C(7)
#define AMS_MEL_IR_TASK_IRST_STT       UINT32_C(8)
#define AMS_MEL_IR_TASK_IRST_MTT       UINT32_C(9)
#define AMS_MEL_IR_TASK_IRST_UPDATE    UINT32_C(10)
#define AMS_MEL_IR_TASK_RESERVED_1     UINT32_C(11)
#define AMS_MEL_IR_TASK_RESERVED_2     UINT32_C(12)
#define AMS_MEL_IR_TASK_RESERVED_3     UINT32_C(13)
#define AMS_MEL_IR_TASK_RESERVED_4     UINT32_C(14)
#define AMS_MEL_IR_TASK_RESERVED_5     UINT32_C(15)
#define AMS_MEL_IR_TASK_RESERVED_6     UINT32_C(16)

/* IRMEL-ADA-013 pinned upstream TaskCompStatus (enum class : std::uint32_t),
 * a type separate from Task. Exactly 0..4 are defined; there is no sentinel
 * and any other value is malformed. */
typedef uint32_t ams_mel_ir_task_comp_status_t;
#define AMS_MEL_IR_TASK_COMP_STATUS_NO_TASK  UINT32_C(0)
#define AMS_MEL_IR_TASK_COMP_STATUS_COMPLETE UINT32_C(1)
#define AMS_MEL_IR_TASK_COMP_STATUS_TIMEOUT  UINT32_C(2)
#define AMS_MEL_IR_TASK_COMP_STATUS_ABORT    UINT32_C(3)
#define AMS_MEL_IR_TASK_COMP_STATUS_SKIPPED  UINT32_C(4)

/* IRMEL-ADA-013 complete TaskExecutingRep: all ten upstream getters, in
 * upstream getter order, each copied once with every bit preserved:
 * getCommandID, getActivityId, getReqId, getTask, getEstimatedDuration (the
 * exact signed std::chrono::nanoseconds::count(), never converted to seconds,
 * a calendar time or an assumed epoch), getTrackId (signed), getPrevActivityId,
 * getPrevReqId, getPrevTask and getPrevTaskStatus. Negative durations and
 * track identifiers are valid. previous_task_status is the reported status of
 * the PREVIOUS task, never of the current task; current and previous
 * identifiers are independent and never correlated by the bridge. Fixed
 * size, no indirection. */
typedef struct ams_mel_ir_task_executing_rep_v1 {
    uint32_t command_id;
    uint32_t activity_id;
    uint32_t request_id;
    ams_mel_ir_task_t task;
    int64_t estimated_duration_ns;
    int32_t track_id;
    uint32_t previous_activity_id;
    uint32_t previous_request_id;
    ams_mel_ir_task_t previous_task;
    ams_mel_ir_task_comp_status_t previous_task_status;
} ams_mel_ir_task_executing_rep_v1;

/* Upstream IrstTrackState defines exactly Idle=0, Detected=1, Coast=2, and
 * Dropped=3 and declares no MaxExclusive value. Provider values greater than
 * Dropped are malformed and are never queued. */
typedef uint32_t ams_mel_ir_track_state_t;
#define AMS_MEL_IR_TRACK_STATE_IDLE     UINT32_C(0)
#define AMS_MEL_IR_TRACK_STATE_DETECTED UINT32_C(1)
#define AMS_MEL_IR_TRACK_STATE_COAST    UINT32_C(2)
#define AMS_MEL_IR_TRACK_STATE_DROPPED  UINT32_C(3)

/* Upstream IrstTrackMode defines exactly Idle=0, Scan=1, and Stare=2 and
 * declares no MaxExclusive value. Provider values greater than Stare are
 * malformed and are never queued. */
typedef uint32_t ams_mel_ir_track_mode_t;
#define AMS_MEL_IR_TRACK_MODE_IDLE  UINT32_C(0)
#define AMS_MEL_IR_TRACK_MODE_SCAN  UINT32_C(1)
#define AMS_MEL_IR_TRACK_MODE_STARE UINT32_C(2)

/* Complete IRSTTrackReport. Every upstream getter is represented exactly once:
 * getSystemTime, getActivityId, getMeasuredNed (north/east/down),
 * getMeasuredIntensity, getMeasuredSnr, getFilteredNed (north/east/down),
 * getFilteredIntensity, getFilteredSnr, getRange, getRangeError,
 * getSpatialExtent, getTrackQuality, getClutter, getAge, getState, and getMode.
 * system_time_ns and age_ns preserve signed std::chrono::nanoseconds counts.
 * Floating-point values are copied verbatim: no clamping and no normalization.
 * The canonical ams_mel_north_east_down_v1 record is reused for both NED
 * vectors; no second C NED representation exists. */
typedef struct ams_mel_ir_track_report_v1 {
    int64_t system_time_ns;
    uint32_t activity_id;

    ams_mel_north_east_down_v1 measured_ned;
    double measured_intensity;
    double measured_snr;

    ams_mel_north_east_down_v1 filtered_ned;
    double filtered_intensity;
    double filtered_snr;

    double range_m;
    double range_error_m;
    double spatial_extent_rad;
    double track_quality;
    double clutter;

    int64_t age_ns;

    ams_mel_ir_track_state_t state;
    ams_mel_ir_track_mode_t mode;
} ams_mel_ir_track_report_v1;

/* Upstream RequestSystemTrackData (@Optional) is an inbound request the MFA
 * sends to request track information from the MFP through onMetadata: the
 * published TrackChannel declares it
 * only as a registerMetadataCallback overload and declares no
 * send(RequestSystemTrackData) overload, so it is delivered here rather than
 * through a request/wait handle. Every field is copied verbatim from the
 * published getters. systemTime is std::chrono::nanoseconds, whose
 * representation is signed, so it is carried as int64_t nanoseconds; the three
 * identifiers are uint32_t upstream and stay uint32_t here. */
typedef struct ams_mel_ir_request_system_track_data_v1 {
    int64_t system_time_ns;
    uint32_t command_id;
    uint32_t request_id;
    uint32_t track_id;
} ams_mel_ir_request_system_track_data_v1;

/* Upstream MAX_CANDIDATE_OBJECTS: the fixed storage length of the published
 * std::array<CandidateObject, 900> inside CandidateObjectMessage. The header's
 * numberOfCOs selects the MEANINGFUL PREFIX of that array; a numberOfCOs above
 * this bound is malformed and is never queued. */
#define AMS_MEL_IR_MAX_CANDIDATE_OBJECTS UINT32_C(900)

/* Upstream HotRegionTypeEnum defines exactly INVALID = 0, FLARE = 1,
 * SOLAR = 2, and MASK = 3 and declares no MaxExclusive value. A provider enum
 * representation outside 0..3 is malformed and the whole message is dropped. */
typedef uint32_t ams_mel_ir_hot_region_type_t;
#define AMS_MEL_IR_HOT_REGION_INVALID UINT32_C(0)
#define AMS_MEL_IR_HOT_REGION_FLARE   UINT32_C(1)
#define AMS_MEL_IR_HOT_REGION_SOLAR   UINT32_C(2)
#define AMS_MEL_IR_HOT_REGION_MASK    UINT32_C(3)

/* The one canonical IR row/column pair, matching upstream RowCol. RowCol is
 * deliberately NOT represented as an XYZ triple with a meaningless third
 * component: upstream publishes only getRow and getCol. */
typedef struct ams_mel_ir_row_col_v1 {
    double row;
    double column;
} ams_mel_ir_row_col_v1;

/* IRMEL-ADA-009: pinned OpticalDistortionMap (@Optional ImageChannel
 * callback). New records only; no existing *_v1 record changes.
 *
 * Complete ForwardRightDown: exactly getForward, getRight and getDown, in that
 * order. It is a distinct record rather than ams_mel_ir_directional_v1 so the
 * named FRD components can never be confused with an XYZ axis assignment. */
typedef struct ams_mel_ir_forward_right_down_v1 {
    double forward;
    double right;
    double down;
} ams_mel_ir_forward_right_down_v1;
typedef struct ams_mel_ir_forward_right_down_span_v1 {
    const ams_mel_ir_forward_right_down_v1 *data;
    size_t size;
} ams_mel_ir_forward_right_down_span_v1;
/* Span of the one canonical ams_mel_ir_row_col_v1 above; no second RowCol
 * representation exists. */
typedef struct ams_mel_ir_row_col_span_v1 {
    const ams_mel_ir_row_col_v1 *data;
    size_t size;
} ams_mel_ir_row_col_span_v1;
/* Complete OpticalDistortionMap: all eleven published getters exactly once.
 * The five uint32 values are copied without range checks (0 and UINT32_MAX
 * survive). The four double extrema and every FRD/RowCol component are copied
 * bit-for-bit through plain double assignment: finite values, negative values
 * and signed zero are preserved exactly; infinity and NaN are preserved as
 * IEEE values (NaN payload bits are not promised); nothing is clamped,
 * normalized or replaced. frd and row_col are the complete getFrd() and
 * getRowCol() vectors in provider order, duplicates kept. The two vector
 * lengths are independent of each other and of width/height/right_size/
 * down_size/pixels_per_odm: no equality or product relation is assumed,
 * enforced or used to infer, pad or truncate elements. An empty vector is
 * {NULL, 0}. Storage is event-owned until ams_mel_ir_image_odm_event_close. */
typedef struct ams_mel_ir_optical_distortion_map_v1 {
    uint32_t width;
    uint32_t height;
    uint32_t right_size;
    uint32_t down_size;
    uint32_t pixels_per_odm;
    double right_min;
    double right_max;
    double down_min;
    double down_max;
    ams_mel_ir_forward_right_down_span_v1 frd;
    ams_mel_ir_row_col_span_v1 row_col;
} ams_mel_ir_optical_distortion_map_v1;

/* IRMEL-ADA-010: complete pinned LineOfSightQuaternion (@RequiredIfLOSQuaternion
 * ImageChannel callback). One new record only; it reuses the canonical
 * ams_mel_ir_quaternion_v1 and ams_mel_ir_forward_right_down_v1 unchanged.
 *
 * system_time_ns is getSystemTime().count(): signed nanoseconds, no epoch
 * inferred. q_xyzw is getQ_xyzw() as getQuaternionX/Y/Z/W in that order, in
 * the upstream navigation coordinate frame. pqr_rps is getPqr_rps() as
 * getForward/getRight/getDown: rotation rates about the image coordinate frame
 * axes in radians per second. Every double is copied by plain IEEE assignment:
 * no normalization, sign canonicalization, component reordering, coordinate
 * conversion, Euler conversion or clamping. Non-unit and opposite-sign
 * quaternions, signed zero, subnormal and extreme values are preserved;
 * infinity and NaN keep their class (NaN payload bits are not promised).
 * Receipt is not evidence that the attitude is normalized, accurate or
 * suitable for an independent pointing calculation. */
typedef struct ams_mel_ir_line_of_sight_quaternion_v1 {
    int64_t system_time_ns;
    ams_mel_ir_quaternion_v1 q_xyzw;
    ams_mel_ir_forward_right_down_v1 pqr_rps;
} ams_mel_ir_line_of_sight_quaternion_v1;

/* Complete HotRegion. Every published getter is represented exactly once:
 * getType, getSize, getTop, getLeft, getRight, and getBottom. The geometry and
 * pixel count stay uint16_t exactly as upstream declares them, and no
 * additional geometric semantics are invented. */
typedef struct ams_mel_ir_hot_region_v1 {
    ams_mel_ir_hot_region_type_t type;
    uint16_t size;
    uint16_t top;
    uint16_t left;
    uint16_t right;
    uint16_t bottom;
} ams_mel_ir_hot_region_v1;

/* Borrowed view of the event-owned HotRegion storage. The upstream vector has
 * no published fixed maximum, so the complete vector is deep-copied in its
 * published order. data stays valid until the event owner is closed. */
typedef struct ams_mel_ir_hot_region_span_v1 {
    const ams_mel_ir_hot_region_v1 *data;
    size_t size;
} ams_mel_ir_hot_region_span_v1;

/* Complete CandidateObjectHeader. Every published getter is represented
 * exactly once: getNumberOfCOs, getStackFrameIndex, getCFAR,
 * getValidityFlagBitField, getTOVutcNanoseconds, and getHotRegions (carried by
 * the message-level span).
 *
 * cfar is upstream `float` and is preserved as C binary32; it is deliberately
 * NOT widened to double. tov_utc_ns preserves the signed
 * std::chrono::nanoseconds count. validity_flag_bitfield is carried verbatim
 * and is deliberately NOT decoded. */
typedef struct ams_mel_ir_candidate_object_header_v1 {
    uint16_t number_of_cos;
    uint16_t stack_frame_index;
    float cfar;
    uint16_t validity_flag_bitfield;
    int64_t tov_utc_ns;
} ams_mel_ir_candidate_object_header_v1;

/* Complete CandidateObject. Every published getter is represented exactly
 * once: getSystemTime, getDetectionCategory, getSensorIndex, getSubpixel,
 * getIntensity, getSenRelUnit, getSignalToInterferenceRatio, and
 * getSignalToNoiseRatio.
 *
 * system_time_ns preserves the signed nanosecond count. The canonical
 * ams_mel_ir_row_col_v1 and ams_mel_ir_directional_v1 are reused; no second
 * representation exists. No floating-point value is clamped or normalized and
 * the sensor-relative unit vector is NOT renormalized, because the upstream
 * setters perform no such validation. */
typedef struct ams_mel_ir_candidate_object_v1 {
    int64_t system_time_ns;
    uint32_t detection_category;
    uint32_t sensor_index;
    ams_mel_ir_row_col_v1 subpixel;
    double intensity;
    ams_mel_ir_directional_v1 sensor_relative_unit;
    double signal_to_interference_ratio;
    double signal_to_noise_ratio;
} ams_mel_ir_candidate_object_v1;

/* Borrowed view of the event-owned CandidateObject storage. size is exactly
 * header.number_of_cos: only the meaningful prefix of the fixed 900-entry
 * upstream array is exposed, and trailing storage slots are neither read nor
 * converted. data stays valid until the event owner is closed. */
typedef struct ams_mel_ir_candidate_object_span_v1 {
    const ams_mel_ir_candidate_object_v1 *data;
    size_t size;
} ams_mel_ir_candidate_object_span_v1;

/* Complete CandidateObjectMessage. The message class itself is annotated
 * @RequiredIfBuiltInTracker, the TrackChannel callback that delivers it is
 * @RequiredIfDetectCandidateObjects, and the contained CandidateObject class is
 * @RequiredIfTrack; these are three DISTINCT upstream conditions. The callback
 * annotation is the contract that governs registration here.
 *
 * Upstream declares NO send(CandidateObjectMessage) and NO
 * RequestFor<CandidateObjectMessage>, so this is inbound callback metadata and
 * never an asynchronous request.
 *
 * The canonical ams_mel_ir_sensor_inertial_state_v1 is reused verbatim for
 * getInertialState. Both spans point into storage owned by the native event
 * owner and stay valid until event close, including after the provider channel
 * is destroyed and the provider library is unloaded. */
typedef struct ams_mel_ir_candidate_object_message_v1 {
    ams_mel_ir_candidate_object_header_v1 header;
    ams_mel_ir_sensor_inertial_state_v1 inertial_state;
    ams_mel_ir_hot_region_span_v1 hot_regions;
    ams_mel_ir_candidate_object_span_v1 candidate_objects;
} ams_mel_ir_candidate_object_message_v1;

/* Upstream CandidateObjectPreProc::candidateObjectWithBackground is exactly
 * std::array<std::array<std::int16_t, 3>, 3>: a fixed 3 by 3 patch of
 * intensities around the candidate object. Both dimension constants are
 * published here so a consumer never has to hardcode the shape. */
#define AMS_MEL_IR_CANDIDATE_BACKGROUND_SIDE UINT32_C(3)
#define AMS_MEL_IR_CANDIDATE_BACKGROUND_SAMPLES UINT32_C(9)

/* The one explicit fixed C representation of the upstream 3 by 3 patch. A
 * C++ std::array object is never memcpy'd into this storage: all nine values
 * are copied individually through the published getter.
 *
 * The mapping is ROW-MAJOR and exact:
 *
 *     samples[row * AMS_MEL_IR_CANDIDATE_BACKGROUND_SIDE + column]
 *         == upstream[row][column]      for row, column in 0 .. 2
 *
 * The element width stays upstream int16_t and is deliberately NOT widened. */
typedef struct ams_mel_ir_candidate_background_v1 {
    int16_t samples[9];
} ams_mel_ir_candidate_background_v1;

/* Complete CandidateObjectPreProc. Every published getter is represented
 * exactly once: getSystemTime, getDetectionCategory, getSensorIndex,
 * getSubpixel, getIntensity, getSenRelUnit, getSignalToInterferenceRatio,
 * getSignalToNoiseRatio, getCandidateObjectWithBackground, getClutter,
 * getCandidateObjectQuality, getSirDelta, getInertialState, getEdge,
 * getAzSigma, getElSigma, and getBackgroundNormalizer.
 *
 * system_time_ns preserves the signed std::chrono::nanoseconds count. The
 * canonical ams_mel_ir_row_col_v1, ams_mel_ir_directional_v1, and
 * ams_mel_ir_sensor_inertial_state_v1 are reused; no second representation
 * exists. Each PreProc carries its OWN nested SensorInertialState, distinct
 * from the message-level one.
 *
 * No floating-point value is clamped or normalized: candidate_object_quality
 * is documented upstream as "0 to 1" but the published setter enforces
 * nothing, the sensor-relative unit vector is NOT renormalized, and the two
 * sigma values are carried in whatever units the provider supplied.
 * detection_category is an upstream bitfield and is deliberately NOT decoded.
 *
 * edge is upstream `bool` and is normalized to exactly 0 or 1 so no
 * indeterminate byte crosses the C boundary. */
typedef struct ams_mel_ir_candidate_object_preproc_v1 {
    int64_t system_time_ns;
    uint32_t detection_category;
    uint32_t sensor_index;
    ams_mel_ir_row_col_v1 subpixel;
    double intensity;
    ams_mel_ir_directional_v1 sensor_relative_unit;
    double signal_to_interference_ratio;
    double signal_to_noise_ratio;
    ams_mel_ir_candidate_background_v1 candidate_object_with_background;
    double clutter;
    double candidate_object_quality;
    double sir_delta;
    ams_mel_ir_sensor_inertial_state_v1 inertial_state;
    uint8_t edge;
    double az_sigma;
    double el_sigma;
    double background_normalizer;
} ams_mel_ir_candidate_object_preproc_v1;

/* Borrowed view of the event-owned CandidateObjectPreProc storage. Unlike
 * CandidateObjectMessage, the upstream container here is a
 * std::vector<CandidateObjectPreProc>, which already carries its own explicit
 * size, so size is EXACTLY that vector's size and the COMPLETE vector is
 * deep-copied in its published order.
 *
 * The header's number_of_cos is deliberately NOT used to truncate this span:
 * the pinned headers publish no invariant requiring
 * numberOfCOs == candidateObjectPreProcs.size(), so both values are preserved
 * verbatim rather than an undocumented consistency rule being invented.
 *
 * data stays valid until the event owner is closed. */
typedef struct ams_mel_ir_candidate_object_preproc_span_v1 {
    const ams_mel_ir_candidate_object_preproc_v1 *data;
    size_t size;
} ams_mel_ir_candidate_object_preproc_span_v1;

/* Complete CandidateObjectPreProcMessage. Every published getter is
 * represented exactly once: getCandidateObjectHeader, getSensorInertialState,
 * and getCandidateObjectPreProcs.
 *
 * The TrackChannel callback that delivers it is annotated @Optional and is
 * documented as intended for IR MFAs that use CandidateObjectPreProc.
 * Upstream declares NO send(CandidateObjectPreProcMessage) and NO
 * RequestFor<CandidateObjectPreProcMessage>, so this is inbound callback
 * metadata and never an asynchronous request.
 *
 * ams_mel_ir_candidate_object_header_v1, ams_mel_ir_sensor_inertial_state_v1,
 * and ams_mel_ir_hot_region_span_v1 are reused verbatim. inertial_state is the
 * MESSAGE-level state; each PreProc additionally carries its own. Both spans
 * point into storage owned by the native event owner and stay valid until
 * event close, including after the provider channel is destroyed and the
 * provider library is unloaded. */
typedef struct ams_mel_ir_candidate_object_preproc_message_v1 {
    ams_mel_ir_candidate_object_header_v1 header;
    ams_mel_ir_sensor_inertial_state_v1 inertial_state;
    ams_mel_ir_hot_region_span_v1 hot_regions;
    ams_mel_ir_candidate_object_preproc_span_v1 candidate_object_preprocs;
} ams_mel_ir_candidate_object_preproc_message_v1;

/* Versioned Track metadata event format. Every published TrackChannel-specific
 * metadata callback is implemented: the @RequiredIfTrack IRSTTrackReport
 * family, the @Optional RequestSystemTrackData request, the
 * @RequiredIfDetectCandidateObjects CandidateObjectMessage, and the @Optional
 * CandidateObjectPreProcMessage. A consumer must fail closed on an
 * unrecognized kind. Only the member selected by kind is populated; the others
 * stay zeroed, and every unselected span keeps a NULL data pointer and a zero
 * size.
 *
 * kind is the ONE discriminator for every version of this event. A kind may be
 * introduced whose payload has no storage in an older version record: such an
 * event is still delivered through the older view, with the older view's
 * members zeroed, and the payload is reachable only through the version that
 * declares it. AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE is exactly
 * that case for v1, and AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE
 * is exactly that case for both v1 and v2. */
typedef uint32_t ams_mel_ir_track_metadata_kind_t;
#define AMS_MEL_IR_TRACK_METADATA_IRST_TRACK_REPORT UINT32_C(1)
#define AMS_MEL_IR_TRACK_METADATA_REQUEST_SYSTEM_TRACK_DATA UINT32_C(2)
#define AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE UINT32_C(3)
#define AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE UINT32_C(4)

/* FROZEN. This record has exactly three members and its layout is permanently
 * fixed at the layout published by task 029E. Nothing may ever be appended to
 * it again: docs/c-abi-policy.md prohibits appending fields to an existing
 * fixed-layout record, and the ABI probes assert this exact member set so an
 * accidental future append fails the build's compatibility tests.
 *
 * Historical note: task 029E did append request_system_track_data to this
 * record, which was itself inconsistent with the stated policy. That layout is
 * grandfathered as-is rather than broken a second time. Every later Track
 * metadata addition uses a new version record instead. */
typedef struct ams_mel_ir_track_metadata_event_v1 {
    ams_mel_ir_track_metadata_kind_t kind;
    ams_mel_ir_track_report_v1 track_report;
    ams_mel_ir_request_system_track_data_v1 request_system_track_data;
} ams_mel_ir_track_metadata_event_v1;

/* Track metadata event v2. The complete frozen v1 record is the first member,
 * so offsetof(v2, base) is 0, every v1 payload layout is reused rather than
 * duplicated, and base.kind remains the one discriminator. v2 adds only the
 * @RequiredIfDetectCandidateObjects CandidateObjectMessage payload, whose
 * variable-size storage stays owned by the native event owner exactly as the
 * rest of the event does.
 *
 * A v1 consumer needs no recompilation because CandidateObjectMessage exists:
 * it keeps calling ams_mel_ir_track_metadata_event_view and keeps receiving the
 * unchanged v1 record.
 *
 * FROZEN as of task 029G. v2 has exactly these two members and ends exactly
 * after candidate_object_message. The CandidateObjectPreProcMessage payload
 * was NOT appended here; it went into v3 instead, and the ABI probes assert
 * this exact member set so an accidental future append fails compatibility. */
typedef struct ams_mel_ir_track_metadata_event_v2 {
    ams_mel_ir_track_metadata_event_v1 base;
    ams_mel_ir_candidate_object_message_v1 candidate_object_message;
} ams_mel_ir_track_metadata_event_v2;

/* Track metadata event v3. The complete frozen v2 record is the first member,
 * so offsetof(v3, base) is 0 and sizeof(v3.base) == sizeof(v2). Every earlier
 * payload layout is reused rather than duplicated, and base.base.kind remains
 * the ONE discriminator for every version of this event. v3 adds only the
 * @Optional CandidateObjectPreProcMessage payload, whose variable-size storage
 * stays owned by the native event owner exactly as the rest of the event does.
 *
 * Neither a v1 nor a v2 consumer needs recompilation because
 * CandidateObjectPreProcMessage exists: each keeps calling its own view
 * operation and keeps receiving its own unchanged record. A PreProc event is
 * still delivered through those older views with kind 4, but the PreProc
 * payload is reachable only through
 * ams_mel_ir_track_metadata_event_view_v3. */
typedef struct ams_mel_ir_track_metadata_event_v3 {
    ams_mel_ir_track_metadata_event_v2 base;
    ams_mel_ir_candidate_object_preproc_message_v1
        candidate_object_preproc_message;
} ams_mel_ir_track_metadata_event_v3;

/* Upstream TrackStatus (@RequiredIfTrackUpdate) defines exactly Create = 0,
 * Update = 1, Predict = 2, and Delete = 3 and declares no MaxExclusive value.
 * Input values greater than Delete are AMS_MEL_INVALID_ARGUMENT. */
typedef uint32_t ams_mel_ir_track_status_t;
#define AMS_MEL_IR_TRACK_STATUS_CREATE  UINT32_C(0)
#define AMS_MEL_IR_TRACK_STATUS_UPDATE  UINT32_C(1)
#define AMS_MEL_IR_TRACK_STATUS_PREDICT UINT32_C(2)
#define AMS_MEL_IR_TRACK_STATUS_DELETE  UINT32_C(3)

/* Every published TrackDataUpdate covariance term, exactly 21 doubles. Each
 * upstream setter maps to exactly one field here; no value is clamped,
 * normalized, or reordered. */
typedef struct ams_mel_ir_track_covariance_v1 {
    double xx;
    double xy;
    double xz;
    double x_vx;
    double x_vy;
    double x_vz;

    double yy;
    double yz;
    double y_vx;
    double y_vy;
    double y_vz;

    double zz;
    double z_vx;
    double z_vy;
    double z_vz;

    double vx_vx;
    double vx_vy;
    double vx_vz;

    double vy_vy;
    double vy_vz;

    double vz_vz;
} ams_mel_ir_track_covariance_v1;

/* Complete TrackDataUpdate input. Every upstream setter is represented exactly
 * once: setPlatformId, setCapabilityUUID, setActivityUUID, setTrackId,
 * setEntityUUID, setTrackStatus, setTimeOfValidity, setTimeOfLastUpdate,
 * setTrackPosition, setTrackVelocity, the 21 covariance setters,
 * setManeuverProbability, and setTrackQuality.
 *
 * The two times stay in upstream epoch seconds; they are deliberately NOT
 * converted to nanoseconds. maneuver_probability, track_quality, the covariance
 * terms, and the position/velocity components are copied verbatim, because the
 * upstream setters perform no validation, clamping, or normalization.
 *
 * The canonical ams_mel_ir_directional_v1 is reused for both ECEF vectors; no
 * second XYZ representation exists. Every UCI_ID descriptive label is validated
 * as UTF-8 without an embedded NUL and copied before Submit returns, so no
 * borrowed application string outlives the submit call. */
typedef struct ams_mel_ir_track_data_update_v1 {
    uint32_t platform_id;

    ams_mel_uci_id_v1 capability_uuid;
    ams_mel_uci_id_v1 activity_uuid;

    uint32_t track_id;

    ams_mel_uci_id_v1 entity_uuid;

    ams_mel_ir_track_status_t track_status;

    double time_of_validity_seconds;
    double time_of_last_update_seconds;

    ams_mel_ir_directional_v1 track_position_ecef;
    ams_mel_ir_directional_v1 track_velocity_ecef;

    ams_mel_ir_track_covariance_v1 covariance;

    double maneuver_probability;
    double track_quality;
} ams_mel_ir_track_data_update_v1;

/* Terminal TrackDataUpdate outcome. Reuses the one generic
 * ams_mel_ir_command_status_v1 layout.
 *
 * AMS_MEL_OK: status is valid and error_code is AMS_MEL_ERROR_NONE. A
 * successful CommandStatus whose own state is AMS_MEL_IR_COMMAND_REJECTED is
 * still AMS_MEL_OK: CommandStatus::Rejected is not an ErrorOr rejection.
 * status.reason_description points into immutable request-owned cached storage
 * that stays valid across repeated Wait calls until request_close, never into
 * provider-owned memory.
 *
 * AMS_MEL_COMMAND_REJECTED: error_code is valid, status must be ignored, and
 * the diagnostic carries the provider Error description.
 *
 * AMS_MEL_TIMEOUT: the request is still pending and this record is untouched. */
typedef struct ams_mel_ir_track_update_result_v1 {
    ams_mel_ir_command_status_v1 status;
    ams_mel_error_code_t error_code;
} ams_mel_ir_track_update_result_v1;

/* Complete SystemTrackDataResponse input (@Optional). This is neither
 * @RequiredIfTrack nor @RequiredIfTrackUpdate: it is an optional upstream
 * TrackChannel operation.
 *
 * Every upstream setter is represented exactly once: setSystemTime,
 * setCommandID, setRequestId, setTrackId, setRange, setRangeRate,
 * setRangeError, setRangeRateError, setAzElValid, setInertialAzEl,
 * setAzElError, and setRangeValid.
 *
 * system_time_ns stays signed nanoseconds, matching the upstream
 * chrono::nanoseconds field. The range, range-rate, and error values are
 * copied verbatim in upstream meters and meters/second, and the azimuth and
 * elevation values are copied verbatim in radians: the upstream setters
 * perform no validation, clamping, or normalization, so neither does this
 * ABI.
 *
 * The canonical ams_mel_ir_az_el_v1 is reused for both angle pairs; no second
 * azimuth/elevation representation exists in this ABI.
 *
 * az_el_valid and range_valid use the established uint8_t representation for
 * published bool values and accept only 0 or 1. Any other value is
 * AMS_MEL_INVALID_ARGUMENT. */
typedef struct ams_mel_ir_system_track_data_response_v1 {
    int64_t system_time_ns;

    uint32_t command_id;
    uint32_t request_id;
    uint32_t track_id;

    double range_m;
    double range_rate_mps;
    double range_error_m;
    double range_rate_error_mps;

    uint8_t az_el_valid;
    uint8_t range_valid;

    ams_mel_ir_az_el_v1 inertial_az_el;
    ams_mel_ir_az_el_v1 az_el_error;
} ams_mel_ir_system_track_data_response_v1;

/* Terminal SystemTrackDataResponse outcome. It intentionally matches the
 * TrackDataUpdate result shape, because both upstream operations return
 * RequestFor<CommandStatus>, but it remains a semantically distinct public
 * type rather than an alias.
 *
 * The AMS_MEL_OK / AMS_MEL_COMMAND_REJECTED / AMS_MEL_TIMEOUT semantics are
 * exactly those of ams_mel_ir_track_update_result_v1: a successful
 * CommandStatus whose own state is AMS_MEL_IR_COMMAND_REJECTED is still
 * AMS_MEL_OK, status.reason_description points into immutable request-owned
 * cached storage, and a timeout leaves this record untouched. */
typedef struct ams_mel_ir_track_system_response_result_v1 {
    ams_mel_ir_command_status_v1 status;
    ams_mel_error_code_t error_code;
} ams_mel_ir_track_system_response_result_v1;

/* Optional C2 EraseCommand. Exact pinned EraseCommandType alternatives;
 * there is no MaxExclusive sentinel. Unknown values are rejected. */
typedef uint32_t ams_mel_ir_erase_type_t;
#define AMS_MEL_IR_ERASE_ZEROIZE UINT32_C(0)
#define AMS_MEL_IR_ERASE_CLASSIFIED_DATA_ERASE UINT32_C(1)
#define AMS_MEL_IR_ERASE_DISABLE UINT32_C(2)
#define AMS_MEL_IR_ERASE_CDE_AND_ZEROIZE UINT32_C(3)
typedef struct ams_mel_ir_erase_request ams_mel_ir_erase_request;
typedef struct ams_mel_ir_erase_command_v1 {
    uint32_t command_id;
    ams_mel_ir_erase_type_t erase_type;
} ams_mel_ir_erase_command_v1;
typedef struct ams_mel_ir_erase_result_v1 {
    ams_mel_ir_erase_type_t erase_type;
    ams_mel_error_code_t error_code;
} ams_mel_ir_erase_result_v1;

/* Submission requires Enabled; inputs are copied before the one provider send.
 * Unknown input alternatives never reach the provider. No automatic retry.
 * OK Wait means a successful future return, NOT verified physical erasure.
 * Returned type is independent of the input; unknown/null successful payloads
 * and unknown MEL error codes fail rather than being remapped. Rejected Wait
 * returns the known error_code and complete cached UTF-8 diagnostic (required
 * includes NUL; retry with a larger buffer for the full text).
 * Timeout leaves result untouched and does not cancel/consume. Terminal Wait
 * is cached. Close clears only the observer and never cancels execution.
 * Pending work retains C2/Session/DSO after public owners close. Deferred
 * cleanup failure overrides success/rejection. Serialize handle use vs Close. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_submit_erase(
    ams_mel_ir_c2 *c2, const ams_mel_ir_erase_command_v1 *command,
    ams_mel_ir_erase_request **output, char *diagnostic, size_t capacity,
    size_t *required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_erase_request_wait(
    const ams_mel_ir_erase_request *request, uint32_t timeout_ms,
    ams_mel_ir_erase_result_v1 *result, char *diagnostic, size_t capacity,
    size_t *required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_erase_request_close(
    ams_mel_ir_erase_request **request, char *diagnostic, size_t capacity,
    size_t *required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-008: optional C2Channel::send(SystemTrackDataResponse). This is the
 * C2 overload, independent of ams_mel_ir_track_submit_system_track_data_response:
 * it uses a distinct opaque request type, the C2 lifecycle and C2 request
 * accounting, and never touches Track state. The input is the existing complete
 * ams_mel_ir_system_track_data_response_v1 (same twelve fields, same 0/1 bool
 * rule, no clamping/normalization/zeroing for false validity flags). */
typedef struct ams_mel_ir_c2_system_response_request ams_mel_ir_c2_system_response_request;
/* Semantically distinct C2 terminal outcome reusing the one generic
 * ams_mel_ir_command_status_v1 layout. A successful CommandStatus whose own
 * state is AMS_MEL_IR_COMMAND_REJECTED is still AMS_MEL_OK; only an upstream
 * ErrorOr error is AMS_MEL_COMMAND_REJECTED. status.reason_description points
 * into immutable request-owned cached storage valid until request Close; a
 * timeout leaves this record untouched. OK does NOT mean the provider
 * operationally incorporated the track data. */
typedef struct ams_mel_ir_c2_system_response_result_v1 {
    ams_mel_ir_command_status_v1 status;
    ams_mel_error_code_t error_code;
} ams_mel_ir_c2_system_response_result_v1;

/* Submission requires the C2 channel to be Enabled (Attached, failed or
 * closed report AMS_MEL_PROVIDER_FAILED with no provider call). Invalid
 * Boolean encodings and null/stale arguments are AMS_MEL_INVALID_ARGUMENT
 * before any admission or provider work. The response is copied before the
 * one unlocked provider send; no retry. Session admission exhaustion is
 * AMS_MEL_RESOURCE_EXHAUSTED. Wait semantics: unknown CommandState/CannotComply,
 * malformed reason text, null successful payloads and unknown MEL error codes
 * are AMS_MEL_PROVIDER_FAILED; future exceptions AMS_MEL_PROVIDER_EXCEPTION;
 * a Rejected Wait returns the known error_code and complete cached UTF-8
 * diagnostic (required includes NUL). Timeout neither cancels nor consumes;
 * terminal Wait is cached. Close clears only the observer. Pending work
 * retains C2/Session/DSO after public owners close; deferred cleanup failure
 * overrides success/rejection. Serialize handle use against Close. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_submit_system_track_data_response(
    ams_mel_ir_c2 *c2, const ams_mel_ir_system_track_data_response_v1 *response,
    ams_mel_ir_c2_system_response_request **output, char *diagnostic,
    size_t capacity, size_t *required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_system_response_request_wait(
    const ams_mel_ir_c2_system_response_request *request, uint32_t timeout_ms,
    ams_mel_ir_c2_system_response_result_v1 *result, char *diagnostic,
    size_t capacity, size_t *required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_system_response_request_close(
    ams_mel_ir_c2_system_response_request **request, char *diagnostic,
    size_t capacity, size_t *required) AMS_MEL_NOEXCEPT;

typedef struct ams_mel_foreign_key_v1 {
    ams_mel_string_view_v1 key, system_name;
} ams_mel_foreign_key_v1;
typedef struct ams_mel_installation_details_v1 {
    ams_mel_component_location_v1 location;
    ams_mel_euler_v1 orientation, boresight;
} ams_mel_installation_details_v1;
typedef struct ams_mel_temperature_status_v1 {
    double temperature_c;
    ams_mel_temperature_state_t state;
} ams_mel_temperature_status_v1;
typedef struct ams_mel_mfa_component_v1 {
    ams_mel_uci_id_v1 component_id;
    ams_mel_component_state_t state;
    ams_mel_temperature_status_v1 temperature;
    ams_mel_foreign_key_v1 installation_location_id;
    ams_mel_installation_details_v1 installation_details;
} ams_mel_mfa_component_v1;
typedef struct ams_mel_mfa_component_span_v1 {
    const ams_mel_mfa_component_v1 *data; size_t size;
} ams_mel_mfa_component_span_v1;
typedef struct ams_mel_about_v1 {
    ams_mel_string_view_v1 model, serial_number, software_version;
    ams_mel_string_view_v1 bootloader_software_version, hardware_version;
} ams_mel_about_v1;
typedef struct ams_mel_mfa_status_v1 {
    ams_mel_ir_mfa_state_t state;
    ams_mel_string_view_v1 state_description, mode_description;
    ams_mel_state_transition_status_t transition_status;
    ams_mel_about_v1 about;
    ams_mel_mfa_component_span_v1 components;
} ams_mel_mfa_status_v1;
typedef struct ams_mel_ir_subsystem_dep_info_v1 {
    uint32_t subsystem_id, criticality;
    ams_mel_ir_failure_t failure;
} ams_mel_ir_subsystem_dep_info_v1;
typedef struct ams_mel_ir_subsystem_dep_info_span_v1 {
    const ams_mel_ir_subsystem_dep_info_v1 *data; size_t size;
} ams_mel_ir_subsystem_dep_info_span_v1;
typedef struct ams_mel_ir_version_v1 {
    uint32_t source, major_revision, minor_revision, engineering_revision;
} ams_mel_ir_version_v1;
typedef struct ams_mel_ir_subsystem_csci_info_v1 {
    ams_mel_string_view_v1 csci;
    ams_mel_ir_csci_mode_t mode;
    ams_mel_ir_version_v1 version;
    uint32_t criticality;
    ams_mel_ir_failure_t failure;
    uint32_t bit_report, connection_established;
} ams_mel_ir_subsystem_csci_info_v1;
typedef struct ams_mel_ir_subsystem_csci_info_span_v1 {
    const ams_mel_ir_subsystem_csci_info_v1 *data; size_t size;
} ams_mel_ir_subsystem_csci_info_span_v1;
typedef struct ams_mel_ir_subsystem_status_v1 {
    uint32_t subsystem_id, criticality, status_sequence_number;
    ams_mel_ir_failure_t failure;
    uint32_t subsystem_count;
    ams_mel_ir_subsystem_dep_info_span_v1 subsystems;
    uint32_t csci_count;
    ams_mel_ir_subsystem_csci_info_span_v1 csci;
} ams_mel_ir_subsystem_status_v1;
typedef struct ams_mel_name_value_pair_v1 {
    ams_mel_string_view_v1 name, value;
} ams_mel_name_value_pair_v1;
typedef struct ams_mel_name_value_pair_span_v1 {
    const ams_mel_name_value_pair_v1 *data; size_t size;
} ams_mel_name_value_pair_span_v1;
typedef struct ams_mel_security_artifact_v1 {
    ams_mel_uci_id_v1 component_id, associated_id;
} ams_mel_security_artifact_v1;
typedef struct ams_mel_security_artifact_span_v1 {
    const ams_mel_security_artifact_v1 *data; size_t size;
} ams_mel_security_artifact_span_v1;
typedef struct ams_mel_security_event_v1 {
    ams_mel_security_event_kind_t kind;
    ams_mel_security_category_t category;
    ams_mel_string_view_v1 details;
    ams_mel_uci_id_v1 subsystem_id, service_id, mdf_id;
} ams_mel_security_event_v1;
typedef struct ams_mel_security_audit_record_v1 {
    ams_mel_uci_id_v1 security_event_id;
    int64_t event_timestamp_ns;
    ams_mel_uci_id_v1 subsystem_id;
    ams_mel_security_artifact_span_v1 artifacts;
    ams_mel_security_event_v1 event;
    ams_mel_security_outcome_t outcome;
    ams_mel_security_severity_t severity;
} ams_mel_security_audit_record_v1;
typedef uint32_t ams_mel_ir_health_metadata_kind_t;
#define AMS_MEL_IR_HEALTH_METADATA_MFA_STATUS UINT32_C(1)
#define AMS_MEL_IR_HEALTH_METADATA_BIT_STATUS UINT32_C(2)
#define AMS_MEL_IR_HEALTH_METADATA_SUBSYSTEM_STATUS UINT32_C(3)
#define AMS_MEL_IR_HEALTH_METADATA_DISCRETE_STATUS UINT32_C(4)
#define AMS_MEL_IR_HEALTH_METADATA_SECURITY_AUDIT UINT32_C(5)
#define AMS_MEL_IR_HEALTH_METADATA_MFA_STATUS_DETAILED UINT32_C(6)
typedef struct ams_mel_ir_health_metadata_event_v1 {
    ams_mel_ir_health_metadata_kind_t kind;
    ams_mel_mfa_status_v1 mfa_status;
    ams_mel_bit_status_v1 bit_status;
    ams_mel_ir_subsystem_status_v1 subsystem_status;
    ams_mel_name_value_pair_span_v1 discrete_status;
    ams_mel_security_audit_record_v1 security_audit;
    ams_mel_name_value_pair_span_v1 mfa_status_detailed;
} ams_mel_ir_health_metadata_event_v1;

/* Terminal ModeCmd value. On COMMAND_REJECTED, error_code is populated and
 * the per-call diagnostic contains the provider's validated description. */
typedef struct ams_mel_ir_mode_result_v1 {
    ams_mel_ir_mfa_mode_t mode;
    ams_mel_error_code_t error_code;
} ams_mel_ir_mode_result_v1;

/* On AMS_MEL_OK, value is the completed upstream Return; Return::Fail is still
 * AMS_MEL_OK, and error_code is AMS_MEL_ERROR_NONE for every normal Return
 * completion. On AMS_MEL_COMMAND_REJECTED, error_code contains the mapped MEL
 * error and the per-call diagnostic contains its description. For provider or
 * facade failure statuses, output fields must not be treated as successful
 * values. */
typedef struct ams_mel_ir_return_result_v1 {
    ams_mel_ir_return_t value;
    ams_mel_error_code_t error_code;
} ams_mel_ir_return_result_v1;

/* Metadata copied with each Mono8 frame. Times retain upstream nanoseconds;
 * FOV values retain upstream radians. image_flags is a bitset (1 << ImageFlag).
 */
typedef struct ams_mel_ir_frame_v1 {
    int64_t system_time_ns;
    int64_t integration_time_ns;
    uint32_t width;
    uint32_t height;
    uint32_t bits_per_pixel;
    uint32_t number_of_bands;
    double horizontal_fov_rad;
    double vertical_fov_rad;
    ams_mel_ir_pixel_format_t pixel_format;
    uint32_t frame_id;
    uint32_t subframe_id;
    uint32_t subframe_total;
    ams_mel_ir_image_type_t image_type;
    ams_mel_ir_image_flip_t image_flip;
    uint32_t image_flags;
    double dither_row;
    double dither_column;
    uint32_t row_offset;
    uint32_t column_offset;
    uint8_t band_index;
    uint8_t reserved[7];
    uint8_t *pixels;
    size_t pixel_capacity;
    size_t pixel_required;
} ams_mel_ir_frame_v1;

/* Complete immutable FrameHeader snapshot.  Unlike the legacy frame_v1 this
 * record is borrowed from an opaque owner and may contain nested spans. */
typedef struct ams_mel_ir_contributing_sensor_v1 {
    ams_mel_component_location_v1 location;
    uint32_t sensor_id;
} ams_mel_ir_contributing_sensor_v1;
typedef struct ams_mel_ir_nav_error_v1 { double x, y, z, w; } ams_mel_ir_nav_error_v1;
typedef uint32_t ams_mel_ir_orientation_kind_t;
#define AMS_MEL_IR_ORIENTATION_EULER UINT32_C(0)
#define AMS_MEL_IR_ORIENTATION_QUATERNION UINT32_C(1)
typedef struct ams_mel_ir_orientation_v1 {
    ams_mel_ir_orientation_kind_t kind;
    ams_mel_euler_v1 euler;
    ams_mel_ir_quaternion_v1 quaternion;
} ams_mel_ir_orientation_v1;
typedef struct ams_mel_ir_sensor_nav_state_v1 {
    ams_mel_ir_directional_v1 position;
    ams_mel_ir_nav_error_v1 position_error;
    ams_mel_ir_directional_v1 velocity;
    ams_mel_ir_nav_error_v1 velocity_error;
    ams_mel_ir_directional_v1 acceleration;
    ams_mel_ir_nav_error_v1 acceleration_error;
    ams_mel_ir_orientation_v1 orientation;
    ams_mel_ir_nav_error_v1 orientation_error;
    ams_mel_ir_orientation_v1 orientation_velocity;
    ams_mel_ir_nav_error_v1 orientation_velocity_error;
    ams_mel_ir_orientation_v1 orientation_acceleration;
    ams_mel_ir_nav_error_v1 orientation_acceleration_error;
    uint32_t coordinate_system;
} ams_mel_ir_sensor_nav_state_v1;
typedef struct ams_mel_ir_sensor_inertial_state_span_v1 {
    const ams_mel_ir_sensor_inertial_state_v1 *data; size_t size;
} ams_mel_ir_sensor_inertial_state_span_v1;
typedef struct ams_mel_ir_sensor_nav_state_span_v1 {
    const ams_mel_ir_sensor_nav_state_v1 *data; size_t size;
} ams_mel_ir_sensor_nav_state_span_v1;
typedef struct ams_mel_ir_frame_snapshot_v1 {
    int64_t system_time_ns, integration_time_ns;
    uint32_t width, height, bits_per_pixel, number_of_bands;
    double horizontal_fov_rad, vertical_fov_rad;
    ams_mel_ir_contributing_sensor_v1 contributing_sensor;
    uint32_t pixel_format, frame_id, subframe_id, subframe_total, image_type, image_flip;
    ams_mel_u32_span_v1 image_flags;
    double dither_row, dither_column;
    uint32_t row_offset, column_offset;
    ams_mel_ir_sensor_inertial_state_span_v1 sensor_inertial_states;
    ams_mel_ir_sensor_nav_state_span_v1 sensor_nav_states;
    uint8_t band_index;
    ams_mel_u8_span_v1 pixels;
} ams_mel_ir_frame_snapshot_v1;

/* Bridge agreements, not MEL pixel formats. Each profile fixes
 * single-band Mono, one byte-aligned scalar per column, frame bpp equal
 * to storage bits, tight rows and no final padding. No byte conversion. */
#define AMS_MEL_IR_TIGHT_U8 UINT32_C(1)
#define AMS_MEL_IR_TIGHT_U16 UINT32_C(2)
/* IEEE 754 binary32, never an unsigned integer or inferred from bpp. */
#define AMS_MEL_IR_TIGHT_F32 UINT32_C(3)
#define AMS_MEL_IR_ORDER_LITTLE UINT32_C(1)
#define AMS_MEL_IR_ORDER_BIG UINT32_C(2)
#define AMS_MEL_IR_ALIGN_FULL UINT32_C(0)
#define AMS_MEL_IR_ALIGN_LSB UINT32_C(1)
#define AMS_MEL_IR_ALIGN_MSB UINT32_C(2)
typedef struct ams_mel_ir_acquisition_v1 {
    uint32_t profile, bit_depth, byte_order, alignment;
} ams_mel_ir_acquisition_v1;

typedef struct ams_mel_ir_representation_v1 {
    ams_mel_ir_acquisition_v1 admitted;
    size_t row_pitch_bytes;
} ams_mel_ir_representation_v1;

typedef struct ams_mel_ir_stream_counters_v1 {
    uint64_t frames_received;
    uint64_t frames_dropped_queue_full;
    uint64_t malformed_or_unsupported_frames;
} ams_mel_ir_stream_counters_v1;

/* Complete upstream mel::VersionInfo value represented without C++ storage.
 * api_version and library_version are provider values, not facade versions.
 * String capacities and required sizes count bytes including the trailing NUL.
 * Strings are UTF-8 in this profile and are copied into caller-owned buffers.
 */
typedef struct ams_mel_provider_version_v1 {
    uint32_t api_version;
    uint32_t library_version;
    char *vendor;
    size_t vendor_capacity;
    size_t vendor_required;
    char *description;
    size_t description_capacity;
    size_t description_required;
} ams_mel_provider_version_v1;

/* Writes both fields on success. NULL returns AMS_MEL_INVALID_ARGUMENT.
 * out_version must point to valid, writable storage for this exact record.
 * No allocation, provider load, global mutation, or callback is performed.
 * Safe to call concurrently with independent output records.
 */
AMS_MEL_API ams_mel_status_t ams_mel_get_abi_version(
    ams_mel_abi_version_v1 *out_version) AMS_MEL_NOEXCEPT;

/* Final shutdown fence, shared by all IR and RF owners using this instance of
 * the facade. Stop application work and close provider-backed owners, including
 * independent Buffer owners and frame leases; synchronize other threads before
 * normal exit. Existing handles can still be used and closed after this call
 * begins, but top-level opens not already admitted are refused before loading
 * a provider, with AMS_MEL_LIBRARY_LOAD_FAILED.
 * Even a zero-time poll or a timeout closes that admission permanently.
 *
 * AMS_MEL_OK means all facade loader references have been released, their
 * dlclose calls returned successfully, and all facade completion workers have
 * been joined. It does not certify disposal of independent provider loader
 * references, provider-owned threads or arbitrary callbacks. Request result
 * availability is not this fence. Shutdown neither closes handles, cancels
 * work nor forces unload. Live owners, unsettled futures and intentionally
 * retained libraries can cause AMS_MEL_TIMEOUT indefinitely. A failure or
 * timeout is not permission to proceed with ordinary process termination.
 *
 * timeout_ms bounds synchronization waiting; zero polls. Concurrent calls
 * have independent deadlines. Repeated calls retry the same drain; after OK,
 * valid calls remain successful. Invalid diagnostic storage, or reentry on a
 * facade provider-call, loader, or completion-worker stack, returns
 * AMS_MEL_INVALID_ARGUMENT without changing admission. Do not call from any
 * provider callback. See docs/native-qa-003-production-shutdown-quiescence.md.
 */
AMS_MEL_API ams_mel_status_t ams_mel_shutdown(
    uint32_t timeout_ms, char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Opens library_path with the platform dynamic loader, resolves the pinned IR
 * MEL getAPI_Manager/getControl C-linkage exports, creates both objects, and
 * calls Control::init(aperture_config_id). All input strings must be valid,
 * NUL-terminated UTF-8. out_session must point to a NULL owner. On every
 * failure it remains NULL. A successful handle is uniquely owned by the caller.
 * diagnostic is optional. Diagnostics are valid UTF-8. When supplied,
 * diagnostic_required receives the untruncated byte count including NUL;
 * diagnostic may be truncated to a valid UTF-8 prefix that fits capacity.
 */
AMS_MEL_API ams_mel_status_t ams_mel_session_open(
    const char *library_path,
    const char *instance,
    const char *aperture_config_id,
    ams_mel_session **out_session,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Options are copied at open; NULL options are invalid. A nonzero bound is
 * shared by all asynchronous RequestFor operations on this Session. Admission
 * refusal precedes provider send and reports AMS_MEL_RESOURCE_EXHAUSTED with
 * "async request limit reached". There is no internal queue or retry. */
AMS_MEL_API ams_mel_status_t ams_mel_session_open_with_options(
    const char *library_path,
    const char *instance,
    const char *aperture_config_id,
    const ams_mel_session_options_v1 *options,
    ams_mel_session **out_session,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Queries Control::getVersionInfo. On success every field is written and both
 * strings are complete. With NULL/zero string buffers, or insufficient
 * capacity, returns AMS_MEL_BUFFER_TOO_SMALL, writes only *_required, and does
 * not modify numeric fields or buffers. The session must be a live handle
 * returned by open; arbitrary or dangling pointers are outside the contract.
 */
AMS_MEL_API ams_mel_status_t ams_mel_session_get_provider_version(
    const ams_mel_session *session,
    ams_mel_provider_version_v1 *out_version,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Clears the caller's owner. If children or admitted operations still use the
 * Session, destruction of Control then API_Manager and provider-library release
 * are deferred. This is not a shutdown fence; see ams_mel_shutdown. Passing an
 * owner already cleared to NULL is a successful no-op. session itself must not
 * be NULL. No other thread may use the same session while this operation runs.
 */
AMS_MEL_API ams_mel_status_t ams_mel_session_close(
    ams_mel_session **session,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Creates and attaches one IRSTImage channel. The stream retains the provider
 * lifetime independently of the parent session. The session and stream calls
 * must be externally serialized during open/close. out_stream must be NULL.
 * Provider callbacks are internally synchronized with receive and counters.
 * At most one thread may execute receive for a given stream at a time.
 * Start/stop/close on the same stream must otherwise be externally serialized;
 * stop may run while one receive waits and will wake it as STREAM_STOPPED.
 */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_open(
    const ams_mel_session *session,
    const ams_mel_ir_stream_config_v1 *config,
    ams_mel_ir_stream **out_stream,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* As stream_open, but copies a required external session/channel agreement:
 * TIGHT_U16 capability depth 10/12/14 with LSB or MSB alignment, or 16
 * with FULL; TIGHT_F32 depth 32 with FULL (no integer significance).
 * LITTLE or BIG required. TIGHT_F32 also checks the attached capability's
 * channel UUID and label. MEL cannot verify encoding or byte order.
 * Nominal pitch must be width*2 or width*4 respectively; each frame must independently
 * be tight for its actual dimensions (MEL has no frame stride getter).
 * Both unversioned receives return INITIALIZATION_FAILED without dequeue. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_open_v2(
    const ams_mel_session *session, const ams_mel_ir_stream_config_v1 *config,
    const ams_mel_ir_acquisition_v1 *agreement, ams_mel_ir_stream **out_stream,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* On first acquisition Start, calls getBuffer/init/registerBuffer for every
 * configured internal buffer, then enables the channel. After a successful
 * standalone Disable, Start reuses internal and current application registrations.
 * Partial failure poisons the stream; unresolved registrations prevent teardown.
 * Start cannot retry a failed provider path or a terminal Stop.
 */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_start(
    ams_mel_ir_stream *stream,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Attach an ImageChannel independently of its image layout. No getBuffer,
 * image storage, init or registerBuffer calls occur, including at stream_start:
 * Start only enables this channel, not acquisition. The existing Image command,
 * metadata, capability and weak common-channel APIs use the returned owner.
 * stream_receive and stream_receive_snapshot return INITIALIZATION_FAILED with
 * a diagnostic in this mode, even after Start. Stop/Close and pending-request,
 * callback, uncertain-release/detach retention rules are those of stream_open.
 * Lifecycle calls must be externally serialized as for acquisition owners.
 */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_control_open(
    const ams_mel_session *session,
    const ams_mel_ir_image_control_config_v1 *config,
    ams_mel_ir_stream **out_stream,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Waits at most timeout_ms for a copied frame. A zero timeout polls. Timeout is
 * not cancellation. pixels is caller-owned. BUFFER_TOO_SMALL writes only
 * pixel_required and leaves the queued frame available; no partial frame is
 * returned. One successful call removes one frame from the queue. At most one
 * receive operation may consume a stream at a time. Frames already queued are
 * drained before STREAM_STOPPED or PROVIDER_FAILED is returned.
 * The copied output remains valid in caller storage until the caller changes it.
 */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_receive(
    ams_mel_ir_stream *stream,
    uint32_t timeout_ms,
    ams_mel_ir_frame_v1 *out_frame,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Both receive operations consume the same FIFO; externally serialize all
 * receive calls for a stream. The returned immutable owner is independent of
 * stream, Session, and provider lifetime until snapshot_close. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_receive_snapshot(
    ams_mel_ir_stream *stream, uint32_t timeout_ms,
    ams_mel_ir_frame_snapshot **out_snapshot, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Same FIFO, timeout, snapshot_view and snapshot_close as above. Accepts
 * all profiles. On success also copies the queued representation; combine
 * with snapshot_view for frame fields and pixels.size (payload bytes).
 * Legacy Mono8 returns TIGHT_U8, depth 8, order 0 and FULL alignment. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_receive_snapshot_v2(
    ams_mel_ir_stream *stream, uint32_t timeout_ms, ams_mel_ir_frame_snapshot **out_snapshot,
    ams_mel_ir_representation_v1 *out_representation, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Deep-copy ImageChannel capability snapshot. The returned owner remains valid
 * after Image_Stream, Session, and provider-library teardown. This call must be
 * externally serialized with stream_start, stream_stop, and stream_close. It
 * may execute while provider frame callbacks are occurring. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_get_capabilities(
    ams_mel_ir_stream *stream, ams_mel_ir_channel_capability **out_capability,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_frame_snapshot_view(
    const ams_mel_ir_frame_snapshot *snapshot,
    const ams_mel_ir_frame_snapshot_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

typedef struct ams_mel_ir_frame_storage_bounds_v1 {
    uint64_t allocation_bytes;      /* Registered host allocation size. */
    uint64_t buffer_capacity_bytes; /* Capacity reported at admission. */
    uint64_t buffer_offset_bytes;   /* From the allocation base; zero for admitted frames. */
    uint64_t image_offset_bytes;    /* From the allocation base, not a sensor coordinate. */
    uint64_t image_bytes;           /* Exact validated readable image extent. */
} ams_mel_ir_frame_storage_bounds_v1;

/* Copies admission-time scalars from a live validated frame snapshot. The
 * copy does not grant storage access or retain any owner. No provider call
 * is made. Serialize with snapshot return/close; a live snapshot remains
 * queryable after logical parent closure. NULL arguments are invalid and
 * leave the output untouched. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_frame_snapshot_storage_bounds_v1(
    const ams_mel_ir_frame_snapshot *snapshot,
    ams_mel_ir_frame_storage_bounds_v1 *out_bounds) AMS_MEL_NOEXCEPT;

AMS_MEL_API ams_mel_status_t ams_mel_ir_frame_snapshot_close(
    ams_mel_ir_frame_snapshot **snapshot, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Same result/consumption rules as checkout_lease_close_v1. Report the
 * individual release separately from the existing final-child Image cleanup
 * path. NOT_OBSERVED does not mean teardown completed or was required;
 * DEFERRED means outstanding obligations blocked this cleanup attempt (which
 * may remain blocked indefinitely). This never observes Session shutdown. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_frame_snapshot_close_v1(
    ams_mel_ir_frame_snapshot **snapshot, ams_mel_ir_release_result_v1 *result,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_get_counters(
    const ams_mel_ir_stream *stream,
    ams_mel_ir_stream_counters_v1 *out_counters,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* BadPixelList is the sole Image metadata event in Task 024. The FIFO is
 * bounded DROP-INCOMING; at most one receive may execute per owner. Metadata
 * open must be externally serialized with stream_start, stream_stop, and
 * stream_close. Provider callbacks may execute synchronously during open. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_metadata_open(
    ams_mel_ir_stream *stream, size_t queue_capacity,
    ams_mel_ir_image_metadata **out_metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

enum {
    AMS_MEL_IR_IMAGE_SELECT_BAD_PIXEL_LIST = 1,
    AMS_MEL_IR_IMAGE_SELECT_LINE_OF_SIGHT_REPORT = 2,
    AMS_MEL_IR_IMAGE_SELECT_LINE_OF_SIGHT_EULER = 4,
    AMS_MEL_IR_IMAGE_SELECT_NAVIGATION_RESPONSE = 8
};

/* Uses the same owner, queue and one-shot as the legacy (all-four) open.
 * selection is a nonempty OR of the above flags; other bits are rejected
 * without consuming the one-shot. Only selected overloads are attempted,
 * in legacy order. The first refusal/exception fails open without publishing
 * an owner; any retained callbacks remain safe and inactive. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_metadata_open_v2(
    ams_mel_ir_stream *stream, size_t queue_capacity, uint32_t selection,
    ams_mel_ir_image_metadata **out_metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_metadata_receive(
    ams_mel_ir_image_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_image_metadata_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_metadata_get_counters(
    const ams_mel_ir_image_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent and nonblocking. It does not unregister the provider callback.
 * Close must not race receive or counters using the same public metadata
 * handle. Provider callbacks may race public close safely because callback
 * state is stream-owned. Event handles remain independent. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_metadata_close(
    ams_mel_ir_image_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_metadata_event_view(
    const ams_mel_ir_image_metadata_event *event,
    const ams_mel_ir_image_metadata_event_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_metadata_event_close(
    ams_mel_ir_image_metadata_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* NavigationReport input is synchronously copied before send. Submission is
 * valid only while the stream is logically Attached or Running; it does not
 * require a prior Start. Provider send() may synchronously invoke the
 * registered NavigationReportResp metadata callback before returning the
 * future, so the adapter calls send() with neither the frame callback mutex
 * nor the Image metadata mutex held. The returned request remains valid
 * independently of the public Image_Stream and Session owners; Image_Stream
 * Close with a pending request performs logical close and defers provider
 * teardown to final request completion. Provider unload is forbidden while
 * any request/future/callback may still use provider code or provider-owned
 * objects. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_submit_navigation_report(
    ams_mel_ir_stream *stream,
    const ams_mel_navigation_report_v1 *report,
    ams_mel_ir_navigation_request **out_request,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Waits finitely for completion. A zero timeout polls. Timeout is not
 * cancellation and never consumes the pending request; the adapter completion
 * worker is the only future::get() caller. A terminal result is cached
 * permanently, so Wait may be repeated, including Wait(0) after terminal
 * completion, and returns the identical cached result even with a differently
 * sized diagnostic buffer. Close must not race Wait using the same request
 * handle. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_navigation_request_wait(
    const ams_mel_ir_navigation_request *request,
    uint32_t timeout_ms,
    ams_mel_ir_navigation_result_v1 *out_result,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Drops only the public request owner. It is idempotent, nonblocking, and is
 * not cancellation: a pending worker/future continues to own its completion
 * state and the Image stream state until the future itself completes. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_navigation_request_close(
    ams_mel_ir_navigation_request **request,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Stops acceptance, calls disable, detaches, destroys the provider channel,
 * waits for adapter callbacks already in flight, then destroys buffers/storage.
 * Calls are idempotent after a successful stop. disable is not treated as a
 * callback-quiescence boundary. Provider cleanup failure poisons the stream and
 * is reported as PROVIDER_FAILED; callback-accessible resources are retained
 * when a safe channel-destruction boundary cannot be established.
 */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_stop(
    ams_mel_ir_stream *stream,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Stops if necessary and releases retained provider state. The unique owner is
 * cleared after safe teardown even when teardown reports PROVIDER_FAILED.
 * If safe teardown cannot be established, the owner remains for a later retry.
 * Closing an already-cleared owner succeeds.
 */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_close(
    ams_mel_ir_stream **stream,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Attaches only a published CommandAndControl channel after checking both the
 * Control capability list and attached channel type/capability. The C2 owner
 * retains SessionState independently of the public Session owner. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_open(
    const ams_mel_session *session,
    const ams_mel_ir_c2_config_v1 *config,
    ams_mel_ir_c2 **out_c2,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Explicitly enables the attached C2 channel. Submission never implicitly
 * enables it. Enable, submit, and close calls using the same C2 owner must be
 * externally serialized. Parent Session close rules remain unchanged. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_enable(
    ams_mel_ir_c2 *c2,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Sends exactly Operate/TaskSched with default ScanParam. On success publishes
 * an asynchronous request owner without waiting for its future. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_submit_operate(
    ams_mel_ir_c2 *c2,
    uint32_t command_id,
    ams_mel_ir_mode_request **out_request,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Copies a complete published ModeCmd before provider send. Unknown enum
 * values, MaxExclusive, and Boolean values other than 0/1 are rejected. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_submit_mode(
    ams_mel_ir_c2 *c2,
    const ams_mel_ir_mode_command_v1 *command,
    ams_mel_ir_mode_request **out_request,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Waits finitely for completion. TIMEOUT neither consumes nor cancels. A
 * terminal result is cached, so repeated waits are inspectable and future::get
 * is performed once by the adapter completion worker. Wait may be repeated,
 * but close must not race a wait using the same request handle. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_mode_request_wait(
    const ams_mel_ir_mode_request *request,
    uint32_t timeout_ms,
    ams_mel_ir_mode_result_v1 *out_result,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Drops only the public request owner. It is idempotent, nonblocking, and does
 * not cancel pending provider work. Internal ownership survives to completion. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_mode_request_close(
    ams_mel_ir_mode_request **request,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Sends the pinned-provider-compatible BIT profile: command ID plus empty
 * initiate, cancel, and clear-fault lists. Payload-bearing BIT is not exposed. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_submit_bit_noop(
    ams_mel_ir_c2 *c2,
    uint32_t command_id,
    ams_mel_ir_return_request **out_request,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* All borrowed spans and UTF-8 views are synchronously copied before send.
 * Null span data is valid only for size zero. Multiple populated BIT choices
 * are preserved so the provider can apply the published precedence rule. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_submit_bit(
    ams_mel_ir_c2 *c2,
    const ams_mel_ir_bit_command_v1 *command,
    ams_mel_ir_return_request **out_request,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Config is an opaque validated UTF-8 string and may be empty. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_submit_config_set(
    ams_mel_ir_c2 *c2,
    const ams_mel_ir_config_set_command_v1 *command,
    ams_mel_ir_return_request **out_request,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Application-owned registration: C2, Health, Instrumentation, Track, Scheduling, Stacked
 * and Image, attached and disabled, same native Session graph only.
 * Image acquisition: buffer_count internal plus at most 16 application buffers
 * each at least buffer_size bytes. Drain all frames and leases before changing
 * membership. Disable preserves registrations; unregister before Stop/Close.
 * Ownership is not transferred. Close and property/byte/flag access refuse while
 * registered or uncertain. This does not transfer instrumentation-data payloads.
 * A refusal/exception after provider entry retains the association for explicit
 * unregister cleanup. Successful unregister is not callback quiescence; extra
 * provider ownership and unresolved Image checkouts continue to block access
 * and closure. result is the exact Return, UINT32_MAX when none was obtained.
 * Externally serialize handle lifetime; competing admitted lifecycle calls
 * reject rather than wait for provider reentry. Never calls Buffer::release. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_register_buffer(
    const ams_mel_ir_channel *channel, ams_mel_ir_buffer *buffer,
    ams_mel_ir_return_t *result, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_unregister_buffer(
    const ams_mel_ir_channel *channel, ams_mel_ir_buffer *buffer,
    ams_mel_ir_return_t *result, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Common inherited Channel services are valid while attached or enabled. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_send_keepalive(
    ams_mel_ir_c2 *c2, ams_mel_ir_return_request **out_request,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_submit_comms_test(
    ams_mel_ir_c2 *c2,
    const ams_mel_ir_channel_comms_test_request_v1 *request,
    ams_mel_ir_channel_comms_request **out_request,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_comms_request_wait(
    const ams_mel_ir_channel_comms_request *request, uint32_t timeout_ms,
    ams_mel_ir_channel_comms_test_result_v1 *out_result,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_comms_request_close(
    ams_mel_ir_channel_comms_request **request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_get_capabilities(
    ams_mel_ir_c2 *c2, ams_mel_ir_channel_capability **out_capability,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Discover before attachment: advertised identities select channels, but do
 * not prove that any sensor operation works. Copies the complete Control list
 * in provider order, including empty lists and unconfigured zero image fields.
 * Serialize creation against Session closure and other provider operations.
 * Lists and retrieved entries own immutable bridge data, not provider objects;
 * either may outlive the Session and each other. Indices are zero-based.
 * Output owner slots must initially be NULL and remain NULL on failure.
 * Close accepts a NULL owner value and clears the slot. As with other opaque
 * owners, handles must be live, of the correct type, and closed exactly once;
 * serialize access against closing the same handle. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_capability_list_create(
    ams_mel_session *session, ams_mel_ir_capability_list **out_list,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_capability_list_count(
    const ams_mel_ir_capability_list *list, size_t *out_count,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_capability_list_get(
    const ams_mel_ir_capability_list *list, size_t index,
    ams_mel_ir_channel_capability **out_capability,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_capability_list_close(
    ams_mel_ir_capability_list **list, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_capability_view(
    const ams_mel_ir_channel_capability *capability,
    const ams_mel_ir_channel_capability_v1 **out_view,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_capability_close(
    ams_mel_ir_channel_capability **capability, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Registers the three required C2-specific metadata callbacks in this order:
 * BIT_Configuration, CommandStatus, BIT_Status. The queue exists before the
 * first registration and uses bounded FIFO DROP-INCOMING. Registration is
 * attempted at most once per C2 channel. There is no upstream unregister;
 * callback state survives public close and partial registration failure until
 * provider C2 channel destruction. This call does not enable C2. Metadata open
 * must be externally serialized with C2 enable, submit, and close operations. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_metadata_open(
    ams_mel_ir_c2 *c2, size_t queue_capacity,
    ams_mel_ir_c2_metadata **out_metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

#define AMS_MEL_IR_C2_SELECT_BIT_CONFIGURATION UINT32_C(1)
#define AMS_MEL_IR_C2_SELECT_COMMAND_STATUS    UINT32_C(2)
#define AMS_MEL_IR_C2_SELECT_BIT_STATUS        UINT32_C(4)

/* Same one-shot, queue and registration order as legacy Open. Zero and
 * unknown bits are invalid without consuming the attempt. Only selected
 * families are registered, stopping at the first refusal or exception.
 * Retained callbacks are inactive on failure and no owner is published.
 * Communications, Camera Protection and calibration are independent.
 * Serialize with other operations on the C2 owner except competing metadata
 * Open calls with distinct output storage. If provider registration reenters
 * C2 Close, teardown is deferred and Open does not publish an owner. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_metadata_open_v2(
    ams_mel_ir_c2 *c2, size_t queue_capacity, uint32_t selection,
    ams_mel_ir_c2_metadata **out_metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Registers the inherited CommsTest callback into this existing queue exactly
 * once. Failure does not release callback-accessible state and cannot be retried. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_metadata_register_comms_test(
    ams_mel_ir_c2_metadata *metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Finite wait; zero polls and timeout is not cancellation. At most one receive
 * may run per owner. Queued events drain before STOPPED or PROVIDER_FAILED. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_metadata_receive(
    ams_mel_ir_c2_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_c2_metadata_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_metadata_get_counters(
    const ams_mel_ir_c2_metadata *metadata,
    ams_mel_ir_c2_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent and nonblocking. It deactivates public consumption/enqueueing but
 * cannot unregister provider callbacks and does not close C2 or requests.
 * Close must not race another call using this public metadata handle. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_metadata_close(
    ams_mel_ir_c2_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* The view and all nested pointers borrow immutable adapter-owned event storage
 * and remain valid only until event_close. The event itself is independent of
 * metadata, C2, Session, and provider-library lifetime. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_metadata_event_view(
    const ams_mel_ir_c2_metadata_event *event,
    const ams_mel_ir_c2_metadata_event_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_metadata_event_close(
    ams_mel_ir_c2_metadata_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Generic RequestFor<Return> wait. Return::Fail is a normal AMS_MEL_OK result;
 * it is not a provider/facade failure. Terminal results are cached exactly as
 * for mode requests, and timeout neither consumes nor cancels the request. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_return_request_wait(
    const ams_mel_ir_return_request *request,
    uint32_t timeout_ms,
    ams_mel_ir_return_result_v1 *out_result,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Idempotent and nonblocking. Drops only the public owner and does not cancel
 * pending provider work. Close must not race wait on the same owner. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_return_request_close(
    ams_mel_ir_return_request **request,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Stops new submissions. With no requests, disables and detaches synchronously.
 * In-flight requests defer cleanup until the final completion and retain the
 * provider/library meanwhile. A synchronous detach failure retains the public
 * owner for a later close retry. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_close(
    ams_mel_ir_c2 **c2,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* HealthAndStatus owner. Metadata registration and capability snapshots are
 * valid while attached or enabled. Close retains the owner when detach fails. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_open(
    const ams_mel_session *session, const ams_mel_ir_health_config_v1 *config,
    ams_mel_ir_health **out_health, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_enable(
    ams_mel_ir_health *health, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_get_capabilities(
    ams_mel_ir_health *health, ams_mel_ir_channel_capability **out_capability,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_close(
    ams_mel_ir_health **health, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Registration order is MFA_Status, BIT_Status, SubsystemStatusResp,
 * DiscreteStatus, MFA_SecurityAuditRecord, MFA_StatusDetailed. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_metadata_open(
    ams_mel_ir_health *health, size_t queue_capacity,
    ams_mel_ir_health_metadata **out_metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Selection bits, in legacy registration order (not event kind values). */
#define AMS_MEL_IR_HEALTH_SELECT_MFA_STATUS          UINT32_C(1)
#define AMS_MEL_IR_HEALTH_SELECT_BIT_STATUS          UINT32_C(2)
#define AMS_MEL_IR_HEALTH_SELECT_SUBSYSTEM_STATUS    UINT32_C(4)
#define AMS_MEL_IR_HEALTH_SELECT_DISCRETE_STATUS     UINT32_C(8)
#define AMS_MEL_IR_HEALTH_SELECT_SECURITY_AUDIT      UINT32_C(16)
#define AMS_MEL_IR_HEALTH_SELECT_MFA_STATUS_DETAILED UINT32_C(32)

/* Same owner, queue, registration order and one-shot as legacy open. Zero and
 * unknown mask bits are invalid and do not consume the attempt. Only selected
 * callbacks are requested. The first refusal or exception publishes no owner;
 * any retained callbacks are inactive. NUC and common metadata are independent. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_metadata_open_v2(
    ams_mel_ir_health *health, size_t queue_capacity, uint32_t selection,
    ams_mel_ir_health_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

AMS_MEL_API ams_mel_status_t ams_mel_ir_health_metadata_receive(
    ams_mel_ir_health_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_health_metadata_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_metadata_get_counters(
    const ams_mel_ir_health_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_metadata_close(
    ams_mel_ir_health_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_metadata_event_view(
    const ams_mel_ir_health_metadata_event *event,
    const ams_mel_ir_health_metadata_event_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_metadata_event_close(
    ams_mel_ir_health_metadata_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-002 opt-in NUC_TempData reception. NUC is @Optional upstream, so
 * the existing Image/Health metadata Open operations never register it and
 * are unaffected by a provider that lacks it. Each open registers exactly the
 * upstream NUC_TempData callback on its own channel family, once per channel
 * (a failed attempt also consumes the one shot). Registration may deliver
 * synchronously. out_registration (nullable) receives the mapped upstream
 * Return whenever registerMetadataCallback returned one, so NOT_SUPPORTED is
 * distinguishable from FAIL; it is left unchanged otherwise. Any non-Success
 * Return yields AMS_MEL_PROVIDER_FAILED, a throw AMS_MEL_PROVIDER_EXCEPTION;
 * failure publishes no owner and leaves retained callback state inactive
 * (upstream has no unregister). Events are copied before the callback
 * returns into one bounded drop-incoming queue; null/unknown-enum/allocation
 * failures are counted as malformed. Image: the owner stops with the stream.
 * Health: the owner stops when the channel is destroyed, after in-flight NUC
 * callbacks drain. Late provider callbacks remain memory-safe. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_nuc_open(
    ams_mel_ir_stream *stream, size_t queue_capacity,
    ams_mel_ir_nuc_metadata **out_metadata, ams_mel_ir_return_t *out_registration,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_nuc_open(
    ams_mel_ir_health *health, size_t queue_capacity,
    ams_mel_ir_nuc_metadata **out_metadata, ams_mel_ir_return_t *out_registration,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* TIMEOUT while active and empty; STREAM_STOPPED once inactive/stopped and
 * empty; PROVIDER_FAILED after an uncertain Health detach. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_nuc_receive(
    ams_mel_ir_nuc_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_nuc_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_nuc_get_counters(
    const ams_mel_ir_nuc_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent; deactivates consumption, does not unregister the callback. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_nuc_close(
    ams_mel_ir_nuc_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Borrowed immutable event-owned view, valid until ams_mel_ir_nuc_event_close
 * and independent of the owner, channel, Session and provider library. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_nuc_event_view(
    const ams_mel_ir_nuc_event *event,
    const ams_mel_ir_nuc_temp_data_event_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_nuc_event_close(
    ams_mel_ir_nuc_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Independent @RequiredIfLFSupport registration. Status and fault are
 * independent, pinned uint32 codes. The aperture ID is a counted byte string
 * (including embedded zeroes), NULL/0 when empty. Unknown codes, null
 * payloads and IDs exceeding INT32_MAX bytes count as malformed. */
typedef struct ams_mel_ir_lf_status_metadata ams_mel_ir_lf_status_metadata;
typedef struct ams_mel_ir_lf_status_event ams_mel_ir_lf_status_event;
#define AMS_MEL_IR_LF_INITIALIZING UINT32_C(0)
#define AMS_MEL_IR_LF_NORMAL UINT32_C(1)
#define AMS_MEL_IR_LF_DEGRADED UINT32_C(2)
#define AMS_MEL_IR_LF_FAULT_NONE UINT32_C(0)
#define AMS_MEL_IR_LF_FAULT_CAUTION UINT32_C(1)
#define AMS_MEL_IR_LF_FAULT_WARNING UINT32_C(2)
#define AMS_MEL_IR_LF_FAULT_FAILED UINT32_C(3)
typedef struct ams_mel_ir_lf_status_v1 {
    ams_mel_string_view_v1 aperture_config_id;
    uint32_t lf_id, status, fault;
} ams_mel_ir_lf_status_v1;
/* Positive queue depth, DROP-INCOMING. Output owners must start NULL.
 * Missing advertisement: INITIALIZATION_FAILED. Once attempted, never retry.
 * Only a returned provider result writes out_registration; all refusals
 * are PROVIDER_FAILED. Serialize use of each public handle with its close. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_lf_status_open(
    ams_mel_ir_health *health, size_t queue_capacity,
    ams_mel_ir_lf_status_metadata **out_metadata, ams_mel_ir_return_t *out_registration,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Zero polls. TIMEOUT while active and empty; STREAM_STOPPED once inactive/stopped and
 * empty; PROVIDER_FAILED on copy or cleanup failure after draining. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_lf_status_receive(
    ams_mel_ir_lf_status_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_lf_status_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_lf_status_get_counters(
    const ams_mel_ir_lf_status_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent; deactivates consumption, does not unregister the callback. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_lf_status_close(
    ams_mel_ir_lf_status_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Borrowed immutable event-owned view, valid until ams_mel_ir_lf_status_event_close
 * and independent of the owner, channel, Session and provider library. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_lf_status_event_view(
    const ams_mel_ir_lf_status_event *event,
    const ams_mel_ir_lf_status_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_lf_status_event_close(
    ams_mel_ir_lf_status_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-003 CameraCommand. Two independent submissions invoke the pinned
 * send(CameraCommand) overload of their own channel only: C2 requires the
 * Enabled lifecycle (as ModeCmd); Image requires Attached or Running (as
 * NavigationReport). Session admission, the family lifetime claim and the
 * channel copy happen under the family lock; provider send runs with no
 * bridge lock held, so a provider may deliver callbacks synchronously. A
 * pending request retains its channel, Session and provider library after
 * public request, channel and Session closure; closing a channel defers its
 * physical teardown to final completion and never cancels provider work.
 * Statuses: INVALID_ARGUMENT (including Reserved13/unknown image_type or
 * direction; nothing is sent), RESOURCE_EXHAUSTED (Session admission),
 * PROVIDER_FAILED (ineligible lifecycle, or an invalid provider future),
 * PROVIDER_EXCEPTION (send threw), INTERNAL_ERROR (pre-send allocation, or a
 * post-send allocation/worker-launch failure, in which case the provider
 * future and graph are retained for process lifetime rather than released). */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_submit_camera_command(
    ams_mel_ir_c2 *c2, const ams_mel_ir_camera_command_v1 *command,
    ams_mel_ir_camera_command_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_submit_camera_command(
    ams_mel_ir_stream *stream, const ams_mel_ir_camera_command_v1 *command,
    ams_mel_ir_camera_command_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Finite wait; zero polls. TIMEOUT neither consumes nor cancels. The terminal
 * result is cached and repeated waits return it. OK and COMMAND_REJECTED are
 * described by ams_mel_ir_camera_command_result_v1. PROVIDER_EXCEPTION: the
 * future threw. PROVIDER_FAILED: null successful response, unknown MEL error
 * code, or deferred channel cleanup failure (never reported as OK).
 * INTERNAL_ERROR: facade allocation failure. Close must not race Wait. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_command_request_wait(
    const ams_mel_ir_camera_command_request *request, uint32_t timeout_ms,
    ams_mel_ir_camera_command_result_v1 *out_result, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent and nonblocking; drops only the public observer, not the work. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_command_request_close(
    ams_mel_ir_camera_command_request **request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-003 opt-in Image CameraCommandResp reception. Never registered by
 * ams_mel_ir_image_metadata_open, so providers without programmable camera
 * control keep every existing Image API unchanged. Registers the pinned
 * ImageChannel CameraCommandResp callback once per stream (a failed attempt
 * also consumes the one shot). out_registration (nullable) receives the
 * mapped upstream Return whenever one was returned, so NOT_SUPPORTED is
 * distinguishable from FAIL. Non-Success Return -> PROVIDER_FAILED, a throw ->
 * PROVIDER_EXCEPTION; failure publishes no owner and the retained callback
 * stays inactive (no upstream unregister). Registration may deliver
 * synchronously. Each response is copied before the callback returns into
 * one bounded drop-incoming queue; null payloads and copy/allocation failures
 * are counted as malformed. The owner stops with the stream. Callback
 * delivery is independent of, and never completes, a CameraCommand request. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_camera_response_open(
    ams_mel_ir_stream *stream, size_t queue_capacity,
    ams_mel_ir_camera_response_metadata **out_metadata,
    ams_mel_ir_return_t *out_registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* TIMEOUT while active and empty; STREAM_STOPPED once inactive/stopped and
 * empty. Queued events drain first. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_response_receive(
    ams_mel_ir_camera_response_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_camera_response_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_response_get_counters(
    const ams_mel_ir_camera_response_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent; deactivates consumption, does not unregister the callback. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_response_close(
    ams_mel_ir_camera_response_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Borrowed immutable event-owned view, valid until event close and
 * independent of the owner, stream, Session and provider library. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_response_event_view(
    const ams_mel_ir_camera_response_event *event,
    const ams_mel_ir_camera_command_response_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_response_event_close(
    ams_mel_ir_camera_response_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-009 opt-in Image OpticalDistortionMap reception. ODM is
 * @Optional upstream, so ams_mel_ir_image_metadata_open never registers it
 * and providers without ODM keep every existing Image API unchanged. Each open
 * registers exactly the pinned ImageChannel OpticalDistortionMap callback once
 * per stream; the one shot is independent of the four-kind metadata,
 * NUC_TempData and CameraCommandResp owners, and a failed attempt also
 * consumes it. Eligible: an Attached or Running stream (not Stopping, Stopped
 * or Failed); otherwise INVALID_ARGUMENT and nothing is registered. Provider
 * registration runs without any bridge lock, so synchronous delivery during
 * registration is safe. out_registration (nullable) receives the mapped
 * upstream Return whenever registerMetadataCallback returned a known value, so
 * NOT_SUPPORTED, FAIL, BAD_POINTER and NOT_IMPLEMENTED are distinguishable; it
 * is unchanged for an unknown Return (PROVIDER_FAILED) or a provider throw
 * (PROVIDER_EXCEPTION). Failure publishes no owner and leaves the retained
 * callback state inactive (upstream has no unregister).
 *
 * Each valid map is deep-copied before the callback returns into one bounded
 * DROP-INCOMING queue of queue_capacity events. Validation precedes any
 * allocation: a null payload, or either vector whose element count exceeds
 * INT32_MAX or whose byte size would overflow, is counted malformed. When the
 * queue is full a valid map is counted queue-full WITHOUT constructing a
 * snapshot, while a malformed map is still counted malformed. A copy
 * allocation failure rejects the whole event (malformed counter); no partial
 * event is ever published. No callback exception reaches provider code.
 *
 * Image Stop/Close stops the owner and wakes receivers; queued events still
 * drain. Physical teardown waits for ODM callbacks already inside the bridge
 * after provider channel destruction. Callbacks after public owner Close,
 * stream Close or Session Close are memory-safe and never enqueue. A failed
 * provider detach marks the owner failed: Receive drains queued events and
 * then reports PROVIDER_FAILED. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_odm_open(
    ams_mel_ir_stream *stream, size_t queue_capacity,
    ams_mel_ir_image_odm_metadata **out_metadata,
    ams_mel_ir_return_t *out_registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* TIMEOUT while active and empty (timeout_ms 0 polls; timeout is never
 * cancellation); STREAM_STOPPED once inactive/stopped and empty;
 * PROVIDER_FAILED once failed and empty. Queued events drain first, in
 * successful-enqueue order. out_event must be non-null and initially NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_odm_receive(
    ams_mel_ir_image_odm_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_image_odm_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Saturating events_received, events_dropped_queue_full and
 * malformed_or_unsupported counts; does not consume events. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_odm_get_counters(
    const ams_mel_ir_image_odm_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent; deactivates consumption, does not unregister the provider
 * callback, close the Image stream or wait for callback quiescence. Events
 * already received remain owned by their event handles. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_odm_close(
    ams_mel_ir_image_odm_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Borrowed immutable event-owned view; the map and both spans stay valid until
 * ams_mel_ir_image_odm_event_close, independent of the owner, stream, Session
 * and provider library lifetime. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_odm_event_view(
    const ams_mel_ir_image_odm_event *event,
    const ams_mel_ir_optical_distortion_map_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent; NULL *event succeeds. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_odm_event_close(
    ams_mel_ir_image_odm_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-010 opt-in Image LineOfSightQuaternion reception. The callback is
 * @RequiredIfLOSQuaternion upstream, so ams_mel_ir_image_metadata_open never
 * registers it and providers without quaternion LOS keep every existing Image
 * API unchanged. Each open registers exactly the pinned ImageChannel
 * LineOfSightQuaternion callback once per stream; the one shot is independent
 * of the four-kind metadata, NUC_TempData, CameraCommandResp and
 * OpticalDistortionMap owners, and a failed attempt also consumes it.
 * Eligible: an Attached or Running stream (not Stopping, Stopped or Failed);
 * otherwise INVALID_ARGUMENT and nothing is registered. Provider registration
 * runs without any bridge lock, so synchronous delivery during registration is
 * safe. out_registration (nullable) receives the mapped upstream Return
 * whenever registerMetadataCallback returned a known value, so NOT_SUPPORTED,
 * FAIL, BAD_POINTER and NOT_IMPLEMENTED are distinguishable; it is unchanged
 * for an unknown Return (PROVIDER_FAILED) or a provider throw
 * (PROVIDER_EXCEPTION). Failure publishes no owner and leaves the retained
 * callback state inactive (upstream has no unregister).
 *
 * Each non-null payload is copied before the callback returns into one bounded
 * DROP-INCOMING queue of queue_capacity events. A null payload is counted
 * malformed. The payload has no collections or enumerations, so no other
 * structural rule exists: in particular a non-unit quaternion is not rejected.
 * When the queue is full a non-null payload is counted queue-full WITHOUT
 * allocating a snapshot. A snapshot allocation failure rejects the event
 * (malformed counter); no partial event is ever published. No callback
 * exception reaches provider code.
 *
 * Image Stop/Close stops the owner and wakes receivers; queued events still
 * drain. Physical teardown waits for quaternion callbacks already inside the
 * bridge after provider channel destruction. Callbacks after public owner
 * Close, stream Close or Session Close are memory-safe and never enqueue. A
 * failed provider detach marks the owner failed: Receive drains queued events
 * and then reports PROVIDER_FAILED. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_los_quaternion_open(
    ams_mel_ir_stream *stream, size_t queue_capacity,
    ams_mel_ir_image_los_quaternion_metadata **out_metadata,
    ams_mel_ir_return_t *out_registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* TIMEOUT while active and empty (timeout_ms 0 polls; timeout is never
 * cancellation); STREAM_STOPPED once inactive/stopped and empty;
 * PROVIDER_FAILED once failed and empty. Queued events drain first, in
 * successful-enqueue order. out_event must be non-null and initially NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_los_quaternion_receive(
    ams_mel_ir_image_los_quaternion_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_image_los_quaternion_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Saturating events_received, events_dropped_queue_full and
 * malformed_or_unsupported counts; does not consume events. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_los_quaternion_get_counters(
    const ams_mel_ir_image_los_quaternion_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent; deactivates consumption, does not unregister the provider
 * callback, close the Image stream or wait for callback quiescence. Events
 * already received remain owned by their event handles. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_los_quaternion_close(
    ams_mel_ir_image_los_quaternion_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Borrowed immutable event-owned view, valid until
 * ams_mel_ir_image_los_quaternion_event_close, independent of the owner,
 * stream, Session and provider library lifetime. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_los_quaternion_event_view(
    const ams_mel_ir_image_los_quaternion_event *event,
    const ams_mel_ir_line_of_sight_quaternion_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent; NULL *event succeeds. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_los_quaternion_event_close(
    ams_mel_ir_image_los_quaternion_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-005: submit requires Enabled, preserves both uint32 fields, and
 * follows the existing Session admission/claim/single-worker architecture.
 * Wait caches the terminal outcome; TIMEOUT and Close do not cancel. On OK,
 * configuration (including empty) and all nested pointers remain valid until
 * request Close; repeated Wait returns the same immutable view. On rejection
 * only error_code and diagnostic are valid. Other failure categories match
 * CameraProtect requests, including safe retention after post-send failure.
 *
 * Metadata Open is independent/opt-in, Attached or Enabled, one-shot even on
 * failure; registration distinguishes NOT_SUPPORTED, FAIL and exceptions.
 * Provider registration is unlocked and may deliver synchronously. One bounded
 * DROP-INCOMING queue deep-copies each whole vector before callback return.
 * Receive drains queued events before STOPPED/failure. Event views and every
 * nested pointer remain valid until Event Close, independently of every other
 * owner. Close cannot unregister; C2 teardown drains in-flight callbacks.
 * Externally serialize operations on each public owner (Wait versus Close too).
 */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_submit_calibration_configuration(
    ams_mel_ir_c2 *c2, const ams_mel_ir_calibration_configuration_command_v1 *command,
    ams_mel_ir_calibration_configuration_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_configuration_request_wait(
    const ams_mel_ir_calibration_configuration_request *request, uint32_t timeout_ms,
    ams_mel_ir_calibration_configuration_result_v1 *out_result, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_configuration_request_close(
    ams_mel_ir_calibration_configuration_request **request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_calibration_configuration_open(
    ams_mel_ir_c2 *c2, size_t queue_capacity,
    ams_mel_ir_calibration_configuration_metadata **out_metadata,
    ams_mel_ir_return_t *out_registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_configuration_receive(
    ams_mel_ir_calibration_configuration_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_calibration_configuration_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_configuration_get_counters(
    const ams_mel_ir_calibration_configuration_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_configuration_close(
    ams_mel_ir_calibration_configuration_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_configuration_event_view(
    const ams_mel_ir_calibration_configuration_event *event,
    const ams_mel_ir_calibration_configuration_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_configuration_event_close(
    ams_mel_ir_calibration_configuration_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-006: C2Channel::send(CalibrationStatusCmd) requires Enabled,
 * preserves both uint32 fields without correlation, and follows the existing
 * Session admission/claim/single-worker architecture. Wait caches the terminal
 * outcome; TIMEOUT and Close do not cancel. On OK, status (including two empty
 * collections) and every nested pointer remain valid until request Close;
 * repeated Wait returns the same immutable view. On rejection only error_code
 * and diagnostic are valid. Other failure categories and post-send retention
 * match the CalibrationConfiguration request.
 *
 * Metadata Open is independent of the request and of CalibrationConfiguration:
 * opt-in, Attached or Enabled, one-shot even on failure; registration
 * distinguishes NOT_SUPPORTED, FAIL and exceptions. Provider registration is
 * unlocked and may deliver synchronously. One bounded DROP-INCOMING queue deep
 * copies each whole status before callback return. Receive drains queued events
 * before STOPPED/failure. Event views and every nested pointer remain valid
 * until Event Close. Close cannot unregister; C2 teardown drains in-flight
 * callbacks. Externally serialize operations on each public owner. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_submit_calibration_status(
    ams_mel_ir_c2 *c2, const ams_mel_ir_calibration_status_command_v1 *command,
    ams_mel_ir_calibration_status_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_status_request_wait(
    const ams_mel_ir_calibration_status_request *request, uint32_t timeout_ms,
    ams_mel_ir_calibration_status_result_v1 *out_result, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_status_request_close(
    ams_mel_ir_calibration_status_request **request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_calibration_status_open(
    ams_mel_ir_c2 *c2, size_t queue_capacity,
    ams_mel_ir_calibration_status_metadata **out_metadata,
    ams_mel_ir_return_t *out_registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_status_receive(
    ams_mel_ir_calibration_status_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_calibration_status_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_status_get_counters(
    const ams_mel_ir_calibration_status_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_status_close(
    ams_mel_ir_calibration_status_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_status_event_view(
    const ams_mel_ir_calibration_status_event *event,
    const ams_mel_ir_calibration_status_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_calibration_status_event_close(
    ams_mel_ir_calibration_status_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-004 C2 CameraProtectCmd. Invokes only the pinned
 * C2Channel::send(CameraProtectCmd) overload and requires the Enabled
 * lifecycle (as ModeCmd/CameraCommand). Session admission, the C2 lifetime
 * claim and the channel copy happen under the C2 lock; provider send runs with
 * no bridge lock held, so a provider may deliver callbacks synchronously. A
 * pending request retains its channel, Session and provider library after
 * public request, channel and Session closure; closing the channel defers its
 * physical teardown to final completion and never cancels provider work. No
 * deadline, retry or camera behaviour is added by the bridge.
 * Statuses: INVALID_ARGUMENT (including protect_flag other than 0/1; nothing
 * is sent), RESOURCE_EXHAUSTED (Session admission), PROVIDER_FAILED (channel
 * not Enabled, or an invalid provider future), PROVIDER_EXCEPTION (send
 * threw), INTERNAL_ERROR (pre-send allocation, or a post-send allocation/
 * worker-launch failure, in which case the provider future and graph are
 * retained for process lifetime rather than released). */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_submit_camera_protect(
    ams_mel_ir_c2 *c2, const ams_mel_ir_camera_protect_command_v1 *command,
    ams_mel_ir_camera_protect_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Finite wait; zero polls. TIMEOUT neither consumes nor cancels. The terminal
 * result is cached and repeated waits return it. OK (any of the three CmdResp
 * alternatives) and COMMAND_REJECTED are described by
 * ams_mel_ir_camera_protect_result_v1. PROVIDER_EXCEPTION: the future threw.
 * PROVIDER_FAILED: null successful response, unknown CmdResp value, unknown
 * MEL error code, or deferred channel cleanup failure (never reported as OK).
 * INTERNAL_ERROR: facade allocation failure. Close must not race Wait. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_protect_request_wait(
    const ams_mel_ir_camera_protect_request *request, uint32_t timeout_ms,
    ams_mel_ir_camera_protect_result_v1 *out_result, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent and nonblocking; drops only the public observer, not the work. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_protect_request_close(
    ams_mel_ir_camera_protect_request **request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-004 opt-in C2 CameraProtectCmdResp reception. Never registered by
 * ams_mel_ir_c2_metadata_open, so providers without camera self-protection
 * keep every existing C2 API unchanged. Registers the pinned C2Channel
 * CameraProtectCmdResp callback once per C2 channel while Attached or Enabled
 * (a failed attempt also consumes the one shot). out_registration (nullable)
 * receives the mapped upstream Return whenever one was returned, so
 * NOT_SUPPORTED is distinguishable from FAIL. Non-Success Return ->
 * PROVIDER_FAILED, a throw -> PROVIDER_EXCEPTION; failure publishes no owner
 * and the retained callback stays inactive (no upstream unregister).
 * Registration may deliver synchronously. Each response is copied before the
 * callback returns into one bounded drop-incoming queue; null payloads,
 * unknown CmdResp values and copy/allocation failures are counted as
 * malformed. The owner stops when the C2 channel is physically released,
 * after in-flight bridge callbacks have returned. Callback delivery is
 * independent of, and never completes, a CameraProtectCmd request. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_camera_protect_open(
    ams_mel_ir_c2 *c2, size_t queue_capacity,
    ams_mel_ir_camera_protect_metadata **out_metadata,
    ams_mel_ir_return_t *out_registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* TIMEOUT while active and empty; STREAM_STOPPED once inactive/stopped and
 * empty; PROVIDER_FAILED when C2 cleanup could not prove provider release.
 * Queued events drain first. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_protect_receive(
    ams_mel_ir_camera_protect_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_camera_protect_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_protect_get_counters(
    const ams_mel_ir_camera_protect_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent; deactivates consumption, does not unregister the callback. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_protect_close(
    ams_mel_ir_camera_protect_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Borrowed immutable event-owned view, valid until event close and
 * independent of the owner, channel, Session and provider library. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_protect_event_view(
    const ams_mel_ir_camera_protect_event *event,
    const ams_mel_ir_camera_protect_response_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_camera_protect_event_close(
    ams_mel_ir_camera_protect_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Instrumentation owner. This façade implements only the Instrumentation-
 * specific conditional surface (@RequiredIfInstrumentation) plus Enable and
 * ChannelCapability. Instrumentation-specific copies of the inherited generic
 * Channel services (KeepAlive, CommsTest, ChannelCommsTest callback, and
 * registerBuffer/unregisterBuffer) are deliberately absent; those should be
 * generalized across non-C2 channel families rather than cloned per family.
 *
 * Open attaches the upstream channel. Capabilities, common requests and eligible
 * report registration are available while Attached or Enabled. Enable calls
 * upstream Channel::enable(); common Channel Disable returns the same owner to
 * Attached. Provider lifecycle calls run without the lifecycle mutex; new work
 * is refused while Enabling or Disabling. Typed submission requires Enabled. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_open(
    const ams_mel_session *session,
    const ams_mel_ir_instrumentation_config_v1 *config,
    ams_mel_ir_instrumentation **out_instrumentation, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_enable(
    ams_mel_ir_instrumentation *instrumentation, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_get_capabilities(
    ams_mel_ir_instrumentation *instrumentation,
    ams_mel_ir_channel_capability **out_capability, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* The command is synchronously copied before send. Submission requires Enabled.
 * Provider send() may synchronously invoke the registered InstrumentationReport
 * metadata callback, so the adapter never holds the channel lifecycle mutex
 * across it. The returned request remains valid independently of the public
 * channel and Session owners. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_submit_level(
    ams_mel_ir_instrumentation *instrumentation,
    const ams_mel_ir_instrumentation_level_command_v1 *command,
    ams_mel_ir_instrumentation_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Waits finitely. A zero timeout polls. Timeout is not cancellation and never
 * consumes the pending request; the adapter completion worker is the only
 * future::get() caller. A terminal result is cached permanently, so Wait may be
 * repeated with a differently sized diagnostic buffer and returns identically.
 * Close must not race Wait using the same request handle. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_request_wait(
    const ams_mel_ir_instrumentation_request *request, uint32_t timeout_ms,
    ams_mel_ir_instrumentation_result_v1 *out_result, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Drops only the public request owner. Idempotent, nonblocking, and not
 * cancellation. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_request_close(
    ams_mel_ir_instrumentation_request **request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Registers the InstrumentationReport callback. Callback state belongs to the
 * channel state, not to this public owner, and there is no upstream
 * unregister. The callback state is published before the lifecycle lock is
 * released and before provider registration, so a provider that invokes the
 * callback synchronously inside registerMetadataCallback cannot deadlock.
 * The queue is bounded FIFO with DROP-INCOMING and saturating counters. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_metadata_open(
    ams_mel_ir_instrumentation *instrumentation, size_t queue_capacity,
    ams_mel_ir_instrumentation_metadata **out_metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_metadata_receive(
    ams_mel_ir_instrumentation_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_instrumentation_metadata_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_metadata_get_counters(
    const ams_mel_ir_instrumentation_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Deactivates public consumption only. It does not unregister the provider
 * callback; channel destruction remains the callback-quiescence boundary. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_metadata_close(
    ams_mel_ir_instrumentation_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_metadata_event_view(
    const ams_mel_ir_instrumentation_metadata_event *event,
    const ams_mel_ir_instrumentation_metadata_event_v1 **out_view,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_metadata_event_close(
    ams_mel_ir_instrumentation_metadata_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Refuses an outstanding application Buffer obligation or in-flight Buffer
 * operation before consuming the owner or stopping either metadata stream.
 * Otherwise stops admission and wakes both metadata receivers; queued reports can drain.
 * Cleanup disables only an outstanding enable cycle, detaches, destroys the
 * channel and drains bridge callbacks while retaining the provider graph. An
 * admitted request or lifecycle call can defer cleanup after logical stop.
 * A failed standalone Disable is not repeated and is reported during cleanup.
 * Synchronous detach failure retains the owner for retry; deferred detach
 * failure permanently retains the graph. Serialize use/Close of this wrapper. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_close(
    ams_mel_ir_instrumentation **instrumentation, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Conditionally required Track channel (@RequiredIfTrack). The typed owner
 * supports TrackDataUpdate and SystemTrackDataResponse, and the Track FIFO
 * receives IRSTTrackReport, CandidateObjectMessage, RequestSystemTrackData and
 * CandidateObjectPreProcMessage under their existing registration policies.
 * The common view provides independent communications metadata, KeepAlive,
 * CommsTest, standalone Disable and application Buffer registration.
 * API exposure does not imply support by every provider.
 *
 * Open attaches the upstream channel with ChannelType::IRSTTrack, requires the
 * concrete TrackChannel type, and requires that the reported ChannelCapability
 * channel types contain IRSTTrack. A rollback detach that succeeds reports
 * AMS_MEL_INITIALIZATION_FAILED; when detach ownership cannot be proven the
 * complete provider graph is retained permanently and AMS_MEL_PROVIDER_FAILED
 * is reported instead. No provider object is destructed while detach ownership
 * remains uncertain. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_open(
    const ams_mel_session *session, const ams_mel_ir_track_config_v1 *config,
    ams_mel_ir_track **out_track, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Attached -> Enabling -> Enabled, including after common standalone Disable.
 * Already Enabled is a no-op. Known registrations permit Enable, but an
 * active Buffer operation or unresolved Buffer ownership blocks it. A
 * non-Success provider Enable fails the lifecycle; the provider call runs
 * unlocked and cannot override terminal Close. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_enable(
    ams_mel_ir_track *track, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Capability snapshots are valid while attached or enabled. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_get_capabilities(
    ams_mel_ir_track *track, ams_mel_ir_channel_capability **out_capability,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* An outstanding application Buffer obligation or operation refuses Close
 * before either metadata receiver stops and leaves the typed owner unchanged.
 * Otherwise publishes Closed, stops new metadata payload reads, wakes receivers and
 * drains admitted copies before physical teardown. Queued events survive.
 * Teardown disables any outstanding Enable cycle and attempts detach even if
 * Disable failed. Failed standalone Disable is never replayed; a failed
 * synchronous detach retains the owner for Close retry, without erasing an
 * earlier cleanup failure. Successful detach consumes the owner, even if it
 * reports a Disable failure. The Session graph stays alive through provider
 * destruction and the remaining bridge callback drain.
 *
 * All four request families and admitted lifecycle calls defer teardown to
 * the last claim. Close clears the public owner when deferred; failed deferred
 * detach retains the orphaned graph. No cancellation or provider invocation
 * frame quiescence is implied. Serialize use and Close of this typed wrapper. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_close(
    ams_mel_ir_track **track, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-016: ownership-only StackedImage foundation (type 6).
 * Discovery must advertise StackedImage; absence is INITIALIZATION_FAILED and
 * leaves the Session usable. Attach once, validate concrete StackedImageChannel
 * and its category before publication. Null returns FACTORY_FAILED; a throwing
 * provider returns PROVIDER_EXCEPTION (INITIALIZATION_FAILED after successful
 * rollback). Uncertain rollback retains the exact graph and returns PROVIDER_FAILED.
 * Config contains no image layout or buffer settings; zero capability layout is valid.
 * Enable is explicit/idempotent; refusal/exception fails the lifecycle, without
 * retry. Capabilities are independent owned snapshots. Common views are weak.
 * Close stops admission, defers physical teardown for admitted operations, and
 * disables an outstanding enable cycle, then detaches. Application Buffer
 * obligations refuse Close before admission changes. Common Disable preserves
 * metadata registrations. LOS3D requires explicit opt-in; no stack delivery.
 * Failed detach keeps the handle for retry;
 * deferred failure permanently retains the graph. A cleared handle is logical
 * closure, not proof of physical cleanup or callback quiescence. Disable failure
 * is reported even if detach succeeds. Serialize typed owner operations/Close.
 */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stacked_open(
    const ams_mel_session *session, const ams_mel_ir_stacked_config_v1 *config,
    ams_mel_ir_stacked **out_stacked, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_stacked_enable(
    ams_mel_ir_stacked *stacked, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_stacked_get_capabilities(
    ams_mel_ir_stacked *stacked, ams_mel_ir_channel_capability **out_capability,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_stacked_close(
    ams_mel_ir_stacked **stacked, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Per-attempt observation; not a certificate of provider destruction,
 * callback quiescence, library unloading or Session shutdown. */
#define AMS_MEL_IR_DETACH_OWNER_ABSENT   UINT32_C(0)
#define AMS_MEL_IR_DETACH_OWNER_REJECTED UINT32_C(1)
#define AMS_MEL_IR_DETACH_OWNER_RETAINED UINT32_C(2)
#define AMS_MEL_IR_DETACH_OWNER_CONSUMED UINT32_C(3)
#define AMS_MEL_IR_DETACH_OWNER_UNKNOWN  UINT32_C(4)
#define AMS_MEL_IR_DETACH_NO_ATTEMPT  UINT32_C(0)
#define AMS_MEL_IR_DETACH_PENDING     UINT32_C(1)
#define AMS_MEL_IR_DETACH_IN_PROGRESS UINT32_C(2)
#define AMS_MEL_IR_DETACH_RETURNED    UINT32_C(3)
#define AMS_MEL_IR_DETACH_EXCEPTION   UINT32_C(4)
#define AMS_MEL_IR_DETACH_UNCERTAIN   UINT32_C(5)
#define AMS_MEL_IR_DETACH_UNAVAILABLE UINT32_C(6)
#define AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED UINT32_C(0)
#define AMS_MEL_IR_DETACH_CLEANUP_PENDING      UINT32_C(1)
#define AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED    UINT32_C(2)
#define AMS_MEL_IR_DETACH_CLEANUP_FAILED       UINT32_C(3)
#define AMS_MEL_IR_DETACH_CLEANUP_RETAINED     UINT32_C(4)
#define AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN    UINT32_C(5)

typedef struct ams_mel_ir_detach_result_v1 {
    uint32_t owner_disposition;
    uint32_t detach_state;
    uint32_t provider_return; /* Active only when detach_state is RETURNED. */
    uint32_t cleanup_state;
    uint32_t disable_failed; /* 1 if Disable failure was observed; otherwise 0. */
} ams_mel_ir_detach_result_v1;
typedef struct ams_mel_ir_detach_observation ams_mel_ir_detach_observation;

/* Same ownership and retry rules as legacy Close. OK means a snapshot was
 * delivered, including on pre-detach lifecycle rejection, refusal or throw.
 * The observation slot must initially be NULL; only deferral populates it.
 * Invalid arguments or failure to reserve deferred observation storage leave
 * all slots unchanged and make no provider call. Serialize typed owner use. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stacked_close_with_result_v1(
    ams_mel_ir_stacked **stacked, ams_mel_ir_detach_result_v1 *result,
    ams_mel_ir_detach_observation **observation) AMS_MEL_NOEXCEPT;

/* Zero timeout polls. A nonzero timeout waits at most that many milliseconds
 * for terminal cleanup and otherwise returns the latest pending snapshot.
 * NULL observation produces UNAVAILABLE (the owner disposition is not known).
 * Neither call runs provider code, cancels, retries, or retains provider
 * resources. Serialize observation access against observation Close. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_detach_observation_read_v1(
    const ams_mel_ir_detach_observation *observation, uint32_t timeout_ms,
    ams_mel_ir_detach_result_v1 *result) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_detach_observation_close_v1(
    ams_mel_ir_detach_observation **observation) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-056B: the same record and observation for the typed C2 owner,
 * with the ownership, retry, deferral and registration-guard rules of
 * ams_mel_ir_c2_close. Only deferral (admitted common, Mode, Return, Comms or
 * other C2 requests still pending) populates the initially NULL observation.
 * The observation describes this Close attempt only, owns no C2 channel,
 * Session, provider or metadata receiver, and never cancels pending work. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_c2_close_with_result_v1(
    ams_mel_ir_c2 **c2, ams_mel_ir_detach_result_v1 *result,
    ams_mel_ir_detach_observation **observation) AMS_MEL_NOEXCEPT;

/* Same passive per-attempt observation for the typed Health owner. Uses
 * ams_mel_ir_health_close ownership, registration guards and receiver cleanup.
 * Only deferral behind admitted work populates the initially NULL observation.
 * Serialize owner use; the observation owns no provider resources. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_health_close_with_result_v1(
    ams_mel_ir_health **health, ams_mel_ir_detach_result_v1 *result,
    ams_mel_ir_detach_observation **observation) AMS_MEL_NOEXCEPT;

/* Same per-attempt result for the typed Instrumentation owner. Preserves
 * legacy Close ownership, Buffer guards, retry and receiver teardown. Only
 * deferral behind admitted work populates the initially NULL observation.
 * Serialize owner use; the observation owns no provider resources. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_instrumentation_close_with_result_v1(
    ams_mel_ir_instrumentation **instrumentation, ams_mel_ir_detach_result_v1 *result,
    ams_mel_ir_detach_observation **observation) AMS_MEL_NOEXCEPT;

/* Opt-in attachment with a pinned StackedImageListener. No standalone listener
 * registration exists. The ordinary Image callback is the upstream no-op.
 * Use existing Channel Buffer registration (1..64 buffers) before Enable.
 * Queue depth: 1..64.
 * Publishes only copied stack headers after successful Buffer return. Drops
 * incoming on full, invalid input or reentrant return; no pixel access or size
 * interpretation. A failed Buffer return poisons and retains the graph, never
 * retries the checkout; Unregister and Close then fail. A provider exceeding
 * the reserve of 64 simultaneously outstanding returns fails stop. Serialize consumer
 * calls on the owner, including Receive and Close, even through Channel views. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stacked_open_listener(
    const ams_mel_session *session, const ams_mel_ir_stacked_config_v1 *config,
    size_t queue_capacity, ams_mel_ir_stacked **out_stacked, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

typedef struct ams_mel_ir_stacked_release_observer ams_mel_ir_stacked_release_observer;

#define AMS_MEL_IR_STACKED_RELEASE_HEADER_ACCEPTED UINT32_C(1)
#define AMS_MEL_IR_STACKED_RELEASE_HEADER_COPY_REJECTED UINT32_C(2)
#define AMS_MEL_IR_STACKED_RELEASE_HEADER_QUEUE_FULL UINT32_C(3)
#define AMS_MEL_IR_STACKED_RELEASE_INACTIVE_OR_MISMATCHED UINT32_C(4)
#define AMS_MEL_IR_STACKED_RELEASE_NULL_BUFFER UINT32_C(5)
#define AMS_MEL_IR_STACKED_RELEASE_DEFERRED UINT32_C(6)
#define AMS_MEL_IR_STACKED_RELEASE_UNSAFE_ADMISSION UINT32_C(7)
#define AMS_MEL_IR_STACKED_RELEASE_HEADER_NOT_PUBLISHED UINT32_C(8)

typedef struct ams_mel_ir_stacked_release_event_v1 {
    uint32_t reason;    /* Stacked delivery attribution, never the listener's Return. */
    uint32_t attempted; /* Exactly 0 or 1. */
    ams_mel_ir_release_result_v1 result; /* Cleanup is always NOT_OBSERVED. */
} ams_mel_ir_stacked_release_event_v1;

/* One observer per live listener-enabled owner. INVALID_ARGUMENT rejects a
 * listener-free owner with a diagnostic. Open takes a positive capacity and
 * initially NULL output; failure leaves output unchanged. No provider calls.
 * Poll removes the oldest published copy, or returns TIMEOUT without changing
 * event. Both write cumulative loss (drop incoming on full or reader contention,
 * saturating at UINT64_MAX). Empty does not imply quiescence. Deferred deliveries
 * report actual releases or definitive no-attempt, not pending work. A copied
 * header prevented from publication by release failure is HEADER_NOT_PUBLISHED.
 * Serialize Open with owner operations and serialize access to each observer
 * handle. The observer owns data only, readable after channel and Session
 * Close. Close clears the handle (NULL is idempotent), without affecting returns. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stacked_release_observer_open_v1(
    ams_mel_ir_stacked *stacked, size_t capacity, ams_mel_ir_stacked_release_observer **output,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_stacked_release_observer_poll_v1(
    ams_mel_ir_stacked_release_observer *observer, ams_mel_ir_stacked_release_event_v1 *event,
    uint64_t *lost) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_stacked_release_observer_close_v1(
    ams_mel_ir_stacked_release_observer **observer) AMS_MEL_NOEXCEPT;

/* Zero timeout polls. Queued headers drain after Disable; an empty disabled
 * queue returns STREAM_STOPPED. An ordinary (listener-free) owner is invalid.
 * On error the initially NULL output is not modified. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stacked_receive_header(
    ams_mel_ir_stacked *stacked, uint32_t timeout_ms, ams_mel_ir_stack_header **out_header,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Borrow image-independent header fields and label spans until header Close.
 * The header owns its label bytes independently of the channel and Session. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stack_header_view(
    const ams_mel_ir_stack_header *header, ams_mel_ir_stack_header_v1 *out_view) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_stack_header_close(
    ams_mel_ir_stack_header **header) AMS_MEL_NOEXCEPT;

AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_from_stacked(
    const ams_mel_ir_stacked *source, ams_mel_ir_channel **out_channel,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Complete outgoing TaskInfo; action is Normal=0, Next=1, Immediate=2, Abort=3.
 * All signed nanoseconds and unsigned identifiers/priorities are preserved.
 * No epoch, normalization, priority inversion or correlation is inferred. */
typedef struct ams_mel_ir_task_info_v1 {
    int64_t system_time_ns;
    uint32_t request_id;
    uint32_t action;
    uint32_t precedence_within_priority;
    uint32_t priority;
} ams_mel_ir_task_info_v1;

/* Complete owned TrackTask input. All 255 entries are meaningful stored values,
 * including those beyond count. Count > 255 rejects before provider admission.
 * No normalization, association, frame conversion or deduplication is applied. */
#define AMS_MEL_IR_TRACK_TASK_CAPACITY 255U
typedef struct ams_mel_ir_track_task_data_v1 {
    int32_t target_id;
    double location_azimuth_rad;
    double location_elevation_rad;
    double rate_azimuth_rad_per_second;
    double rate_elevation_rad_per_second;
} ams_mel_ir_track_task_data_v1;

typedef struct ams_mel_ir_track_task_param_v1 {
    int64_t duration_ns;
    uint32_t count;
    ams_mel_ir_track_task_data_v1 targets[AMS_MEL_IR_TRACK_TASK_CAPACITY];
} ams_mel_ir_track_task_param_v1;

typedef struct ams_mel_ir_track_task_v1 {
    ams_mel_ir_track_task_param_v1 track_parameters;
    ams_mel_ir_task_info_v1 task_info;
    uint32_t command_id;
} ams_mel_ir_track_task_v1;

/* Exactly SchedulingChannel::exec(IRSTTrackTask), using the same Enabled-only
 * admission, Return observer, output-slot and lifetime contract as exec_abort.
 * All signed duration/ID and binary64 component bits are preserved. Success is
 * scheduling acceptance, not physical tracking. No metadata is synthesized. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_exec_track(
    ams_mel_ir_scheduling *scheduling, const ams_mel_ir_track_task_v1 *task,
    ams_mel_ir_return_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

typedef struct ams_mel_ir_range_az_el_v1 {
    double range_m;
    double azimuth_rad;
    double elevation_rad;
    double range_rate_mps;
} ams_mel_ir_range_az_el_v1;

typedef struct ams_mel_ir_track_data_v1 {
    int64_t timestamp_ns;
    int32_t track_id;
    uint32_t irst_priority;
    uint32_t reserved_priority;
    uint32_t irst_precedence;
    uint32_t reserved_precedence;
    uint32_t is_skippable;          /* 0 or 1 */
    uint32_t maintain_outside_fos; /* 0 or 1 */
    int32_t irst_track_id;
    ams_mel_ir_range_az_el_v1 position;
    ams_mel_ir_range_az_el_v1 velocity;
    uint32_t task;                 /* AMS_MEL_IR_TASK_*; 0 through 16 only */
    uint32_t command_id;
} ams_mel_ir_track_data_v1;

typedef struct ams_mel_ir_track_data_span_v1 {
    const ams_mel_ir_track_data_v1 *data;
    size_t size; /* Number of records, not bytes. NULL is valid only if size == 0. */
} ams_mel_ir_track_data_span_v1;

typedef struct ams_mel_ir_prioritized_track_list_cmd_v1 {
    int64_t schedule_time_ns;
    int64_t time_to_live_ns;
    uint32_t command_id;
    uint32_t track_count; /* Independent of tracks.size. */
    ams_mel_ir_track_data_span_v1 tracks;
} ams_mel_ir_prioritized_track_list_cmd_v1;

typedef uint32_t ams_mel_ir_track_list_response_t;
#define AMS_MEL_IR_TRACK_LIST_RESPONSE_NONE UINT32_C(0)
#define AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED UINT32_C(1)
#define AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED_EXPIRED UINT32_C(2)
#define AMS_MEL_IR_TRACK_LIST_RESPONSE_ACCEPTED UINT32_C(3)

typedef struct ams_mel_ir_track_list_result_v1 {
    ams_mel_ir_track_list_response_t value; /* Valid only on AMS_MEL_OK. */
    ams_mel_error_code_t error_code;       /* Valid only on AMS_MEL_COMMAND_REJECTED. */
} ams_mel_ir_track_list_result_v1;

/* Exactly SchedulingChannel::send(PrioritizedTrackListCmd), Enabled only.
 * Copy every track, in order, before provider entry. The caller owns readable
 * inputs for the duration of submission. No pointers are retained. out_request
 * must point to a NULL slot. Same admission and ownership as exec_abort; no
 * metadata registered. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_send_prioritized_tracks(
    ams_mel_ir_scheduling *scheduling, const ams_mel_ir_prioritized_track_list_cmd_v1 *command,
    ams_mel_ir_track_list_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Cached typed receipt, not proof of physical tracking. All four enum values
 * are AMS_MEL_OK. Only ErrorOr errors yield AMS_MEL_COMMAND_REJECTED. On that
 * status the buffer contains the exact description bytes (including embedded
 * NULs), with one extra terminating NUL; required includes that terminator.
 * Retry Wait with sufficient capacity to retrieve all bytes. Other statuses
 * use ordinary UTF-8 diagnostics. Serialize Wait against Close; timeout (zero
 * polls) does not cancel work. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_list_request_wait(
    const ams_mel_ir_track_list_request *request, uint32_t timeout_ms,
    ams_mel_ir_track_list_result_v1 *result, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Idempotent for a NULL slot value; consumes only the observer. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_list_request_close(
    ams_mel_ir_track_list_request **request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Complete owned ScanTask input reusing the frozen C2 ScanParam and TaskInfo.
 * All double bits and uint32 values are copied without normalization. */
typedef struct ams_mel_ir_scan_task_v1 {
    ams_mel_ir_scan_param_v1 scan_parameters;
    ams_mel_ir_task_info_v1 task_info;
    uint32_t command_id;
} ams_mel_ir_scan_task_v1;

/* Submit exactly SchedulingChannel::exec(IRSTScanTask). Same Enabled admission,
 * ownership, output-slot, exception and Return wait/close contract as exec_abort.
 * Invalid ScanParam discriminators/action reject before dispatch. No callbacks
 * are synthesized. Success means scheduling acceptance, not physical scanning. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_exec_scan(
    ams_mel_ir_scheduling *scheduling, const ams_mel_ir_scan_task_v1 *task,
    ams_mel_ir_return_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Owned StareTask input. Angles are IEEE-754 double radians, frame references
 * are independently Inertial=0 or Aircraft=1, duration is signed nanoseconds.
 * No range, time-order, priority or identifier constraints are inferred. */
typedef struct ams_mel_ir_stare_task_v1 {
    double center_azimuth_rad;
    double center_elevation_rad;
    int64_t duration_ns;
    uint32_t elevation_frame;
    uint32_t azimuth_frame;
    uint32_t command_id;
    ams_mel_ir_task_info_v1 task_info;
} ams_mel_ir_stare_task_v1;

/* Submit exactly SchedulingChannel::exec(IRSTStareTask). Same admission,
 * ownership, output-slot and Return wait/close contract as exec_abort below.
 * Unknown frames/action reject before provider entry. No callbacks registered
 * or synthesized. Completion is not proof of physical staring or acquisition. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_exec_stare(
    ams_mel_ir_scheduling *scheduling, const ams_mel_ir_stare_task_v1 *task,
    ams_mel_ir_return_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Submit the actual SchedulingChannel::exec(AbortTask) on an Enabled owner.
 * Borrows and copies task during this call; does not rewrite action to Abort.
 * Uses the existing Return request wait/close API. Output must point to NULL.
 * Attached/Failed/Closed return PROVIDER_FAILED before provider dispatch;
 * invalid pointers/action/output slot return INVALID_ARGUMENT. Provider exec
 * exceptions return PROVIDER_EXCEPTION. Submission invokes provider code without
 * the lifecycle mutex. Serialize handle access against Close until admission.
 * Admitted work independently retains the Scheduling graph across public owner,
 * Session, view and observer closure. Timeout never cancels/consumes the future.
 * A successful future preserves its actual Return payload, including Fail and
 * NotSupported; it proves neither physical abortion nor metadata delivery. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_exec_abort(
    ams_mel_ir_scheduling *scheduling, const ams_mel_ir_task_info_v1 *task,
    ams_mel_ir_return_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-011 SchedulingChannel foundation.
 *
 * Open requires that some Control::getCapabilities() entry publishes
 * ChannelType::Scheduling; otherwise it returns AMS_MEL_INITIALIZATION_FAILED
 * before any attachment. SchedulingChannel is conditional on provider tasking
 * support, so this outcome is an expected, non-fatal unsupported-provider
 * result: the Session stays usable. Open then builds the upstream Config with
 * ChannelType::Scheduling, calls Control::attachChannel exactly once, and
 * accepts only a non-null result that dynamic_casts to SchedulingChannel and
 * whose own ChannelCapability lists Scheduling. Null attachment returns
 * AMS_MEL_FACTORY_FAILED. An incompatible channel is detached and returns
 * AMS_MEL_INITIALIZATION_FAILED; if that detach fails, or ownership is
 * otherwise uncertain, the complete provider graph is retained permanently
 * and AMS_MEL_PROVIDER_FAILED is returned. A provider exception returns
 * AMS_MEL_PROVIDER_EXCEPTION (after a successful rollback detach,
 * AMS_MEL_INITIALIZATION_FAILED). *out_scheduling must be NULL on entry and
 * stays NULL on every failure. The owner keeps the Session graph and provider
 * library alive independently of the public Session.
 *
 * Open and successful standalone channel Disable leave an Attached owner;
 * Enable is explicit. Enable on an Enabled
 * owner is AMS_MEL_OK without a provider call. Provider Return other than
 * Success is AMS_MEL_PROVIDER_FAILED and an exception AMS_MEL_PROVIDER_EXCEPTION;
 * both mark the owner Failed, and a later Enable returns AMS_MEL_PROVIDER_FAILED
 * without retrying the provider.
 *
 * get_capabilities returns an owned ChannelCapability snapshot while Attached
 * or Enabled (AMS_MEL_PROVIDER_FAILED otherwise). TaskScheduleDepth is copied
 * verbatim: 0 is a valid mode in which the application, not a provider queue,
 * manages task priority; it does not mean Scheduling is unsupported.
 *
 * Enable refuses an active Buffer operation or uncertain Buffer ownership;
 * known registered Buffers are allowed. Disable preserves associations.
 * Close is idempotent for a NULL *scheduling. An unresolved registration
 * (including a logical unregister awaiting ownership reconciliation) or
 * an active Buffer operation refuses Close without consuming *scheduling,
 * stopping streams or starting physical cleanup. Otherwise it stops admission
 * and metadata streams, then disables an outstanding Enable cycle and detaches. Pending
 * requests and lifecycle calls defer physical teardown, retaining the graph.
 * A synchronous detach failure leaves *scheduling non-null for Close retry;
 * uncertain deferred detach retains the graph without a public owner. A
 * standalone Disable consumes the cycle's Disable attempt even on failure;
 * cleanup still reports that failure, including after successful detach. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_open(
    const ams_mel_session *session, const ams_mel_ir_scheduling_config_v1 *config,
    ams_mel_ir_scheduling **out_scheduling, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_enable(
    ams_mel_ir_scheduling *scheduling, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_get_capabilities(
    ams_mel_ir_scheduling *scheduling, ams_mel_ir_channel_capability **out_capability,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_close(
    ams_mel_ir_scheduling **scheduling, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Same Scheduling lifecycle as Close. Uses the shared detach result and
 * observation contract. An immediate refusal retains the owner; retry does
 * not repeat Close's Disable. An admitted request or lifecycle call may defer
 * detach. A Buffer guard reports rejected/no attempt, leaving admission intact.
 * All pointer arguments are required; *out_observation must initially be NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_close_with_result_v1(
    ams_mel_ir_scheduling **scheduling, ams_mel_ir_detach_result_v1 *out_result,
    ams_mel_ir_detach_observation **out_observation) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-056F: Track Close with the shared detach result. A Buffer guard
 * rejects before changing admission. An immediate refusal retains the owner;
 * explicit retry repeats any owed Close Disable, not a standalone Disable.
 * An admitted request or lifecycle call may defer detach. All pointer
 * arguments are required; *out_observation must initially be NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_close_with_result_v1(
    ams_mel_ir_track **track, ams_mel_ir_detach_result_v1 *out_result,
    ams_mel_ir_detach_observation **out_observation) AMS_MEL_NOEXCEPT;

/* Ordinary Image Close, including the control-only profile. An unresolved
 * application Buffer registration rejects without consuming the stream.
 * A detach completed before entry is not replayed. An in-flight or deferred
 * cleanup is observed through its existing owner; a ticket is returned only
 * when a consumed stream still has cleanup pending. No release, retry, or
 * shutdown guarantee is made by a provider detach Return. All pointer
 * arguments are required; *out_observation must initially be NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_close_with_result_v1(
    ams_mel_ir_stream **stream, ams_mel_ir_detach_result_v1 *out_result,
    ams_mel_ir_detach_observation **out_observation) AMS_MEL_NOEXCEPT;

/* Ordinary Image Stop, with unchanged queue draining, ownership and retry
 * rules. OK means a snapshot was delivered. NULL stream reports OWNER_ABSENT;
 * unresolved application registration reports OWNER_REJECTED. Otherwise the
 * public handle is always OWNER_RETAINED, even after successful detach. Neither
 * repeated Stop after terminal cleanup nor subsequent Close replays its Return.
 * A pending ticket observes the same physical attempt as a Close that joins it,
 * but retains Stop's owner disposition. The ticket owns result data only.
 * Both output pointers are required; *out_observation must initially be NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_stream_stop_with_result_v1(
    ams_mel_ir_stream *stream, ams_mel_ir_detach_result_v1 *out_result,
    ams_mel_ir_detach_observation **out_observation) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-012 opt-in Scheduling ExecuteTaskAck reception. The callback is
 * @RequiredIfIRSTTrackTasking upstream, so ams_mel_ir_scheduling_open,
 * _enable, _get_capabilities, _close and ams_mel_ir_channel_from_scheduling
 * never register it. Each open registers exactly the pinned
 * SchedulingChannel ExecuteTaskAck overload once per Scheduling owner; a
 * failed attempt also consumes the one shot. Invalid arguments (including a
 * zero queue_capacity) are rejected before the one shot is consumed.
 * Eligible: an Attached or Enabled owner; Failed or Closed (including a
 * retained detach-failed owner) returns INVALID_ARGUMENT and nothing is
 * registered. Provider registration runs without any bridge lock, so
 * synchronous delivery during registration is safe. out_registration
 * (nullable) receives the mapped upstream Return whenever
 * registerMetadataCallback returned a known value, so NOT_SUPPORTED, FAIL,
 * BAD_POINTER and NOT_IMPLEMENTED are distinguishable; it is unchanged for an
 * unknown Return (PROVIDER_FAILED) or a provider throw (PROVIDER_EXCEPTION).
 * Failure publishes no owner and leaves the retained callback state inactive
 * (upstream has no unregister). Registration never invokes any Scheduling
 * exec or send.
 *
 * Each non-null payload is copied before the callback returns into one bounded
 * DROP-INCOMING queue of queue_capacity events. A null payload is counted
 * malformed, even when the queue is full. When the queue is full a non-null
 * payload is counted queue-full WITHOUT allocating a snapshot. A snapshot
 * allocation failure rejects that event (malformed counter); no partial event
 * is ever published. No callback exception reaches provider code. A received
 * acknowledgement is not a task completion or success report.
 *
 * Scheduling Close stops the owner and wakes receivers; queued events still
 * drain. While admitted common requests defer physical teardown, the provider
 * channel and callback stay alive but nothing more is queued. Physical
 * teardown destroys the provider channel while the Session graph is still
 * retained and then waits for ExecuteTaskAck callbacks already inside the
 * bridge. Callbacks after metadata owner Close or Scheduling Close are
 * memory-safe and never enqueue. Session Close alone leaves a live Scheduling
 * owner and its reception usable through the retained provider graph. A failed
 * provider detach marks the
 * owner failed: Receive drains queued events and then reports
 * PROVIDER_FAILED. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_execute_task_ack_open(
    ams_mel_ir_scheduling *scheduling, size_t queue_capacity,
    ams_mel_ir_scheduling_execute_task_ack_metadata **out_metadata,
    ams_mel_ir_return_t *out_registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* TIMEOUT while active and empty (timeout_ms 0 polls; timeout is never
 * cancellation); STREAM_STOPPED once inactive/stopped and empty;
 * PROVIDER_FAILED once failed and empty. Queued events drain first, in
 * successful-enqueue order. out_event must be non-null and initially NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_execute_task_ack_receive(
    ams_mel_ir_scheduling_execute_task_ack_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_scheduling_execute_task_ack_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Saturating events_received, events_dropped_queue_full and
 * malformed_or_unsupported counts; does not consume events. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_execute_task_ack_get_counters(
    const ams_mel_ir_scheduling_execute_task_ack_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent; deactivates consumption, does not unregister the provider
 * callback, close the Scheduling owner or wait for callback quiescence. Events
 * already received remain owned by their event handles. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_execute_task_ack_close(
    ams_mel_ir_scheduling_execute_task_ack_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Borrowed immutable event-owned view, valid until
 * ams_mel_ir_scheduling_execute_task_ack_event_close, independent of the
 * owner, Scheduling owner, Session and provider library lifetime. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_execute_task_ack_event_view(
    const ams_mel_ir_scheduling_execute_task_ack_event *event,
    const ams_mel_ir_execute_task_ack_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent; NULL *event succeeds. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_execute_task_ack_event_close(
    ams_mel_ir_scheduling_execute_task_ack_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* IRMEL-ADA-013 opt-in Scheduling TaskExecutingRep reception. The callback is
 * @RequiredIfIRSTTrackTasking upstream, so ams_mel_ir_scheduling_open,
 * _enable, _get_capabilities, _close, ams_mel_ir_channel_from_scheduling and
 * ams_mel_ir_scheduling_execute_task_ack_open never register it, and this
 * open never registers ExecuteTaskAck. The two families have separate one-shot
 * attempts, callback states, queues, counters and owners, may both be open on
 * one Scheduling owner and may be opened in either order. Each open registers
 * exactly the pinned SchedulingChannel TaskExecutingRep overload once per
 * Scheduling owner; a failed attempt also consumes the one shot. Invalid
 * arguments (including a zero queue_capacity) are rejected before the one shot
 * is consumed. Eligible: an Attached or Enabled owner; Failed or Closed
 * (including a retained detach-failed owner) returns INVALID_ARGUMENT and
 * nothing is registered. Provider registration runs without any bridge lock,
 * so synchronous delivery during registration is safe. out_registration
 * (nullable) receives the mapped upstream Return whenever
 * registerMetadataCallback returned a known value; it is unchanged for an
 * unknown Return (PROVIDER_FAILED) or a provider throw (PROVIDER_EXCEPTION).
 * Failure publishes no owner and leaves the retained callback state inactive
 * (upstream has no unregister). No Scheduling exec or send is invoked.
 *
 * Each non-null payload is validated and copied before the callback returns
 * into one bounded DROP-INCOMING queue of queue_capacity events. A null
 * payload, a current or previous Task above AMS_MEL_IR_TASK_RESERVED_6
 * (including the NumTaskTypes sentinel 17) or a previous-task status above
 * AMS_MEL_IR_TASK_COMP_STATUS_SKIPPED rejects the whole report as malformed,
 * even when the queue is full. A valid report arriving while the queue is
 * full is counted queue-full WITHOUT allocating a snapshot. A snapshot
 * allocation failure rejects that report (malformed counter), preserves the
 * queued reports and does not prevent later reception. No partial report is
 * ever published and no callback exception reaches provider code. A received
 * report is not a task execution request, completion or success proof.
 *
 * Scheduling Close stops both metadata families and wakes their receivers;
 * queued reports still drain. While admitted common requests defer physical
 * teardown, the provider channel and both callbacks stay alive but nothing
 * more is queued. Physical teardown destroys the provider channel while the
 * Session graph is still retained and then waits for the ExecuteTaskAck and
 * TaskExecutingRep callbacks already inside the bridge. Later callbacks are
 * memory-safe and never enqueue. A failed provider detach marks both owners
 * failed: Receive drains queued reports and then reports PROVIDER_FAILED. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_task_executing_open(
    ams_mel_ir_scheduling *scheduling, size_t queue_capacity,
    ams_mel_ir_scheduling_task_executing_metadata **out_metadata,
    ams_mel_ir_return_t *out_registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* TIMEOUT while active and empty (timeout_ms 0 polls; timeout is never
 * cancellation); STREAM_STOPPED once inactive/stopped and empty;
 * PROVIDER_FAILED once failed and empty. Queued reports drain first, in
 * successful-enqueue order. out_event must be non-null and initially NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_task_executing_receive(
    ams_mel_ir_scheduling_task_executing_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_scheduling_task_executing_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Saturating events_received, events_dropped_queue_full and
 * malformed_or_unsupported counts of this family only; does not consume. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_task_executing_get_counters(
    const ams_mel_ir_scheduling_task_executing_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent; deactivates TaskExecutingRep consumption only. Does not
 * unregister the provider callback, affect an ExecuteTaskAck owner, close the
 * Scheduling owner or wait for callback quiescence. Events already received
 * remain owned by their event handles. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_task_executing_close(
    ams_mel_ir_scheduling_task_executing_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Borrowed immutable event-owned view, valid until
 * ams_mel_ir_scheduling_task_executing_event_close, independent of the
 * owner, Scheduling owner, Session and provider library lifetime. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_task_executing_event_view(
    const ams_mel_ir_scheduling_task_executing_event *event,
    const ams_mel_ir_task_executing_rep_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent; NULL *event succeeds. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_task_executing_event_close(
    ams_mel_ir_scheduling_task_executing_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Complete SchedCreatedRep payload in upstream vector order. RangeAzEl and
 * signed duration are copied without conversion. Task uses the shared
 * ams_mel_ir_task_t values (including Reserved1..Reserved6). */
typedef struct ams_mel_ir_activity_record_v1 {
    uint32_t activity_id;
    ams_mel_ir_task_t task_id;
    int32_t track_id;
    ams_mel_ir_range_az_el_v1 position;
    int64_t duration_ns;
} ams_mel_ir_activity_record_v1;

typedef struct ams_mel_ir_activity_span_v1 {
    const ams_mel_ir_activity_record_v1 *data; /* NULL for an empty span */
    size_t size; /* element count, not byte count */
} ams_mel_ir_activity_span_v1;

typedef struct ams_mel_ir_sched_created_rep_v1 {
    uint32_t command_id;
    uint32_t scan_id;
    int64_t estimated_duration_ns;
    uint32_t activity_count; /* provider scalar; independent of activities.size */
    ams_mel_ir_activity_span_v1 activities;
} ams_mel_ir_sched_created_rep_v1;

/* Opt in to just the SchedCreatedRep overload on an Attached or Enabled
 * Scheduling owner. Serialize open against Scheduling owner operations.
 * Invalid local arguments do not consume the independent one-shot attempt;
 * provider refusal/exception does. Registration runs unlocked and may deliver
 * synchronously. A known provider Return is written to out_registration (if
 * present); unknown/exception leaves it unchanged. Failed open publishes no
 * owner. out_metadata must be non-NULL and initially NULL.
 *
 * The queue is bounded in events (including in-progress reservations), not in
 * activities. Null, invalid Task (including the sentinel), overflow or copy
 * failure rejects the entire event as malformed. Full admission drops valid
 * incoming events without snapshot allocation. No callback data is borrowed
 * from the provider after callback return. No execution or correlation is
 * inferred from reception. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_schedule_created_open(
    ams_mel_ir_scheduling *scheduling, size_t queue_capacity,
    ams_mel_ir_scheduling_schedule_created_metadata **out_metadata,
    ams_mel_ir_return_t *out_registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Dequeue in successful-enqueue order. Scheduling Close wakes receivers;
 * queued events drain before STREAM_STOPPED or eventual PROVIDER_FAILED.
 * Zero timeout polls; timeout is not cancellation. out_event must be non-NULL
 * and initially NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_schedule_created_receive(
    ams_mel_ir_scheduling_schedule_created_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_scheduling_schedule_created_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_schedule_created_get_counters(
    const ams_mel_ir_scheduling_schedule_created_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Serialized against operations on the same stream. Idempotently deactivate
 * consumption, not registration; does not wait for callback quiescence. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_schedule_created_close(
    ams_mel_ir_scheduling_schedule_created_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* The immutable view AND its activity span borrow only from the event owner.
 * Both are valid until event_close, independent of every provider owner. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_schedule_created_event_view(
    const ams_mel_ir_scheduling_schedule_created_event *event,
    const ams_mel_ir_sched_created_rep_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_schedule_created_event_close(
    ams_mel_ir_scheduling_schedule_created_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Complete owned snapshot of the two published UpdateTrackListResponse getters.
 * All four TrackListResponse values are metadata, including the two rejections.
 * The identifier is opaque to the bridge; there is no correlation with send
 * or with a TrackListResponse future. */
typedef struct ams_mel_ir_update_track_list_response_v1 {
    uint32_t command_id;
    ams_mel_ir_track_list_response_t response;
} ams_mel_ir_update_track_list_response_v1;

/* Opt in to the independent, one-shot UpdateTrackListResponse callback while
 * Attached or Enabled. Serialize open against Scheduling owner operations.
 * Invalid local arguments do not consume the attempt; any provider attempt
 * does. Registration is unlocked and may deliver synchronously. A known
 * Return is written to out_registration when present; unknown/exception
 * leaves it unchanged. out_metadata must be non-NULL and initially NULL.
 * Null, unknown response or snapshot failure rejects the entire event;
 * a full queue drops valid incoming events without allocating a snapshot. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_update_track_list_open(
    ams_mel_ir_scheduling *scheduling, size_t queue_capacity,
    ams_mel_ir_scheduling_update_track_list_metadata **out_metadata,
    ams_mel_ir_return_t *out_registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Dequeue in successful-enqueue order. Zero timeout polls. Scheduling Close
 * wakes receivers; queued events drain before a terminal stopped/failure
 * status. out_event must be non-NULL and initially NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_update_track_list_receive(
    ams_mel_ir_scheduling_update_track_list_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_scheduling_update_track_list_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_update_track_list_get_counters(
    const ams_mel_ir_scheduling_update_track_list_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Serialize against operations on this stream. Discard queued events and
 * deactivate consumption, not registration. Does not cancel requests. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_update_track_list_close(
    ams_mel_ir_scheduling_update_track_list_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* The immutable view borrows only from the event owner and is valid until
 * event_close, independent of the stream and all provider owners. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_update_track_list_event_view(
    const ams_mel_ir_scheduling_update_track_list_event *event,
    const ams_mel_ir_update_track_list_response_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_update_track_list_event_close(
    ams_mel_ir_scheduling_update_track_list_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Complete fixed-size TaskEvents snapshot. The signed nanosecond count is
 * copied verbatim, without inferring an epoch. Identifiers are unsigned. */
#define AMS_MEL_IR_TASK_EVENT_NOT_SET UINT32_C(0)
#define AMS_MEL_IR_TASK_EVENT_SLEW_START UINT32_C(1)
#define AMS_MEL_IR_TASK_EVENT_SCAN_START UINT32_C(2)
#define AMS_MEL_IR_TASK_EVENT_BREAK_SCAN UINT32_C(3)
#define AMS_MEL_IR_TASK_EVENT_RESERVED_11 UINT32_C(4)
#define AMS_MEL_IR_TASK_EVENT_RESERVED_12 UINT32_C(5)
#define AMS_MEL_IR_TASK_EVENT_ACCEL_START UINT32_C(6)
#define AMS_MEL_IR_TASK_EVENT_ACCEL_COMPLETE UINT32_C(7)

typedef struct ams_mel_ir_task_events_v1 {
    uint32_t event_type;
    uint32_t scan_bar;
    uint32_t stop_number;
    int64_t system_time_ns;
    uint32_t track_id;
} ams_mel_ir_task_events_v1;

/* Explicitly opt in to the optional TaskEvents callback while Attached or
 * Enabled. Serialize open against Scheduling owner operations. Registration
 * runs unlocked and may deliver synchronously. Arguments rejected locally
 * do not consume the attempt. Once
 * the provider is called, there is no retry or unregister. A known Return
 * (including NotSupported) is written to out_registration when provided;
 * unknown values and exceptions leave it unchanged. Refusal does not fail
 * the Scheduling owner. out_metadata must be non-NULL and initially NULL.
 * The bounded queue drops valid incoming events when full; null, unknown
 * EventType and allocation failures are counted as malformed. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_task_events_open(
    ams_mel_ir_scheduling *scheduling, size_t queue_capacity,
    ams_mel_ir_scheduling_task_events_metadata **out_metadata,
    ams_mel_ir_return_t *out_registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Dequeue in successful-enqueue order. Zero timeout polls. Scheduling Close
 * wakes receivers; queued events drain before a terminal stopped/failure
 * status. out_event must be non-NULL and initially NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_task_events_receive(
    ams_mel_ir_scheduling_task_events_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_scheduling_task_events_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_task_events_get_counters(
    const ams_mel_ir_scheduling_task_events_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Serialize against operations on this stream. Discard queued events and
 * deactivate consumption, not registration. Does not cancel requests. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_task_events_close(
    ams_mel_ir_scheduling_task_events_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* The immutable view borrows only from the event owner and is valid until
 * event_close, independent of the stream and all provider owners. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_task_events_event_view(
    const ams_mel_ir_scheduling_task_events_event *event,
    const ams_mel_ir_task_events_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_task_events_event_close(
    ams_mel_ir_scheduling_task_events_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

typedef struct ams_mel_ir_scan_performance_report_v1 {
    ams_mel_ir_scan_param_v1 commanded;
    ams_mel_ir_scan_param_v1 achieved;
} ams_mel_ir_scan_performance_report_v1;

/* Explicitly opt in to the optional ScanPerformanceReport callback while Attached or
 * Enabled. Serialize open against Scheduling owner operations. Registration
 * runs unlocked and may deliver synchronously. Arguments rejected locally
 * do not consume the attempt. Once the provider is called, there is no retry or unregister. A known Return
 * (including NotSupported) is written to out_registration when provided;
 * unknown values and exceptions leave it unchanged. Refusal does not fail
 * the Scheduling owner. out_metadata must be non-NULL and initially NULL.
 * The bounded queue drops valid incoming events when full; null, unknown
 * nested discriminators and allocation failures are counted as malformed. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_scan_performance_open(
    ams_mel_ir_scheduling *scheduling, size_t queue_capacity,
    ams_mel_ir_scheduling_scan_performance_metadata **out_metadata,
    ams_mel_ir_return_t *out_registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Dequeue in successful-enqueue order. Zero timeout polls. Scheduling Close
 * wakes receivers; queued events drain before a terminal stopped/failure
 * status. out_event must be non-NULL and initially NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_scan_performance_receive(
    ams_mel_ir_scheduling_scan_performance_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_scheduling_scan_performance_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_scan_performance_get_counters(
    const ams_mel_ir_scheduling_scan_performance_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Serialize against operations on this stream. Discard queued events and
 * deactivate consumption, not registration. Does not cancel requests. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_scan_performance_close(
    ams_mel_ir_scheduling_scan_performance_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* The immutable view borrows only from the event owner and is valid until
 * event_close, independent of the stream and all provider owners. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_scan_performance_event_view(
    const ams_mel_ir_scheduling_scan_performance_event *event,
    const ams_mel_ir_scan_performance_report_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_scheduling_scan_performance_event_close(
    ams_mel_ir_scheduling_scan_performance_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Opt in to Image CandidateObjectMessage only, once per Attached/Running
 * acquisition or control attachment. No Start, frames or buffers required.
 * Absent capability: INITIALIZATION_FAILED, no provider registration. Duplicate
 * attempt: INVALID_ARGUMENT. On a normal provider return, registration (if
 * non-NULL) gets its exact uint32 value, even if unknown; otherwise untouched.
 * Any advertised refusal: PROVIDER_FAILED; throw: PROVIDER_EXCEPTION. Only
 * success publishes into an initially NULL slot. Serialize stream operations.
 *
 * This independent DROP-INCOMING queue uses the existing track_metadata_*
 * receive/get_counters/close and event_view_v2 (or v3)/event_close operations
 * below. Only CANDIDATE_OBJECT_MESSAGE is produced. Invalid input is counted;
 * copy exceptions fail the queue. Disable preserves it; Stop/Close allow drain.
 * Receiver Close does not unregister. Event views survive all parent closes
 * and borrow only from the event until event_close. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_candidate_open(
    ams_mel_ir_stream *stream, size_t queue_capacity,
    ams_mel_ir_track_metadata **out_metadata, ams_mel_ir_return_t *registration,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Independent optional Image PreProc registration. Same arguments, one-shot,
 * diagnostics and lifetime as image_candidate_open. Missing advertisement:
 * INITIALIZATION_FAILED without provider entry. Even NotSupported after entry
 * is PROVIDER_FAILED: no receiver is published. Only the v3 view carries the
 * CANDIDATE_OBJECT_PREPROC_MESSAGE payload. Its ordered vector length is
 * independent of header.number_of_cos and has no 900-entry limit. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_candidate_preproc_open(
    ams_mel_ir_stream *stream, size_t queue_capacity,
    ams_mel_ir_track_metadata **out_metadata, ams_mel_ir_return_t *registration,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* LOS3D is optional on both families. No frame delivery required. Values are
 * copied unchanged; the pin describes altitude as radians (ambiguous). */
typedef struct ams_mel_ir_los3d ams_mel_ir_los3d;
typedef uint32_t ams_mel_ir_los3d_reference_frame_t;
enum {
    AMS_MEL_IR_LOS3D_BODY = 0,
    AMS_MEL_IR_LOS3D_MFA = 1,
    AMS_MEL_IR_LOS3D_NED = 2
};
typedef struct ams_mel_ir_los3d_v1 {
    int64_t timestamp_ns;
    double slant_range, slant_range_error, slant_range_rate, slant_range_rate_error;
    double rv_rv, rv_rh, rh_rh, ps_rv, ps_rh, ps_ps;
    double azimuth, elevation, azimuth_uncertainty, elevation_uncertainty;
    double latitude, longitude, altitude;
    ams_mel_ir_los3d_reference_frame_t reference_frame;
} ams_mel_ir_los3d_v1;

/* Positive capacity, initially NULL output. Missing advertisement returns
 * INITIALIZATION_FAILED. One provider attempt per attachment (also on refusal
 * or throw); optional registration receives the exact Return only if returned.
 * Only OK publishes an owner. Serialize public handle use including Close. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_image_los3d_open(
    ams_mel_ir_stream *stream, size_t queue_capacity, ams_mel_ir_los3d **output,
    ams_mel_ir_return_t *registration, char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_stacked_los3d_open(
    ams_mel_ir_stacked *stacked, size_t queue_capacity, ams_mel_ir_los3d **output,
    ams_mel_ir_return_t *registration, char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Drop incoming on full. Zero polls; TIMEOUT never cancels. Drain FIFO before
 * STREAM_STOPPED or PROVIDER_FAILED. Only OK writes the independent value. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_los3d_receive(
    const ams_mel_ir_los3d *owner, uint32_t timeout_ms, ams_mel_ir_los3d_v1 *output,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_los3d_get_counters(
    const ams_mel_ir_los3d *owner, ams_mel_ir_metadata_counters_v1 *output,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent. Stops admission; no provider unregister or channel closure. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_los3d_close(
    ams_mel_ir_los3d **owner, char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Registers the @RequiredIfTrack IRSTTrackReport callback and opens bounded
 * owned polling of it. Valid while the Track channel is attached or enabled;
 * registration may occur before Enable or after successful standalone Disable.
 * Disable and re-enable do not reset the registration, FIFO or counters.
 *
 * Registration is one-shot: upstream declares no unregister operation, so only
 * one attempt per Track owner is permitted. Every later call returns
 * AMS_MEL_INVALID_ARGUMENT, including after a failed attempt.
 *
 * The callback state is published and the Track lifecycle lock released before
 * the provider registration call, so a provider that invokes the callback
 * synchronously from inside registerMetadataCallback cannot deadlock and cannot
 * lose that first report.
 *
 * A non-Success provider registration returns AMS_MEL_PROVIDER_FAILED and a
 * throwing registration returns AMS_MEL_PROVIDER_EXCEPTION; in both cases no
 * metadata owner escapes while the callback-accessible state stays retained by
 * the Track channel.
 *
 * The queue is bounded FIFO with DROP-INCOMING: once full, the incoming report
 * is dropped and the already queued reports are preserved in arrival order.
 * Counters saturate rather than wrap. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_metadata_open(
    ams_mel_ir_track *track, size_t queue_capacity,
    ams_mel_ir_track_metadata **out_metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

#define AMS_MEL_IR_TRACK_SELECT_IRST_TRACK_REPORT                UINT32_C(1)
#define AMS_MEL_IR_TRACK_SELECT_CANDIDATE_OBJECT_MESSAGE         UINT32_C(2)
#define AMS_MEL_IR_TRACK_SELECT_REQUEST_SYSTEM_TRACK_DATA        UINT32_C(4)
#define AMS_MEL_IR_TRACK_SELECT_CANDIDATE_OBJECT_PREPROC_MESSAGE  UINT32_C(8)

/* Selects only the given families, in the bit order above. Shares the legacy
 * one-shot and queue. Zero, unknown bits and a selected but unadvertised
 * CandidateObjectMessage are invalid without consuming the attempt. Any
 * selected provider refusal (including optional NotSupported) fails with a
 * diagnostic and no owner. Serialize with other owner operations except
 * competing metadata opens with distinct output storage. A provider-reentrant
 * Track Close defers teardown and prevents registration from publishing an owner.
 * Image candidate/PreProc and inherited communications owners are independent. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_metadata_open_v2(
    ams_mel_ir_track *track, size_t queue_capacity, uint32_t selection,
    ams_mel_ir_track_metadata **out_metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Returns a queued event first, whatever the lifecycle. Otherwise an empty
 * active queue reports AMS_MEL_TIMEOUT, an empty inactive or stopped queue
 * reports AMS_MEL_STREAM_STOPPED, and an empty failed queue reports
 * AMS_MEL_PROVIDER_FAILED. A zero timeout is a non-blocking poll. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_metadata_receive(
    ams_mel_ir_track_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_track_metadata_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Reuses the one shared saturating metadata counter record. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_metadata_get_counters(
    const ams_mel_ir_track_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent and nonblocking. Close marks public consumption inactive, prevents
 * future public enqueueing, wakes receivers, and deletes the wrapper. It does
 * NOT unregister the provider callback, which has no upstream unregister: the
 * retained callback may still be invoked safely afterwards and simply queues
 * nothing. Provider channel destruction remains the quiescence boundary. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_metadata_close(
    ams_mel_ir_track_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Borrows immutable adapter-owned event storage valid only until event_close.
 * Values copied out of the view remain valid independently of the Track
 * channel, the Session, and the provider library. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_metadata_event_view(
    const ams_mel_ir_track_metadata_event *event,
    const ams_mel_ir_track_metadata_event_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Same borrowed event, viewed through the v2 record. Identical ownership,
 * validity, and diagnostic rules as the v1 view; the returned pointer is the
 * same storage, because offsetof(v2, base) is 0 and the v1 view returns
 * &view->base. Every event kind is viewable through v2. Only v2 exposes the
 * CandidateObjectMessage payload and its two event-owned spans. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_metadata_event_view_v2(
    const ams_mel_ir_track_metadata_event *event,
    const ams_mel_ir_track_metadata_event_v2 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Same borrowed event, viewed through the v3 record. Identical ownership,
 * validity, and diagnostic rules as the v1 and v2 views; the returned pointer
 * is the same storage, because offsetof(v3, base) is 0 and offsetof(v2, base)
 * is 0, so all three views address one allocation. Every event kind is
 * viewable through v3. Only v3 exposes the CandidateObjectPreProcMessage
 * payload and its two event-owned spans. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_metadata_event_view_v3(
    const ams_mel_ir_track_metadata_event *event,
    const ams_mel_ir_track_metadata_event_v3 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_metadata_event_close(
    ams_mel_ir_track_metadata_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Conditionally required TrackChannel::send(TrackDataUpdate)
 * (@RequiredIfTrackUpdate). This is a distinct upstream condition from
 * @RequiredIfTrack itself.
 *
 * The complete update, including every borrowed UCI_ID descriptive label, is
 * validated and copied before the provider send, so nothing borrowed from the
 * application outlives this call. A track_status greater than
 * AMS_MEL_IR_TRACK_STATUS_DELETE, an invalid label, or any null required
 * pointer is AMS_MEL_INVALID_ARGUMENT.
 *
 * Submission requires the Track lifecycle to be Enabled; an attached, failed,
 * or closed Track reports AMS_MEL_PROVIDER_FAILED.
 *
 * The Track lifecycle mutex is released before the provider send, because a
 * provider is permitted to invoke the registered IRSTTrackReport metadata
 * callback synchronously from inside send(). Everything needed to own the
 * returned future is allocated before the send. The returned request remains
 * valid independently of the public Track and Session owners. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_submit_update(
    ams_mel_ir_track *track, const ams_mel_ir_track_data_update_v1 *update,
    ams_mel_ir_track_update_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Waits finitely. A zero timeout polls. Timeout means only "not ready yet": it
 * is never cancellation, request consumption, or provider interruption, and it
 * leaves *out_result untouched. Exactly one adapter completion worker calls
 * future::get(). A terminal result is cached permanently, so repeated Wait
 * calls return the identical terminal result and may use a differently sized
 * diagnostic buffer. Close must not race Wait on the same request handle. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_update_request_wait(
    const ams_mel_ir_track_update_request *request, uint32_t timeout_ms,
    ams_mel_ir_track_update_result_v1 *out_result, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Drops only the public request owner. Idempotent, nonblocking, and not
 * cancellation: pending provider work, the future, the Track state, the
 * provider channel, and the provider library all survive. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_update_request_close(
    ams_mel_ir_track_update_request **request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Optional TrackChannel::send(SystemTrackDataResponse) (@Optional). This is
 * neither @RequiredIfTrack nor @RequiredIfTrackUpdate.
 *
 * The complete response is validated and copied before the provider send. An
 * az_el_valid or range_valid value other than 0 or 1, or any null required
 * pointer, is AMS_MEL_INVALID_ARGUMENT. No numeric value is clamped or
 * normalized.
 *
 * Submission requires the Track lifecycle to be Enabled; an attached, failed,
 * or closed Track reports AMS_MEL_PROVIDER_FAILED.
 *
 * The Track lifecycle mutex is released before the provider send, because a
 * provider is permitted to invoke the registered IRSTTrackReport metadata
 * callback synchronously from inside send(). Everything needed to own the
 * returned future is allocated before the send. The returned request remains
 * valid independently of the public Track and Session owners, and it shares
 * the single Track pending-request accounting domain with TrackDataUpdate
 * requests: physical Track teardown is deferred until the total pending count
 * of both request families reaches zero. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_submit_system_track_data_response(
    ams_mel_ir_track *track,
    const ams_mel_ir_system_track_data_response_v1 *response,
    ams_mel_ir_track_system_response_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Waits finitely. A zero timeout polls. Timeout means only "not ready yet": it
 * is never cancellation, request consumption, or provider interruption, and it
 * leaves *out_result untouched. Exactly one adapter completion worker calls
 * future::get(). A terminal result is cached permanently, so repeated Wait
 * calls return the identical terminal result and may use a differently sized
 * diagnostic buffer. Close must not race Wait on the same request handle. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_system_response_request_wait(
    const ams_mel_ir_track_system_response_request *request, uint32_t timeout_ms,
    ams_mel_ir_track_system_response_result_v1 *out_result, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Drops only the public request owner. Idempotent, nonblocking, and not
 * cancellation: pending provider work, the future, the Track state, the
 * provider channel, and the provider library all survive. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_track_system_response_request_close(
    ams_mel_ir_track_system_response_request **request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Task 032B1 public common Channel view.
 *
 * A Channel view is a WEAK view of one existing typed family owner. Creating
 * one allocates the view only: no provider call, Session admission, family
 * lock, or lifetime change occurs, and the typed owner stays the only owner of
 * its provider Channel. The view never strongly owns typed family state, the
 * Session, the provider Channel, Control, or the provider library, so it may
 * outlive the typed owner and the Session without delaying teardown. After the
 * underlying family state is gone, every view operation returns
 * AMS_MEL_PROVIDER_FAILED with a NULL output.
 *
 * *out_channel must be NULL on entry and stays NULL on failure. Allocation
 * failure returns AMS_MEL_INTERNAL_ERROR. The source is borrowed only for the
 * duration of the call. Multiple independent views of one typed owner are
 * allowed. Operations on ONE view and ams_mel_ir_channel_close of that same
 * view must be externally serialized; distinct views need no serialization. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_from_c2(
    const ams_mel_ir_c2 *source, ams_mel_ir_channel **out_channel,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_from_stream(
    const ams_mel_ir_stream *source, ams_mel_ir_channel **out_channel,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_from_health(
    const ams_mel_ir_health *source, ams_mel_ir_channel **out_channel,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_from_instrumentation(
    const ams_mel_ir_instrumentation *source, ams_mel_ir_channel **out_channel,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_from_track(
    const ams_mel_ir_track *source, ams_mel_ir_channel **out_channel,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* IRMEL-ADA-011: weak common view of a Scheduling owner. Same rules as the
 * other families; Scheduling common requests use the Scheduling owner's own
 * request accounting, never another family's. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_from_scheduling(
    const ams_mel_ir_scheduling *source, ams_mel_ir_channel **out_channel,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Inherited KeepAlive through the shared Return engine. Valid while the
 * family's common request lifecycle admits requests (C2/Health/
 * Instrumentation/Track/Scheduling: Attached or Enabled; Image: Attached or
 * Running).
 * Uses the same per-Session admission (AMS_MEL_RESOURCE_EXHAUSTED when full)
 * and family request accounting as typed requests. Once admitted, the request
 * owns the family graph; the view does not. Use ams_mel_ir_return_request_wait
 * and ams_mel_ir_return_request_close. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_send_keepalive(
    const ams_mel_ir_channel *channel, ams_mel_ir_return_request **out_request,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Inherited CommsTest through the shared Comms engine. All three uint32 IDs
 * are preserved exactly. Same lifecycle, admission, and ownership rules as
 * KeepAlive. Use ams_mel_ir_channel_comms_request_wait/close. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_submit_comms_test(
    const ams_mel_ir_channel *channel,
    const ams_mel_ir_channel_comms_test_request_v1 *request,
    ams_mel_ir_channel_comms_request **out_request,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Temporarily locks the family state and applies exactly the corresponding
 * typed get_capabilities lifecycle and status mapping (C2/Health/
 * Instrumentation/Track: Attached or Enabled; Image: provider channel present
 * and not Stopping, Stopped, or Failed). The returned snapshot is independent
 * of the view, typed owner, Session, and provider library. */
/* Non-terminal Disable: C2, HealthAndStatus, Instrumentation, Scheduling, Track,
 * StackedImage and Image. Never-enabled/already-disabled is rejected for
 * acquisition Image and is an OK no-op for the other profiles. No detach,
 * cancellation, callback removal or quiescence is implied. Acquisition Image
 * stops admitting new frames; existing queued frames and leases remain valid
 * and continue to owe their individual releases. Start explicitly re-enables
 * the same Image attachment. Lifecycle operations
 * in progress and failed/closed/unsupported targets are refused. A failed
 * provider Disable consumes this cycle's attempt; Close detaches without retry.
 * Instrumentation, Scheduling and Track metadata registration, counters and
 * queues survive success; their typed submissions require explicit re-enable.
 * out_return is required and UINT32_MAX unless the provider actually returned
 * a Return (including on no-op and exception). Non-Success is PROVIDER_FAILED;
 * a thrown provider exception is PROVIDER_EXCEPTION. Distinct weak views can
 * race typed Close; serialize use/Close of the same public wrapper. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_disable(
    const ams_mel_ir_channel *channel, ams_mel_ir_return_t *out_return,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_get_capabilities(
    const ams_mel_ir_channel *channel,
    ams_mel_ir_channel_capability **out_capability,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Idempotent and nonblocking. Destroys only the weak view and sets *channel to
 * NULL. It does not close the typed owner, cancel pending requests, or enable,
 * disable, or detach anything. */
/* Explicit required common metadata registration on Health, Image (including
 * control-only), Track, StackedImage, Scheduling and Instrumentation. C2 uses
 * its own metadata queue. Track, Scheduling and Instrumentation allow
 * registration while Attached or Enabled, independently of typed metadata.
 * One provider attempt per typed channel, including refusal/exception; no
 * capability gate. registration receives the exact known provider Return on
 * normal return and is unchanged when no known Return is available.
 * Track or Instrumentation Close during registration prevents publication.
 * A synchronous callback is allowed. No callback is synthesized from a future.
 * The independent queue drops incoming events when full. All counters saturate.
 * Typed closure stops admission; queued copies drain before STOPPED or failure.
 * Successful standalone Disable preserves registration, queue and counters.
 * Close deactivates/relinquishes the receiver, not the installed callback.
 * Serialize operations/Close on one public handle; no unregister or disable
 * quiescence is promised. Output owner must initially be NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_comms_metadata_open(
    const ams_mel_ir_channel *channel, size_t queue_capacity,
    ams_mel_ir_channel_comms_metadata **out_metadata,
    ams_mel_ir_return_t *registration, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_comms_metadata_receive(
    const ams_mel_ir_channel_comms_metadata *metadata, uint32_t timeout_ms,
    ams_mel_ir_channel_comms_test_report_v1 *out_report, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_comms_metadata_get_counters(
    const ams_mel_ir_channel_comms_metadata *metadata,
    ams_mel_ir_metadata_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_comms_metadata_close(
    ams_mel_ir_channel_comms_metadata **metadata, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

AMS_MEL_API ams_mel_status_t ams_mel_ir_channel_close(
    ams_mel_ir_channel **channel, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* ------------------------------------------------------------------------
 * Task 033B RF DataMEL foundation.
 *
 * RF MEL is a provider family separate from the IR Session. An RF provider
 * DSO exports createDataMEL(config) -> DataMEL; there is no API_Manager,
 * Control, aperture configuration ID, or IR completion admission, and an
 * ams_mel_rf_data is never an ams_mel_session. The pinned RF MEL source is
 * open-arsenal RF MEL 762ce84c5555dd0f3ea66f36b321fecf8839b89f (Task 033A).
 *
 * The RF DataMEL surface includes live duration quantization as well as the
 * point-in-time MFA, PhysicalData and Tx power mode snapshots.
 * External/RDMA endpoints remain outside this RF slice; see docs/coverage.md
 * for the separately added ProductRx, Admin, C2, VA and Job surfaces.
 *
 * Threading: open shares no object. Version, MFA snapshot, quantization and Close on ONE
 * ams_mel_rf_data require external serialization (no internal lock is taken).
 * View and Close on ONE ams_mel_rf_mfa_info require external serialization;
 * independent snapshots may be read concurrently.
 * ------------------------------------------------------------------------ */

/* Unique public owner of one provider DataMEL and of the provider DSO that
 * created it. */
typedef struct ams_mel_rf_data ams_mel_rf_data;
/* Fully owned, immutable RFMFAInfo snapshot. After creation it references no
 * provider memory and is independent of the ams_mel_rf_data, the DataMEL, and
 * the provider DSO: it stays valid after RF Close and provider unload. */
typedef struct ams_mel_rf_mfa_info ams_mel_rf_mfa_info;

/* Raw upstream rfmel::JobDataFormat value. The 14 currently published values
 * are defined below; upstream publishes no MaxExclusive sentinel. Snapshot
 * storage keeps the raw value, so an unknown future value is preserved and
 * never dropped or rejected. */
typedef uint32_t ams_mel_rf_job_data_format_t;
#define AMS_MEL_RF_JOB_DATA_FORMAT_DIRECT_INT8 UINT32_C(0)
#define AMS_MEL_RF_JOB_DATA_FORMAT_DIRECT_INT16 UINT32_C(1)
#define AMS_MEL_RF_JOB_DATA_FORMAT_COMPLEX_INT8 UINT32_C(2)
#define AMS_MEL_RF_JOB_DATA_FORMAT_COMPLEX_INT16 UINT32_C(3)
#define AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_SMALL UINT32_C(4)
#define AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_MEDIUM UINT32_C(5)
#define AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_LARGE UINT32_C(6)
#define AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_EXTRA_LARGE UINT32_C(7)
#define AMS_MEL_RF_JOB_DATA_FORMAT_PDW_TYPE1 UINT32_C(8)
#define AMS_MEL_RF_JOB_DATA_FORMAT_PDW_TYPE2 UINT32_C(9)
#define AMS_MEL_RF_JOB_DATA_FORMAT_PDW_TYPE3 UINT32_C(10)
#define AMS_MEL_RF_JOB_DATA_FORMAT_LF_TYPE1 UINT32_C(11)
#define AMS_MEL_RF_JOB_DATA_FORMAT_LF_TYPE2 UINT32_C(12)
#define AMS_MEL_RF_JOB_DATA_FORMAT_LF_TYPE3 UINT32_C(13)

/* Upstream FrequencyRange copied verbatim, in Hz: min_hz is
 * getMinFrequency() and max_hz is getMaxFrequency(). Ranges are never
 * normalized, merged, sorted, clamped, or unit-converted, so min_hz > max_hz
 * is reported exactly as the provider produced it. */
typedef struct ams_mel_rf_frequency_range_v1 {
    double min_hz;
    double max_hz;
} ams_mel_rf_frequency_range_v1;

/* Spans in RF snapshots: data may be NULL only when size is 0. */
typedef struct ams_mel_rf_frequency_range_span_v1 {
    const ams_mel_rf_frequency_range_v1 *data;
    size_t size;
} ams_mel_rf_frequency_range_span_v1;

typedef struct ams_mel_rf_tx_power_mode_snapshot ams_mel_rf_tx_power_mode_snapshot;
typedef struct ams_mel_rf_tx_power_mode_v1 {
    uint32_t tx_power_mode_id;
    uint32_t is_linear_operation; /* exactly 0 or 1 */
    uint32_t tx_power_level;
    ams_mel_rf_frequency_range_span_v1 tx_frequency_ranges;
    double max_tx_duty_factor;
    int64_t max_tx_pulse_width_ns;
    double max_tx_atten;
    double tx_atten_step_size;
} ams_mel_rf_tx_power_mode_v1;
typedef struct ams_mel_rf_tx_power_mode_span_v1 {
    const ams_mel_rf_tx_power_mode_v1 *data;
    size_t size;
} ams_mel_rf_tx_power_mode_span_v1;

/* RequiredIfTransmit, independent published queries: no supportsTransmit gate.
 * Collection preserves provider order; empty is OK with {NULL,0}. Direct calls
 * the exact direct overload once and copies exactly one provider-returned mode,
 * even if its ID differs from the requested ID. All getters are read once.
 * Doubles and signed nanoseconds are copied without normalization/validation.
 * Snapshots own every mode/range; no provider reference or DataMEL child claim
 * survives creation. out_snapshot must point to NULL. Serialize Get with other
 * same-DataMEL operations/Close. bad_alloc => INTERNAL_ERROR; other exceptions
 * => PROVIDER_EXCEPTION. No partial owner escapes. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_get_tx_power_modes(
    const ams_mel_rf_data *data, uint32_t face_id,
    ams_mel_rf_tx_power_mode_snapshot **out_snapshot, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_get_tx_power_mode(
    const ams_mel_rf_data *data, uint32_t face_id, uint32_t tx_power_mode_id,
    ams_mel_rf_tx_power_mode_snapshot **out_snapshot, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* No allocation/provider calls. All spans remain valid until snapshot Close,
 * including after DataMEL Close/provider unload. Serialize View with Close on
 * the same owner. out_view must be non-NULL; its initial value is unrestricted. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_tx_power_mode_snapshot_view(
    const ams_mel_rf_tx_power_mode_snapshot *snapshot,
    ams_mel_rf_tx_power_mode_span_v1 *out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Consumes/nulls caller handle; idempotent for an already-NULL owner. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_tx_power_mode_snapshot_close(
    ams_mel_rf_tx_power_mode_snapshot **snapshot, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* All input spans and strings are borrowed only during submission. Exactly
 * one provider-created RX element group is included in each Job request. */
typedef struct ams_mel_rf_rx_element_group_config_v1 {
    ams_mel_string_view_v1 label;
    double desired_duty_factor;
    ams_mel_rf_frequency_range_span_v1 expected_center_frequencies;
    ams_mel_u64_span_v1 endpoint_ids;
    ams_mel_string_view_v1 data_pipe_label;
} ams_mel_rf_rx_element_group_config_v1;
typedef struct ams_mel_rf_job_request_config_v1 {
    uint32_t request_id;
    uint32_t priority;
    uint32_t precedence_within_priority;
    uint32_t is_interruptable; /* exactly 0 or 1 */
    ams_mel_u32_span_v1 instance_selection;
    ams_mel_rf_rx_element_group_config_v1 rx_group;
} ams_mel_rf_job_request_config_v1;
/* V1 above is frozen. V2 inputs are borrowed only during submission and copied
 * before provider entry. UTC fractions must be canonical: 0 <= fs < 10^15;
 * seconds use the full signed int64 domain. No normalization or time ordering
 * check is performed. Duration/lookahead forward exact signed femtoseconds. */
typedef struct ams_mel_rf_utc_time_v1 {
    int64_t seconds;
    int64_t fractional_femtoseconds;
} ams_mel_rf_utc_time_v1;
/* Each entry causes one addEndpointIDs call, in entry order. Labels are complete
 * UTF-8 without NUL (empty allowed); endpoint sets are nonempty and duplicate
 * IDs within an entry are invalid. Repeated labels cause repeated calls. */
typedef struct ams_mel_rf_rx_data_pipe_endpoint_config_v1 {
    ams_mel_string_view_v1 data_pipe_label;
    ams_mel_u64_span_v1 endpoint_ids;
} ams_mel_rf_rx_data_pipe_endpoint_config_v1;
typedef struct ams_mel_rf_rx_data_pipe_endpoint_config_span_v1 {
    const ams_mel_rf_rx_data_pipe_endpoint_config_v1 *data;
    size_t size;
} ams_mel_rf_rx_data_pipe_endpoint_config_span_v1;
typedef struct ams_mel_rf_rx_element_group_config_v2 {
    ams_mel_string_view_v1 label;
    double desired_duty_factor;
    ams_mel_rf_frequency_range_span_v1 expected_center_frequencies;
    ams_mel_rf_rx_data_pipe_endpoint_config_span_v1 data_pipe_endpoint_configs;
} ams_mel_rf_rx_element_group_config_v2;
typedef struct ams_mel_rf_rx_element_group_config_span_v2 {
    const ams_mel_rf_rx_element_group_config_v2 *data;
    size_t size;
} ams_mel_rf_rx_element_group_config_span_v2;
typedef struct ams_mel_rf_job_request_config_v2 {
    uint32_t request_id;
    uint32_t priority;
    uint32_t precedence_within_priority;
    uint32_t is_interruptable; /* exactly 0 or 1 */
    ams_mel_u32_span_v1 instance_selection; /* ordered vector, duplicates kept */
    ams_mel_rf_rx_element_group_config_span_v2 rx_groups; /* nonempty, ordered */
    ams_mel_rf_utc_time_v1 min_start_time;
    ams_mel_rf_utc_time_v1 max_complete_time;
    int64_t duration_femtoseconds;
    ams_mel_u8_span_v1 capability_id; /* arbitrary bytes, empty allowed */
    ams_mel_u8_span_v1 activity_id; /* arbitrary bytes, empty allowed */
    ams_mel_u32_span_v1 tx_power_mode_ids; /* set: duplicates collapse */
    int64_t lookahead_femtoseconds;
} ams_mel_rf_job_request_config_v2;
/* V1/V2 are frozen. These bridge tags select the exact pinned PointingType
 * variant, not an upstream enum. No coordinate/unit conversion or physical
 * validation is performed; active doubles include signed zero/infinity/NaN.
 * Only the selected payload is active. All other payloads are ignored. */
typedef uint32_t ams_mel_rf_pointing_kind_t;
#define AMS_MEL_RF_POINTING_ECEF UINT32_C(0)
#define AMS_MEL_RF_POINTING_LLA UINT32_C(1)
#define AMS_MEL_RF_POINTING_PLATFORM_RELATIVE UINT32_C(2)
#define AMS_MEL_RF_POINTING_FACE_RELATIVE UINT32_C(3)
#define AMS_MEL_RF_POINTING_BASELINE_RELATIVE UINT32_C(4)
typedef struct ams_mel_rf_vector3_v1 {
    double x;
    double y;
    double z;
} ams_mel_rf_vector3_v1;
typedef struct ams_mel_rf_az_el_v1 {
    double azimuth_rad;
    double elevation_rad;
} ams_mel_rf_az_el_v1;
typedef struct ams_mel_rf_ecef_pointing_v1 {
    ams_mel_rf_vector3_v1 location_m;
    ams_mel_rf_vector3_v1 velocity_mps;
    ams_mel_rf_utc_time_v1 time_of_validity;
} ams_mel_rf_ecef_pointing_v1;
typedef struct ams_mel_rf_lla_pointing_v1 {
    double latitude_rad;
    double longitude_rad;
    double altitude_m;
    double velocity_north_mps;
    double velocity_east_mps;
    double velocity_down_mps;
    ams_mel_rf_utc_time_v1 time_of_validity;
} ams_mel_rf_lla_pointing_v1;
typedef struct ams_mel_rf_pointing_v1 {
    ams_mel_rf_pointing_kind_t kind;
    ams_mel_rf_ecef_pointing_v1 ecef;
    ams_mel_rf_lla_pointing_v1 lla;
    ams_mel_rf_az_el_v1 platform_relative;
    ams_mel_rf_az_el_v1 face_relative;
    double baseline_relative_conic_rad;
} ams_mel_rf_pointing_v1;
typedef struct ams_mel_rf_pointing_span_v1 {
    const ams_mel_rf_pointing_v1 *data;
    size_t size;
} ams_mel_rf_pointing_span_v1;
typedef struct ams_mel_rf_rx_element_group_config_v3 {
    ams_mel_rf_rx_element_group_config_v2 group;
    ams_mel_rf_pointing_span_v1 expected_pointing_angles;
} ams_mel_rf_rx_element_group_config_v3;
typedef struct ams_mel_rf_rx_element_group_config_span_v3 {
    const ams_mel_rf_rx_element_group_config_v3 *data;
    size_t size;
} ams_mel_rf_rx_element_group_config_span_v3;
typedef struct ams_mel_rf_job_request_config_v3 {
    uint32_t request_id;
    uint32_t priority;
    uint32_t precedence_within_priority;
    uint32_t is_interruptable; /* exactly 0 or 1 */
    ams_mel_u32_span_v1 instance_selection;
    ams_mel_rf_rx_element_group_config_span_v3 rx_groups;
    ams_mel_rf_utc_time_v1 min_start_time;
    ams_mel_rf_utc_time_v1 max_complete_time;
    int64_t duration_femtoseconds;
    ams_mel_u8_span_v1 capability_id;
    ams_mel_u8_span_v1 activity_id;
    ams_mel_u32_span_v1 tx_power_mode_ids;
    int64_t lookahead_femtoseconds;
    uint32_t has_estimated_stab_point; /* exactly 0 or 1; 0 ignores payload */
    ams_mel_rf_pointing_v1 estimated_stab_point;
} ams_mel_rf_job_request_config_v3;
/* Existing E3 mode domain, also used by the v4 command envelope. */
typedef uint32_t ams_mel_rf_element_group_mode_t;
#define AMS_MEL_RF_ELEMENT_GROUP_MODE_RX ((ams_mel_rf_element_group_mode_t)0)
#define AMS_MEL_RF_ELEMENT_GROUP_MODE_TX ((ams_mel_rf_element_group_mode_t)1)
/* TxPowerLevel is an opaque exact uint32, NOT a TxPowerModeID. Zero is valid.
 * Labels are complete UTF-8 without NUL (empty allowed); duty is finite (0,1].
 * Frequency bounds are finite and min <= max, retaining caller order. */
typedef struct ams_mel_rf_tx_element_group_config_v1 {
    ams_mel_string_view_v1 label;
    uint32_t tx_power_level;
    double desired_duty_factor;
    ams_mel_rf_frequency_range_span_v1 expected_center_frequencies;
} ams_mel_rf_tx_element_group_config_v1;
/* Only the mode-selected payload is read or validated. Inactive bytes are
 * ignored entirely. Unknown modes reject before provider command creation. */
typedef struct ams_mel_rf_job_element_group_config_v4 {
    ams_mel_rf_element_group_mode_t mode;
    ams_mel_rf_rx_element_group_config_v3 rx;
    ams_mel_rf_tx_element_group_config_v1 tx;
} ams_mel_rf_job_element_group_config_v4;
typedef struct ams_mel_rf_job_element_group_config_span_v4 {
    const ams_mel_rf_job_element_group_config_v4 *data;
    size_t size;
} ams_mel_rf_job_element_group_config_span_v4;
typedef struct ams_mel_rf_job_request_config_v4 {
    uint32_t request_id;
    uint32_t priority;
    uint32_t precedence_within_priority;
    uint32_t is_interruptable;
    ams_mel_u32_span_v1 instance_selection;
    ams_mel_rf_job_element_group_config_span_v4 element_groups;
    ams_mel_rf_utc_time_v1 min_start_time;
    ams_mel_rf_utc_time_v1 max_complete_time;
    int64_t duration_femtoseconds;
    ams_mel_u8_span_v1 capability_id;
    ams_mel_u8_span_v1 activity_id;
    ams_mel_u32_span_v1 tx_power_mode_ids;
    int64_t lookahead_femtoseconds;
    uint32_t has_estimated_stab_point;
    ams_mel_rf_pointing_v1 estimated_stab_point;
} ams_mel_rf_job_request_config_v4;
/* Pinned RF MEL 762ce84 uses numeric_limits<Femtoseconds>::max(), whose
 * count is zero, NOT the duration representation's maximum. This aliases
 * an ordinary zero relative start: callers cannot distinguish those intentions
 * in the provider scalar interface. INT64_MAX is NOT this pinned sentinel.
 * A future pin change requires explicit provider/ABI compatibility review. */
#define AMS_MEL_RF_JOB_INTERVAL_CONTINUE_FROM_PREVIOUS_FS INT64_C(0)
/* Receive-only borrowed inputs, valid only during Add. Empty spans may have
 * NULL data. Labels are UTF-8 without embedded NUL (empty allowed). Counts
 * must fit provider size_t. Signed femtoseconds and doubles are unchanged:
 * no automatic quantization or domain/timing validation is performed. */
typedef struct ams_mel_rf_receive_event_config_v1 {
    uint32_t event_id;
    ams_mel_string_view_v1 element_group_label;
    int64_t start_femtoseconds;
    int64_t duration_femtoseconds;
    double center_frequency_hz;
    double sample_frequency_hz;
    uint64_t agc_processing_iterations;
    uint64_t ignored_post_agc_iterations;
    int64_t max_extension_femtoseconds;
} ams_mel_rf_receive_event_config_v1;
typedef struct ams_mel_rf_receive_event_config_span_v1 {
    const ams_mel_rf_receive_event_config_v1 *data;
    size_t size;
} ams_mel_rf_receive_event_config_span_v1;
typedef struct ams_mel_rf_job_interval_config_v1 {
    int64_t interval_start_femtoseconds;
    uint32_t interval_id;
    int64_t interval_starting_gap_femtoseconds;
    int64_t sequence_duration_femtoseconds;
    uint64_t sequence_repeat_count;
    int64_t calibration_duration_femtoseconds;
    int64_t interval_ending_gap_femtoseconds;
    uint32_t phase_coherence_with_prior; /* exactly 0 or 1 */
    uint64_t iterations_per_signal;
    double max_data_rate_bps;
    double max_sample_rate_hz;
    uint32_t job_details_id;
    ams_mel_rf_receive_event_config_span_v1 receive_events;
} ams_mel_rf_job_interval_config_v1;
typedef struct ams_mel_rf_job_interval_config_span_v1 {
    const ams_mel_rf_job_interval_config_v1 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v1;
/* v1 is frozen and keeps upstream Never. v2 preserves its complete layout. */
typedef uint32_t ams_mel_rf_job_interval_status_enable_t;
#define AMS_MEL_RF_INTERVAL_STATUS_NEVER UINT32_C(0)
#define AMS_MEL_RF_INTERVAL_STATUS_ALWAYS UINT32_C(1)
#define AMS_MEL_RF_INTERVAL_STATUS_ON_EXCEPTION UINT32_C(2)
typedef struct ams_mel_rf_job_interval_config_v2 {
    ams_mel_rf_job_interval_config_v1 interval;
    ams_mel_rf_job_interval_status_enable_t status_enable;
} ams_mel_rf_job_interval_config_v2;
typedef struct ams_mel_rf_job_interval_config_span_v2 {
    const ams_mel_rf_job_interval_config_v2 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v2;
/* Spatial RX profile. All spans are borrowed only during Add; NULL/zero is
 * valid. Pointings retain the F2 active-only UTC policy and exact doubles.
 * Indices must fit provider size_t; no relationship/count validation occurs.
 * Ordered pointings and group indices preserve duplicates. v1/v2 are frozen. */
typedef struct ams_mel_rf_receive_event_config_v2 {
    ams_mel_rf_receive_event_config_v1 event;
    uint64_t stab_point_index;
    ams_mel_u64_span_v1 applicable_rx_element_groups;
} ams_mel_rf_receive_event_config_v2;
typedef struct ams_mel_rf_receive_event_config_span_v2 {
    const ams_mel_rf_receive_event_config_v2 *data;
    size_t size;
} ams_mel_rf_receive_event_config_span_v2;
typedef struct ams_mel_rf_job_interval_config_v3 {
    int64_t interval_start_femtoseconds;
    uint32_t interval_id;
    int64_t interval_starting_gap_femtoseconds;
    int64_t sequence_duration_femtoseconds;
    uint64_t sequence_repeat_count;
    int64_t calibration_duration_femtoseconds;
    int64_t interval_ending_gap_femtoseconds;
    uint32_t phase_coherence_with_prior;
    uint64_t iterations_per_signal;
    double max_data_rate_bps;
    double max_sample_rate_hz;
    uint32_t job_details_id;
    ams_mel_rf_job_interval_status_enable_t status_enable;
    ams_mel_rf_pointing_span_v1 stab_points;
    ams_mel_rf_receive_event_config_span_v2 receive_events;
} ams_mel_rf_job_interval_config_v3;
typedef struct ams_mel_rf_job_interval_config_span_v3 {
    const ams_mel_rf_job_interval_config_v3 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v3;
/* Value-only RX controls. Doubles are forwarded without normalization or finite
 * checks. Polarization contains 0..2 ordered Stokes values. Booleans are 0/1;
 * enums must be known. Counts must fit size_t, with no relationship checks.
 * Activity ID is arbitrary binary data; TX power mode is not TxPowerLevel.
 * All spans are borrowed during synchronous Add. Older profiles remain frozen. */
typedef uint32_t ams_mel_rf_execution_type_t;
#define AMS_MEL_RF_EXECUTION_NORMAL UINT32_C(0)
#define AMS_MEL_RF_EXECUTION_CONDITIONAL UINT32_C(1)
typedef uint32_t ams_mel_rf_event_termination_type_t;
#define AMS_MEL_RF_EVENT_TERMINATION_INHIBIT UINT32_C(0)
#define AMS_MEL_RF_EVENT_TERMINATION_CANCEL UINT32_C(1)
typedef struct ams_mel_rf_stokes_vector_v1 {
    double s0;
    double s1;
    double s2;
    double s3;
} ams_mel_rf_stokes_vector_v1;
typedef struct ams_mel_rf_stokes_vector_span_v1 {
    const ams_mel_rf_stokes_vector_v1 *data;
    size_t size;
} ams_mel_rf_stokes_vector_span_v1;
typedef struct ams_mel_rf_receive_event_config_v3 {
    ams_mel_rf_receive_event_config_v2 event;
    ams_mel_rf_stokes_vector_span_v1 polarization;
    uint32_t polarization_beam_steer_correction;
    double phase_offset_rad;
    ams_mel_rf_execution_type_t execution_type;
    ams_mel_rf_event_termination_type_t termination_type;
    uint32_t allow_delay_start;
    uint64_t iteration_hold_count;
    uint64_t iteration_termination_count;
    uint32_t channelization_enabled;
} ams_mel_rf_receive_event_config_v3;
typedef struct ams_mel_rf_receive_event_config_span_v3 {
    const ams_mel_rf_receive_event_config_v3 *data;
    size_t size;
} ams_mel_rf_receive_event_config_span_v3;
typedef struct ams_mel_rf_job_interval_config_v4 {
    int64_t interval_start_femtoseconds;
    uint32_t interval_id;
    int64_t interval_starting_gap_femtoseconds;
    int64_t sequence_duration_femtoseconds;
    uint64_t sequence_repeat_count;
    int64_t calibration_duration_femtoseconds;
    int64_t interval_ending_gap_femtoseconds;
    uint32_t phase_coherence_with_prior;
    uint64_t iterations_per_signal;
    double max_data_rate_bps;
    double max_sample_rate_hz;
    uint32_t job_details_id;
    ams_mel_rf_job_interval_status_enable_t status_enable;
    ams_mel_rf_pointing_span_v1 stab_points;
    ams_mel_rf_receive_event_config_span_v3 receive_events;
    uint32_t tx_power_mode_id;
    ams_mel_u8_span_v1 activity_id;
    ams_mel_rf_execution_type_t execution_type;
} ams_mel_rf_job_interval_config_v4;
typedef struct ams_mel_rf_job_interval_config_span_v4 {
    const ams_mel_rf_job_interval_config_v4 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v4;

/* Optional OEM pulse configuration: value construction only, not detection.
 * Active enums/spans are structurally validated. M/N, signed femtoseconds and
 * all IEEE doubles pass unchanged. Threshold order and duplicates are retained.
 * Presence 0 ignores the entire payload and leaves upstream defaults untouched.
 * All input storage is borrowed only during synchronous Add. */
typedef uint32_t ams_mel_rf_pulse_threshold_reference_t;
#define AMS_MEL_RF_PD_REFERENCE_DBQ UINT32_C(0)
#define AMS_MEL_RF_PD_REFERENCE_DB_ABOVE_NOISE UINT32_C(1)
#define AMS_MEL_RF_PD_REFERENCE_DB_BELOW_SATURATION UINT32_C(2)
typedef uint32_t ams_mel_rf_pulse_timetag_threshold_t;
#define AMS_MEL_RF_PD_TIMETAG_50_PERCENT UINT32_C(0)
#define AMS_MEL_RF_PD_TIMETAG_90_PERCENT UINT32_C(1)
typedef struct ams_mel_rf_pulse_m_of_n_v1 {
    uint8_t m;
    uint8_t n;
} ams_mel_rf_pulse_m_of_n_v1;
typedef struct ams_mel_rf_pulse_threshold_v1 {
    double leading_edge_db;
    double trailing_edge_db;
} ams_mel_rf_pulse_threshold_v1;
typedef struct ams_mel_rf_pulse_threshold_span_v1 {
    const ams_mel_rf_pulse_threshold_v1 *data;
    size_t size;
} ams_mel_rf_pulse_threshold_span_v1;
typedef struct ams_mel_rf_pulse_detection_settings_v1 {
    ams_mel_rf_pulse_threshold_reference_t reference;
    ams_mel_rf_pulse_m_of_n_v1 leading_edge_m_of_n;
    ams_mel_rf_pulse_m_of_n_v1 trailing_edge_m_of_n;
    int64_t min_pulse_width_femtoseconds;
    ams_mel_rf_pulse_timetag_threshold_t timetag_amplitude_threshold;
    ams_mel_rf_pulse_threshold_span_v1 thresholds;
} ams_mel_rf_pulse_detection_settings_v1;
typedef struct ams_mel_rf_receive_event_config_v4 {
    ams_mel_rf_receive_event_config_v3 event;
    uint32_t has_pulse_detection_settings;
    ams_mel_rf_pulse_detection_settings_v1 pulse_detection_settings;
} ams_mel_rf_receive_event_config_v4;
typedef struct ams_mel_rf_receive_event_config_span_v4 {
    const ams_mel_rf_receive_event_config_v4 *data;
    size_t size;
} ams_mel_rf_receive_event_config_span_v4;
typedef struct ams_mel_rf_job_interval_config_v5 {
    int64_t interval_start_femtoseconds;
    uint32_t interval_id;
    int64_t interval_starting_gap_femtoseconds;
    int64_t sequence_duration_femtoseconds;
    uint64_t sequence_repeat_count;
    int64_t calibration_duration_femtoseconds;
    int64_t interval_ending_gap_femtoseconds;
    uint32_t phase_coherence_with_prior;
    uint64_t iterations_per_signal;
    double max_data_rate_bps;
    double max_sample_rate_hz;
    uint32_t job_details_id;
    ams_mel_rf_job_interval_status_enable_t status_enable;
    ams_mel_rf_pointing_span_v1 stab_points;
    ams_mel_rf_receive_event_config_span_v4 receive_events;
    uint32_t tx_power_mode_id;
    ams_mel_u8_span_v1 activity_id;
    ams_mel_rf_execution_type_t execution_type;
} ams_mel_rf_job_interval_config_v5;
typedef struct ams_mel_rf_job_interval_config_span_v5 {
    const ams_mel_rf_job_interval_config_v5 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v5;

typedef uint32_t ams_mel_rf_job_interval_completion_status_t;
#define AMS_MEL_RF_INTERVAL_COMPLETION_NONE UINT32_C(0)
#define AMS_MEL_RF_INTERVAL_COMPLETION_READY_FOR_NEXT_JOB_INTERVAL UINT32_C(1)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INTERRUPTED UINT32_C(2)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_SPATIAL_DATA UINT32_C(3)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_SIGNAL_DATA UINT32_C(4)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_TEMPORAL_DATA UINT32_C(5)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_IDENTIFIER_DATA UINT32_C(6)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_SPATIAL_DATA UINT32_C(7)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_SIGNAL_DATA UINT32_C(8)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_TEMPORAL_DATA UINT32_C(9)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_IDENTIFIER_DATA UINT32_C(10)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_SEQUENCE_TEMPORAL_DATA UINT32_C(11)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_SPATIAL_DATA UINT32_C(12)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_SIGNAL_DATA UINT32_C(13)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_TEMPORAL_DATA UINT32_C(14)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_IDENTIFIER_DATA UINT32_C(15)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_TEMPORAL_DATA UINT32_C(16)
#define AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_IDENTIFIER_DATA UINT32_C(17)
#define AMS_MEL_RF_INTERVAL_COMPLETION_COMPLETED UINT32_C(18)
#define AMS_MEL_RF_INTERVAL_COMPLETION_CANCELLED UINT32_C(19)
#define AMS_MEL_RF_INTERVAL_COMPLETION_LATE_CONTROLS UINT32_C(20)
#define AMS_MEL_RF_INTERVAL_COMPLETION_INVALID_CONTROLS UINT32_C(21)
#define AMS_MEL_RF_INTERVAL_COMPLETION_ANTENNA_FOV_ERROR UINT32_C(22)
#define AMS_MEL_RF_INTERVAL_COMPLETION_TRANSMIT_RF_INHIBITED UINT32_C(23)
#define AMS_MEL_RF_INTERVAL_COMPLETION_STARTED UINT32_C(24)
typedef uint32_t ams_mel_rf_job_event_log_trigger_t;
#define AMS_MEL_RF_LOG_TRIGGER_NONE UINT32_C(0)
#define AMS_MEL_RF_LOG_TRIGGER_EVENT_EXTENDED UINT32_C(1)
#define AMS_MEL_RF_LOG_TRIGGER_EVENT_TRIGGERED UINT32_C(2)
#define AMS_MEL_RF_LOG_TRIGGER_EVENT_RESUMED UINT32_C(3)
#define AMS_MEL_RF_LOG_TRIGGER_EVENT_CANCELLED UINT32_C(4)
#define AMS_MEL_RF_LOG_TRIGGER_EVENT_INHIBITED UINT32_C(5)
#define AMS_MEL_RF_LOG_TRIGGER_EVENT_DELAYED_START UINT32_C(6)
#define AMS_MEL_RF_LOG_TRIGGER_EVENT_TYPE_NOT_SUPPORTED UINT32_C(7)
typedef struct ams_mel_rf_job_event_log_entry_v1 {
    uint32_t event_id;
    ams_mel_rf_job_event_log_trigger_t trigger;
    int64_t time_seconds;
    int64_t time_fractional_femtoseconds;
} ams_mel_rf_job_event_log_entry_v1;
typedef struct ams_mel_rf_job_event_log_span_v1 {
    const ams_mel_rf_job_event_log_entry_v1 *data;
    size_t size;
} ams_mel_rf_job_event_log_span_v1;
typedef struct ams_mel_rf_job_interval_status_v1 {
    uint32_t interval_id;
    ams_mel_rf_job_interval_completion_status_t completion_status;
    ams_mel_rf_job_event_log_span_v1 event_log;
    ams_mel_u8_span_v1 activity_id;
} ams_mel_rf_job_interval_status_v1;
/* Capacity > 0. Zero payload limits accept only empty respective payloads.
 * Bounds apply to queued bridge copies, not provider argument construction,
 * concurrent callback temporaries, or application-retained events. */
typedef struct ams_mel_rf_job_interval_status_options_v1 {
    size_t queue_capacity;
    size_t max_event_log_entries;
    size_t max_activity_id_bytes;
} ams_mel_rf_job_interval_status_options_v1;
typedef struct ams_mel_rf_job_interval_status_counters_v1 {
    uint64_t callback_entries;
    uint64_t events_queued;
    uint64_t events_delivered;
    uint64_t queue_full_drops;
    uint64_t malformed_drops;
    uint64_t oversize_drops;
    uint64_t allocation_failures;
    uint64_t callbacks_after_close;
} ams_mel_rf_job_interval_status_counters_v1;
typedef struct ams_mel_rf_job_interval_status ams_mel_rf_job_interval_status;
typedef struct ams_mel_rf_job_interval_status_event ams_mel_rf_job_interval_status_event;
typedef struct ams_mel_rf_job ams_mel_rf_job;
/* One registration attempt per Job, before Finalize/full Cancel. Provider
 * registration is void: OK means normal return, NOT a delivery acknowledgement.
 * Its const-reference callable, queue state and DSO pin are retained forever;
 * no JobDetail/VA/C2 claim is retained by that shell. No unregister/quiescence
 * contract exists. Stream is an observer; Close makes no provider call.
 * Job Close stops it before any deferred cleanup and does not implicitly cancel.
 * Same-handle operations require external serialization with destruction. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_interval_status_open(
    ams_mel_rf_job *job, const ams_mel_rf_job_interval_status_options_v1 *options,
    ams_mel_rf_job_interval_status **out_stream, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Poll at zero; TIMEOUT/STREAM_STOPPED transfer nothing. Invalid output does
 * not consume. FIFO DROP-INCOMING; success transfers one immutable owner. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_interval_status_receive(
    ams_mel_rf_job_interval_status *stream, uint32_t timeout_ms,
    ams_mel_rf_job_interval_status_event **out_event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_interval_status_get_counters(
    const ams_mel_rf_job_interval_status *stream,
    ams_mel_rf_job_interval_status_counters_v1 *out_counters, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_interval_status_close(
    ams_mel_rf_job_interval_status **stream, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* View allocates/calls no provider. Spans live until Event Close, independently
 * of Job/stream/parents. Logs are event-ID key order, NOT chronological order.
 * Activity ID is arbitrary binary bytes, NOT UCI_ID/UUID/UTF-8. Both time counts
 * are exact signed int64; no timestamp recombination or normalization. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_interval_status_event_view(
    const ams_mel_rf_job_interval_status_event *event,
    const ams_mel_rf_job_interval_status_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_interval_status_event_close(
    ams_mel_rf_job_interval_status_event **event, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Always/OnException require this Job's registration to have returned normally
 * and its stream to be locally usable when checked, not proven provider delivery.
 * v1 remains Never. No incoming notification filtering by reporting mode. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_rx_intervals_v2(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v2 intervals,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Same ownership, lifecycle and locally usable status-registration gate as v2.
 * All values are prepared before the single provider Add; no hidden queries,
 * quantization, retry or TX construction. Provider semantic validation is final. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_rx_intervals_v3(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v3 intervals,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_rx_intervals_v4(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v4 intervals,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* RX interval LF commands are copied values, not hardware address pointers.
 * Ordered duplicates are retained. Input backing is borrowed only during Add.
 * OK means provider normal return, not LF availability or hardware execution. */
typedef struct ams_mel_rf_lf_address_value_v1 {
    uint64_t address;
    uint64_t value;
} ams_mel_rf_lf_address_value_v1;
typedef struct ams_mel_rf_lf_address_value_span_v1 {
    const ams_mel_rf_lf_address_value_v1 *data;
    size_t size;
} ams_mel_rf_lf_address_value_span_v1;
typedef struct ams_mel_rf_lf_command_v1 {
    uint32_t local_function_type_id;
    uint64_t local_function_instance;
    ams_mel_rf_lf_address_value_span_v1 address_values;
} ams_mel_rf_lf_command_v1;
typedef struct ams_mel_rf_lf_command_span_v1 {
    const ams_mel_rf_lf_command_v1 *data;
    size_t size;
} ams_mel_rf_lf_command_span_v1;
typedef struct ams_mel_rf_job_interval_config_v6 {
    ams_mel_rf_job_interval_config_v5 interval;
    ams_mel_rf_lf_command_span_v1 local_function_commands;
} ams_mel_rf_job_interval_config_v6;
typedef struct ams_mel_rf_job_interval_config_span_v6 {
    const ams_mel_rf_job_interval_config_v6 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v6;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_rx_intervals_v6(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v6 intervals,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Copied numeric product destination configuration, not owned/registered memory.
 * Caller/provider must enforce the published JobRequest endpoint-vector size and
 * corresponding ID matching contract and storage lifetime. No local matching,
 * address dereference/arithmetic, registration or transfer occurs. Order and
 * duplicates are retained; RX indices must fit provider size_t.
 * Presence 0 ignores all payload bytes; 1 copies even empty vectors; other values
 * are invalid. Structural acceptance does not establish hardware memory safety. */
typedef struct ams_mel_rf_product_stream_endpoint_v1 {
    uint64_t endpoint_id;
    uint64_t start_address;
    uint64_t max_bytes;
} ams_mel_rf_product_stream_endpoint_v1;
typedef struct ams_mel_rf_product_stream_endpoint_span_v1 {
    const ams_mel_rf_product_stream_endpoint_v1 *data;
    size_t size;
} ams_mel_rf_product_stream_endpoint_span_v1;
typedef struct ams_mel_rf_product_stream_params_v1 {
    ams_mel_u64_span_v1 applicable_rx_element_groups;
    ams_mel_rf_product_stream_endpoint_span_v1 endpoints;
} ams_mel_rf_product_stream_params_v1;
typedef struct ams_mel_rf_job_interval_config_v7 {
    ams_mel_rf_job_interval_config_v6 interval;
    uint32_t has_product_stream_params;
    ams_mel_rf_product_stream_params_v1 product_stream_params;
} ams_mel_rf_job_interval_config_v7;
typedef struct ams_mel_rf_job_interval_config_span_v7 {
    const ams_mel_rf_job_interval_config_v7 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v7;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_rx_intervals_v7(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v7 intervals,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_rx_intervals_v5(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v5 intervals,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Value-only endpoint association map. Exact UTF-8 labels (including empty)
 * and uint64 IDs are copied; the last occurrence of a composite label key wins.
 * Map iteration order is unspecified. No endpoint creation, association calls,
 * routing, memory registration, transfer or cross-object validation occurs.
 * Presence 0 ignores the entire span; 1 sets the complete map once, even empty;
 * other values are invalid. This does not set applicable-element-group labels
 * or change ProductStreamParams. Older profiles retain the empty map default. */
typedef struct ams_mel_rf_interval_endpoint_connection_v1 {
    ams_mel_string_view_v1 element_group_label;
    ams_mel_string_view_v1 data_pipe_label;
    uint64_t endpoint_id;
} ams_mel_rf_interval_endpoint_connection_v1;
typedef struct ams_mel_rf_interval_endpoint_connection_span_v1 {
    const ams_mel_rf_interval_endpoint_connection_v1 *data;
    size_t size;
} ams_mel_rf_interval_endpoint_connection_span_v1;
typedef struct ams_mel_rf_job_interval_config_v8 {
    ams_mel_rf_job_interval_config_v7 interval;
    uint32_t has_endpoint_connections;
    ams_mel_rf_interval_endpoint_connection_span_v1 endpoint_connections;
} ams_mel_rf_job_interval_config_v8;
/* Borrowed values copied synchronously. Indices must fit provider size_t.
 * Signed femtoseconds and IEEE doubles are forwarded without normalization.
 * Modulation remains {-1}; weights and waveform resources remain untouched. */
typedef struct ams_mel_rf_tx_event_config_v1 {
    uint32_t event_id;
    ams_mel_string_view_v1 element_group_label;
    int64_t start_femtoseconds;
    int64_t duration_femtoseconds;
    double center_frequency_hz;
    uint64_t stab_point_index;
    ams_mel_u64_span_v1 applicable_tx_element_groups;
    double tx_attenuation_db;
    int64_t rise_duration_femtoseconds;
    int64_t fall_duration_femtoseconds;
} ams_mel_rf_tx_event_config_v1;
typedef struct ams_mel_rf_tx_event_config_span_v1 {
    const ams_mel_rf_tx_event_config_v1 *data;
    size_t size;
} ams_mel_rf_tx_event_config_span_v1;
/* Presence 0 ignores the TX span entirely; 1 copies even an empty collection.
 * RX and TX vectors have independent ordering, not global interleaving. */
typedef struct ams_mel_rf_job_interval_config_v9 {
    ams_mel_rf_job_interval_config_v8 interval;
    uint32_t has_transmit_events;
    ams_mel_rf_tx_event_config_span_v1 transmit_events;
} ams_mel_rf_job_interval_config_v9;
typedef struct ams_mel_rf_job_interval_config_span_v9 {
    const ams_mel_rf_job_interval_config_v9 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v9;
/* Common JobEvent controls; polarization contains zero, one or two ordered
 * Stokes vectors. Boolean encodings are exactly 0/1; counts fit size_t.
 * IEEE doubles are copied without normalization (NaN payload not promised). */
typedef struct ams_mel_rf_tx_event_config_v2 {
    ams_mel_rf_tx_event_config_v1 event;
    ams_mel_rf_stokes_vector_span_v1 polarization;
    uint32_t polarization_beam_steer_correction;
    double phase_offset_rad;
    ams_mel_rf_execution_type_t execution_type;
    ams_mel_rf_event_termination_type_t termination_type;
    uint32_t allow_delay_start;
    uint64_t iteration_hold_count;
    uint64_t iteration_termination_count;
    uint32_t channelization_enabled;
} ams_mel_rf_tx_event_config_v2;
typedef struct ams_mel_rf_tx_event_config_span_v2 {
    const ams_mel_rf_tx_event_config_v2 *data;
    size_t size;
} ams_mel_rf_tx_event_config_span_v2;
/* Deliberately based on v8: one authoritative TX-v2 collection, not a v9
 * override. Neither TX-v1/v2 arrays nor v9/v10 intervals are interchangeable. */
typedef struct ams_mel_rf_job_interval_config_v10 {
    ams_mel_rf_job_interval_config_v8 interval;
    uint32_t has_transmit_events;
    ams_mel_rf_tx_event_config_span_v2 transmit_events;
} ams_mel_rf_job_interval_config_v10;
typedef struct ams_mel_rf_job_interval_config_span_v10 {
    const ams_mel_rf_job_interval_config_v10 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v10;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_intervals_v10(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v10 intervals,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Bridge tags, not native variant indices. Only the selected payload is read.
 * Values configure a provider; they do not execute modulation or transmit RF. */
typedef uint32_t ams_mel_rf_modulation_kind_t;
#define AMS_MEL_RF_MODULATION_TONE UINT32_C(0)
#define AMS_MEL_RF_MODULATION_PHASE_CODE UINT32_C(1)
#define AMS_MEL_RF_MODULATION_LINEAR_FREQUENCY UINT32_C(2)
typedef struct ams_mel_double_span_v1 {
    const double *data;
    size_t size;
} ams_mel_double_span_v1;
typedef struct ams_mel_i32_span_v1 {
    const int32_t *data;
    size_t size;
} ams_mel_i32_span_v1;
typedef struct ams_mel_rf_modulation_config_v1 {
    ams_mel_rf_modulation_kind_t kind;
    int64_t chip_duration_femtoseconds;
    ams_mel_double_span_v1 phase_chips_rad;
    double frequency_extent_hz;
} ams_mel_rf_modulation_config_v1;
typedef struct ams_mel_rf_modulation_config_span_v1 {
    const ams_mel_rf_modulation_config_v1 *data;
    size_t size;
} ams_mel_rf_modulation_config_span_v1;
/* Presence 0 retains {-1}; 1 copies even empty. Ordered zero-based references
 * resolve only in the same interval's active table. -1 means no modulation;
 * other negative values and out-of-table nonnegative values reject. */
typedef struct ams_mel_rf_tx_event_config_v3 {
    ams_mel_rf_tx_event_config_v2 event;
    uint32_t has_modulation_indices;
    ams_mel_i32_span_v1 modulation_indices;
} ams_mel_rf_tx_event_config_v3;
typedef struct ams_mel_rf_tx_event_config_span_v3 {
    const ams_mel_rf_tx_event_config_v3 *data;
    size_t size;
} ams_mel_rf_tx_event_config_span_v3;
/* A single TX collection over frozen v8, not v10. All presence flags are 0/1;
 * 0 ignores payload entirely, 1 copies even empty. Definitions and phase chips
 * are owned by prepared native values before synchronous provider Add. Signed
 * femtoseconds and IEEE doubles pass without physical validation or arithmetic.
 * Caller/provider enforce chip-count and LFM execution obligations. */
typedef struct ams_mel_rf_job_interval_config_v11 {
    ams_mel_rf_job_interval_config_v8 interval;
    uint32_t has_transmit_events;
    ams_mel_rf_tx_event_config_span_v3 transmit_events;
    uint32_t has_modulations;
    ams_mel_rf_modulation_config_span_v1 modulations;
} ams_mel_rf_job_interval_config_v11;
typedef struct ams_mel_rf_job_interval_config_span_v11 {
    const ams_mel_rf_job_interval_config_v11 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v11;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_intervals_v11(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v11 intervals,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Binary tags are bridge values, not native variant indices. V11 remains
 * limited to Tone, PhaseCode and LFM. Binary data is unpacked: each uint32_t
 * element must be exactly 0 or 1; size counts logical values, not bytes. */
#define AMS_MEL_RF_MODULATION_ON_OFF_KEYING UINT32_C(3)
#define AMS_MEL_RF_MODULATION_CPFSK_PULSE UINT32_C(4)
typedef struct ams_mel_rf_modulation_config_v2 {
    ams_mel_rf_modulation_config_v1 modulation;
    ams_mel_u32_span_v1 binary_data;
    int64_t pulse_duration_femtoseconds;
    double frequency_offset_hz;
} ams_mel_rf_modulation_config_v2;
typedef struct ams_mel_rf_modulation_config_span_v2 {
    const ams_mel_rf_modulation_config_v2 *data;
    size_t size;
} ams_mel_rf_modulation_config_span_v2;
/* Active fields: Tone kind only; PhaseCode chip duration/phase radians;
 * LFM frequency extent; OOK binary data; CPFSK binary data, chip duration,
 * pulse duration and frequency offset. All inactive fields are ignored.
 * Every active OOK length must match the final interval repeat count, even
 * if unused. One OOK table index may belong to only one TX event position;
 * repeated references within that event are valid. Equal-valued entries and
 * entries in separate intervals are independent. Empty/zero is structural
 * consistency only, not a provider execution promise. */
typedef struct ams_mel_rf_job_interval_config_v12 {
    ams_mel_rf_job_interval_config_v8 interval;
    uint32_t has_transmit_events;
    ams_mel_rf_tx_event_config_span_v3 transmit_events;
    uint32_t has_modulations;
    ams_mel_rf_modulation_config_span_v2 modulations;
} ams_mel_rf_job_interval_config_v12;
typedef struct ams_mel_rf_job_interval_config_span_v12 {
    const ams_mel_rf_job_interval_config_v12 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v12;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_intervals_v12(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v12 intervals,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Bridge tag, not a native variant position. V11 accepts 0..2, v12 0..4,
 * v13 0..5. The original nested kind is the only discriminator. */
#define AMS_MEL_RF_MODULATION_CUSTOM_WAVEFORM UINT32_C(5)
typedef struct ams_mel_rf_waveform_profile_params_v1 {
    int64_t chip_duration_femtoseconds;
    uint32_t update_phase;
    uint32_t update_delta_phase;
    uint32_t update_frequency_offset;
    uint32_t update_delta_frequency;
    uint32_t update_frequency_slope;
    uint32_t update_amplitude_factor;
    double phase_deg;
    double delta_phase_deg;
    double frequency_offset_hz;
    double delta_frequency_hz;
    double frequency_slope_hz_sec;
    double amplitude_factor;
} ams_mel_rf_waveform_profile_params_v1;
typedef struct ams_mel_rf_waveform_profile_params_span_v1 {
    const ams_mel_rf_waveform_profile_params_v1 *data;
    size_t size;
} ams_mel_rf_waveform_profile_params_span_v1;
typedef struct ams_mel_rf_waveform_profile_iterations_v1 {
    int32_t num_chip_iterations;
    int32_t waveform_profile_index;
} ams_mel_rf_waveform_profile_iterations_v1;
typedef struct ams_mel_rf_waveform_profile_iterations_span_v1 {
    const ams_mel_rf_waveform_profile_iterations_v1 *data;
    size_t size;
} ams_mel_rf_waveform_profile_iterations_span_v1;
typedef struct ams_mel_rf_event_waveform_profile_pattern_v1 {
    ams_mel_rf_waveform_profile_iterations_span_v1 steps;
} ams_mel_rf_event_waveform_profile_pattern_v1;
typedef struct ams_mel_rf_event_waveform_profile_pattern_span_v1 {
    const ams_mel_rf_event_waveform_profile_pattern_v1 *data;
    size_t size;
} ams_mel_rf_event_waveform_profile_pattern_span_v1;
typedef struct ams_mel_rf_custom_waveform_config_v1 {
    ams_mel_rf_waveform_profile_params_span_v1 profiles;
    ams_mel_rf_event_waveform_profile_pattern_span_v1 patterns;
} ams_mel_rf_custom_waveform_config_v1;
/* For kind 5 only custom_waveform is active; for 0..4 it is ignored.
 * All active flags are exactly 0/1. Every scalar is copied even with a false
 * update flag. Degrees stay degrees; frequency_slope_hz_sec maps verbatim to
 * get/setFrequencySlopeHzSec. Signed femtoseconds and IEEE doubles are not
 * normalized, clamped or filtered. NaN classification, not payload, is retained.
 * Steps reference this definition's final profile vector, without a sentinel.
 * Signed iteration counts (including zero/negative) are copied, not expanded.
 * Both vectors, empty patterns, order and duplicates are copied before Add.
 * This validates local references, not waveform execution. Application/provider
 * enforce duration matching, quantization and the pinned amplitude range 0..1;
 * no timing arithmetic, pattern-to-event assignment or synthesis is performed.
 * Borrowed spans need remain valid only throughout the synchronous call. */
typedef struct ams_mel_rf_modulation_config_v3 {
    ams_mel_rf_modulation_config_v2 modulation;
    ams_mel_rf_custom_waveform_config_v1 custom_waveform;
} ams_mel_rf_modulation_config_v3;
typedef struct ams_mel_rf_modulation_config_span_v3 {
    const ams_mel_rf_modulation_config_v3 *data;
    size_t size;
} ams_mel_rf_modulation_config_span_v3;
/* One authoritative table and TX-v3 collection over frozen v8. Outer presence
 * 0 ignores payload, 1 copies including empty, all other encodings reject. */
typedef struct ams_mel_rf_job_interval_config_v13 {
    ams_mel_rf_job_interval_config_v8 interval;
    uint32_t has_transmit_events;
    ams_mel_rf_tx_event_config_span_v3 transmit_events;
    uint32_t has_modulations;
    ams_mel_rf_modulation_config_span_v3 modulations;
} ams_mel_rf_job_interval_config_v13;
typedef struct ams_mel_rf_job_interval_config_span_v13 {
    const ams_mel_rf_job_interval_config_v13 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v13;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_intervals_v13(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v13 intervals,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_intervals_v9(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v9 intervals,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
typedef struct ams_mel_rf_job_interval_config_span_v8 {
    const ams_mel_rf_job_interval_config_v8 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v8;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_rx_intervals_v8(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v8 intervals,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
typedef struct ams_mel_rf_job_result_v1 {
    ams_mel_error_code_t error_code;
} ams_mel_rf_job_result_v1;
/* Immutable bridge-owned snapshot; pointers remain valid until Job Close. */
typedef struct ams_mel_rf_job_info_v1 {
    int64_t actual_start_seconds;
    int64_t actual_start_femtoseconds;
    int64_t total_job_duration_femtoseconds;
    uint32_t va_instance_id;
    uint32_t va_definition_id;
    uint32_t job_details_id;
    uint32_t job_request_id;
    int64_t lookahead_femtoseconds;
    ams_mel_u32_span_v1 rx_stream_ids;
} ams_mel_rf_job_info_v1;
/* Published JobStatus is result data, including Failed* and InProgress. */
typedef uint32_t ams_mel_rf_job_status_t;
#define AMS_MEL_RF_JOB_STATUS_NONE UINT32_C(0)
#define AMS_MEL_RF_JOB_STATUS_IN_PROGRESS UINT32_C(1)
#define AMS_MEL_RF_JOB_STATUS_COMPLETE UINT32_C(2)
#define AMS_MEL_RF_JOB_STATUS_FAILED_INVALID_ID UINT32_C(3)
#define AMS_MEL_RF_JOB_STATUS_FAILED_INTERRUPTED UINT32_C(4)
#define AMS_MEL_RF_JOB_STATUS_FAILED_INVALID_STATE UINT32_C(5)
typedef uint32_t ams_mel_rf_cancel_error_t;
#define AMS_MEL_RF_CANCEL_ERROR_NONE UINT32_C(0)
typedef struct ams_mel_rf_job_cancel_result_v1 {
    uint32_t cancelled; /* exactly 0 or 1, independent of error_code */
    ams_mel_rf_cancel_error_t error_code;
} ams_mel_rf_job_cancel_result_v1;

/* One face reported by RFMFAInfo::getFaceIDs(). Booleans are 0/1. Every *_fs
 * field is the upstream ams::util::math::Femtoseconds count() (int64_t
 * femtoseconds) with no unit conversion. Frequency ranges are, in order,
 * getRxFrequencyRanges, getTxFrequencyRanges, and getSampleFrequencyRange for
 * face_id. */
typedef struct ams_mel_rf_face_info_v1 {
    uint32_t face_id;

    uint32_t supports_receive;
    uint32_t supports_transmit;
    uint32_t requires_endpoint_association;

    int64_t agc_processing_time_fs;
    int64_t min_job_request_lead_time_fs;
    int64_t max_job_request_lead_time_fs;
    int64_t min_job_detail_lead_time_fs;
    int64_t tx_rx_switching_time_fs;
    int64_t rx_tx_switching_time_fs;
    int64_t tx_tx_switching_time_fs;
    int64_t rx_rx_switching_time_fs;

    ams_mel_rf_frequency_range_span_v1 rx_frequency_ranges;
    ams_mel_rf_frequency_range_span_v1 tx_frequency_ranges;
    ams_mel_rf_frequency_range_span_v1 sample_frequency_ranges;
} ams_mel_rf_face_info_v1;

typedef struct ams_mel_rf_face_info_span_v1 {
    const ams_mel_rf_face_info_v1 *data;
    size_t size;
} ams_mel_rf_face_info_span_v1;

/* Point-in-time RFMFAInfo snapshot.
 *
 * reported_num_faces is getNumFaces() verbatim. faces is built independently
 * from getFaceIDs() in the provider's std::set order; face IDs are provider
 * values and need not be 0..N-1. Upstream publishes no requirement that the
 * two agree, so reported_num_faces and faces.size are both preserved and never
 * forced equal. contains_open_additions is 0/1. scheduler_resolution_fs is the
 * schedulerResolution() femtosecond count. max_user_defined_context_bytes is
 * getMaxNumUserDefinedContextBytes(). supported_data_formats holds the raw
 * JobDataFormat values of getSupportedDataFormats() in the provider's std::set
 * order (the upstream enum's underlying order), including unknown values. */
typedef struct ams_mel_rf_mfa_info_v1 {
    uint64_t reported_num_faces;
    uint32_t contains_open_additions;
    int64_t scheduler_resolution_fs;
    uint64_t max_user_defined_context_bytes;

    ams_mel_u32_span_v1 supported_data_formats;
    ams_mel_rf_face_info_span_v1 faces;
} ams_mel_rf_mfa_info_v1;

typedef struct ams_mel_rf_physical_data ams_mel_rf_physical_data;
typedef struct ams_mel_rf_euler_v1 {
    double roll_rad;
    double pitch_rad;
    double yaw_rad;
} ams_mel_rf_euler_v1;
typedef struct ams_mel_rf_component_location_v1 {
    double offset_x_m;
    double offset_y_m;
    double offset_z_m;
    ams_mel_string_view_v1 key;
    ams_mel_string_view_v1 system_name;
} ams_mel_rf_component_location_v1;
typedef struct ams_mel_rf_physical_data_v1 {
    double antenna_height_m;
    double antenna_width_m;
    double lattice_angle_rad;
    ams_mel_rf_component_location_v1 location;
    ams_mel_rf_euler_v1 orientation;
    ams_mel_rf_euler_v1 boresight;
} ams_mel_rf_physical_data_v1;

/* Point-in-time owned PhysicalData snapshot. All doubles are copied verbatim
 * in published meters/radians, without finite-value restrictions. Both ForeignKey
 * strings are copied completely and must be valid UTF-8 without embedded NUL;
 * malformed strings fail closed with PROVIDER_FAILED. Empty strings are valid.
 * No provider reference or DataMEL child claim survives creation. Serialize Get
 * with operations/Close on DataMEL. out_physical must be non-NULL and initially
 * NULL. Exceptions: bad_alloc => INTERNAL_ERROR, others => PROVIDER_EXCEPTION. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_get_physical_data(
    const ams_mel_rf_data *data, uint32_t face_id,
    ams_mel_rf_physical_data **out_physical, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* No allocation/provider call. The immutable record and string storage remain
 * valid until snapshot Close, including after DataMEL Close/provider unload.
 * out_view must be non-NULL (as for MFA View, its initial value is unrestricted).
 * Serialize View with Close on the same snapshot. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_physical_data_view(
    const ams_mel_rf_physical_data *physical,
    const ams_mel_rf_physical_data_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Consumes owner, nulls caller handle, idempotent for already-NULL owner.
 * No provider call; independent of DataMEL lifetime. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_physical_data_close(
    ams_mel_rf_physical_data **physical, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* RF Admin is a distinct createAdminMEL factory owner; no DataMEL is involved.
 * C strings use the RF Data open conventions (NUL-terminated UTF-8, no embedded
 * NUL). out_admin must be non-NULL and initially NULL. Close consumes the owner
 * even if shutdown throws. Operations on one owner must be externally serialized.
 * The provider's false commandState result is OK with *accepted=0; it is not
 * an exception. State 0..14 maps directly to Common MEL MFA_State, while
 * MAX_EXCLUSIVE and all larger values are invalid. */
typedef struct ams_mel_rf_admin ams_mel_rf_admin;
/* Distinct createC2MEL factory owner. Open takes NUL-terminated UTF-8 C
 * strings (as RF Admin); out_c2 must point to NULL. Close consumes the owner,
 * shuts down once and destroys C2 before unloading the provider. A throwing
 * shutdown retains the uncertain C2/DSO graph permanently. Calls on one owner
 * must be externally serialized. VA requests are supported below; Jobs are not. */
typedef struct ams_mel_rf_c2 ams_mel_rf_c2;
typedef struct ams_mel_rf_virtual_aperture_request ams_mel_rf_virtual_aperture_request;
typedef struct ams_mel_rf_virtual_aperture ams_mel_rf_virtual_aperture;
/* Change notification, NOT a callback-time status snapshot. The provider's
 * reference argument is ignored: no getter, address/identity inspection, or
 * application callback. Register first, query E1 on the application thread,
 * Wait, then query again. Queries do not clear pending; transitions coalesce
 * and a successful Wait need not imply the next query differs.
 * One registration attempt per public VA (a bridge profile, not an upstream
 * restriction). Exact size_t keys including 0 and SIZE_MAX remain private.
 * Each exposed attempt permanently retains the exact callable, fixed signal
 * state and DSO pin, but no VA/C2/child claim. Removal does not prove quiescence;
 * validity of the callback reference remains the provider's responsibility. */
typedef struct ams_mel_rf_va_status_subscription ams_mel_rf_va_status_subscription;
typedef struct ams_mel_rf_va_status_subscription_statistics_v1 {
    uint64_t callback_entries;       /* All invocations, including after stop. */
    uint64_t callbacks_coalesced;    /* Active invocations while already pending. */
    uint64_t notifications_delivered; /* Successful Wait consumptions. */
    uint64_t callbacks_after_stop;   /* Invocations counted and discarded after stop. */
    uint32_t pending;               /* Consistent snapshot: exactly 0 or 1. */
    uint32_t stopped;               /* Consistent snapshot: exactly 0 or 1. */
} ams_mel_rf_va_status_subscription_statistics_v1;
/* All counters saturate at UINT64_MAX; Boolean pending drives wakeup even then.
 * Open/Unsubscribe must be serialized with all same-VA calls/Close. Wait and
 * Statistics may overlap VA Close, but all subscription calls must be serialized
 * with destruction of their own wrapper. No lock-free/hard-real-time guarantee.
 * Open requires a null output and synthesizes no initial notification. Provider
 * synchronous registration invocation is observable after successful Open.
 * Stored-then-throw registration stops/retains the shell, publishes no owner,
 * consumes the attempt, and does not invent a key. bad_alloc => INTERNAL_ERROR;
 * other exceptions => PROVIDER_EXCEPTION. Mutations must never be auto-retried. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_status_subscription_open(
    ams_mel_rf_virtual_aperture *va, ams_mel_rf_va_status_subscription **out_subscription,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* 0 polls; finite wait with no pending => TIMEOUT. Active pending is consumed
 * atomically => OK. Stop clears pending/wakes waiters and takes precedence =>
 * STREAM_STOPPED. Invalid arguments consume nothing. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_status_subscription_wait(
    ams_mel_rf_va_status_subscription *subscription, uint32_t timeout_ms,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Consistent copy, no consumption/provider call/allocation; unchanged on error. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_status_subscription_get_statistics(
    const ams_mel_rf_va_status_subscription *subscription,
    ams_mel_rf_va_status_subscription_statistics_v1 *out_statistics,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Matching live VA required; wrong-owner INVALID_ARGUMENT changes nothing.
 * Stop before exact-key removal, once only; outcome/diagnostic cached even on
 * exceptions. Wrapper remains open for Statistics; no Job cancel/finalize.
 * Provider removal may synchronously invoke callbacks or block. No drain wait. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_status_subscription_unsubscribe(
    ams_mel_rf_virtual_aperture *va, ams_mel_rf_va_status_subscription *subscription,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Local stop/consume/null only; null-idempotent. NO provider removal. VA Close
 * automatically removes a known key once even after local Close, destroys VA
 * then releases its claim. Surviving observers remain stopped. VA Close reports
 * deferred C2 shutdown failure first, otherwise cached/current removal failure,
 * otherwise OK. Cleanup is not skipped; bounded diagnostics preserve both where
 * possible. C2 Close alone does not stop a still-open VA subscription. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_status_subscription_close(
    ams_mel_rf_va_status_subscription **subscription,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
typedef struct ams_mel_rf_job_request ams_mel_rf_job_request;
/* All views and spans are borrowed only during Submit; the adapter copies
 * every string and UCI ID before calling the provider. A successful Submit
 * returns an owned request. Wait(0) polls, positive timeouts wait at most that
 * many milliseconds, and TIMEOUT does not cancel or consume the request or
 * modify the result. Terminal Wait results are cached; the diagnostic's
 * required size includes its NUL, even when the caller buffer is too small.
 * Claim uniquely transfers the C2 child to an owned VA after copying its
 * immutable snapshot; a second Claim fails. Request Close abandons an unclaimed
 * VA without blocking on its future. C2 Close consumes its owner and defers
 * shutdown until its last request/VA child is destroyed. VA Close consumes its
 * owner and reports a deferred shutdown failure; finalizers may ignore that
 * failure without unloading uncertain provider code. Access to the same owner
 * must be externally serialized. Job operations use the separate Job API. */
typedef struct ams_mel_rf_virtual_aperture_config_v1 {
    uint32_t va_definition_id;
    uint32_t priority;
    ams_mel_string_view_span_v1 local_function_info;
    ams_mel_string_view_v1 va_definition_file_info;
    ams_mel_uci_id_span_v1 capability_ids;
} ams_mel_rf_virtual_aperture_config_v1;
typedef struct ams_mel_rf_virtual_aperture_result_v1 {
    ams_mel_error_code_t error_code;
} ams_mel_rf_virtual_aperture_result_v1;
/* Immutable Claim-time borrowed view until VA Close; IDs iterate the provider set in
 * ascending order. Labels retain the provider vector's order. */
typedef struct ams_mel_rf_virtual_aperture_info_v1 {
    ams_mel_u32_span_v1 va_instance_ids;
    ams_mel_string_view_span_v1 element_group_labels;
    uint32_t is_single_group;
} ams_mel_rf_virtual_aperture_info_v1;
/* Live BaseVirtualAperture queries are distinct from the frozen Claim-time
 * info above. Same-owner calls must be externally serialized with VA Close.
 * The existing VA child claim allows querying after public C2 Close. Each
 * explicit query invokes its corresponding provider method once, without
 * caching, membership checks, or cross-call atomic consistency. */
typedef uint32_t ams_mel_rf_virtual_aperture_status_t;
#define AMS_MEL_RF_VA_STATUS_NONE UINT32_C(0)
#define AMS_MEL_RF_VA_STATUS_OPERATIONAL UINT32_C(1)
#define AMS_MEL_RF_VA_STATUS_DEGRADED UINT32_C(2)
#define AMS_MEL_RF_VA_STATUS_FAILED UINT32_C(3)
typedef struct ams_mel_rf_va_instance_list ams_mel_rf_va_instance_list;
/* @RequiredIfTransmit: four independent synchronous provider queries, not TX
 * execution or evidence of transmit support. Callers may inspect capabilities
 * separately; no capability gate, element-group lookup, Weights resource,
 * formula, reconciliation, caching or retry occurs here. WeightType is an ID.
 * Semantic upstream size_t inputs use stable uint64_t: unrepresentable values
 * fail INVALID_ARGUMENT before provider entry (never truncate). The live VA,
 * output pointer and diagnostic pairing are also validated before entry.
 * Radiated/peak results are dBW; gain/max attenuation results are dB.
 * Attenuation input is dB; frequency is Hz; u/v construct AnglePair{u,v}, the upstream
 * U,V line-of-sight/stabilization pair, without conversion or normalization.
 * Doubles including negative values, signed zero, infinity and NaN pass through;
 * outputs copy the provider double unchanged. NaN payload bits are not promised.
 * Every failure leaves the output untouched. bad_alloc => INTERNAL_ERROR;
 * other standard/unknown exceptions => PROVIDER_EXCEPTION. No result owner,
 * worker, registration or extra claim/DSO pin. Same-VA operations including Close
 * require external serialization. The existing claim permits parent-first calls
 * after public C2 Close; provider code executes outside bridge lifecycle locks. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_tx_radiated_power(
    const ams_mel_rf_virtual_aperture *va, uint64_t tx_element_group_id,
    uint32_t tx_power_mode_id, double tx_attenuation_db, uint64_t tx_weight_type,
    double center_frequency_hz, double u, double v, uint32_t va_instance_id,
    double *out_power_dbw, char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_tx_peak_radiated_power(
    const ams_mel_rf_virtual_aperture *va, uint64_t tx_element_group_id,
    uint32_t tx_power_mode_id, double tx_attenuation_db, double center_frequency_hz,
    uint32_t va_instance_id, double *out_power_dbw, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_tx_aperture_gain(
    const ams_mel_rf_virtual_aperture *va, uint64_t tx_element_group_id,
    uint32_t tx_power_mode_id, uint64_t tx_weight_type, double center_frequency_hz,
    double u, double v, uint32_t va_instance_id, double *out_gain_db,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_max_tx_attenuation(
    const ams_mel_rf_virtual_aperture *va, uint64_t tx_element_group_id,
    uint32_t tx_power_mode_id, uint32_t va_instance_id, double *out_attenuation_db,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Required live capability methods. False is successful data, not unsupported.
 * Each explicit call invokes the exact provider method once. Output is 0/1 on
 * success and untouched on failure. Same-owner serialization includes Close. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_is_cached_waveform_supported(
    const ams_mel_rf_virtual_aperture *va, uint32_t *out_supported, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_dynamic_weights_supported(
    const ams_mel_rf_virtual_aperture *va, uint32_t *out_supported, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
typedef struct ams_mel_rf_va_local_function_info_v1 {
    uint32_t local_function_type_id;
    uint64_t instance_count; /* exact widening of upstream size_t */
} ams_mel_rf_va_local_function_info_v1;
typedef struct ams_mel_rf_va_local_function_info_span_v1 {
    const ams_mel_rf_va_local_function_info_v1 *data;
    size_t size;
} ams_mel_rf_va_local_function_info_span_v1;
typedef struct ams_mel_rf_va_local_function_list ams_mel_rf_va_local_function_list;
typedef struct ams_mel_rf_va_local_function_status ams_mel_rf_va_local_function_status;
/* @RequiredIfLFSupport: independent live calls, each exact method called once.
 * No catalog/instance membership check or cross-call count reconciliation.
 * Catalog preserves ascending map keys, including zero counts. Status preserves
 * length/order/duplicates; index 0 is upstream LF instance 0. E1 reports are
 * independent. Empty results succeed with {NULL,0}. Creation output must be
 * initially NULL. Unknown status rejects the whole owner with PROVIDER_FAILED.
 * bad_alloc => INTERNAL_ERROR; other exceptions => PROVIDER_EXCEPTION.
 * Only bridge primitive storage survives creation: no new claim/worker/DSO pin.
 * Views borrow until Close, even after VA/C2 destruction and provider unload.
 * View/Close call no provider; Close consumes an owner and is null-idempotent. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_local_functions(
    const ams_mel_rf_virtual_aperture *va, ams_mel_rf_va_local_function_list **out_snapshot,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_local_function_list_view(
    const ams_mel_rf_va_local_function_list *snapshot,
    ams_mel_rf_va_local_function_info_span_v1 *out_view,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_local_function_list_close(
    ams_mel_rf_va_local_function_list **snapshot,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_local_function_status(
    const ams_mel_rf_virtual_aperture *va, uint32_t va_instance_id, uint32_t local_function_type_id,
    ams_mel_rf_va_local_function_status **out_snapshot,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Every u32 entry is validated in the existing ams_mel_rf_virtual_aperture_status_t
 * domain (0..3), not a second LF enum. View outputs are untouched on failure. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_local_function_status_view(
    const ams_mel_rf_va_local_function_status *snapshot, ams_mel_u32_span_v1 *out_view,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_local_function_status_close(
    ams_mel_rf_va_local_function_status **snapshot,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
typedef struct ams_mel_rf_va_instance_status_report ams_mel_rf_va_instance_status_report;
typedef struct ams_mel_rf_va_local_function_status_v1 {
    uint32_t local_function_type_id;
    /* Each element is a validated VirtualApertureStatus (0..3). Position is
     * provider LF-instance ordering, not a separately published instance ID. */
    ams_mel_u32_span_v1 statuses;
} ams_mel_rf_va_local_function_status_v1;
typedef struct ams_mel_rf_va_local_function_status_span_v1 {
    const ams_mel_rf_va_local_function_status_v1 *data;
    size_t size;
} ams_mel_rf_va_local_function_status_span_v1;
typedef struct ams_mel_rf_va_instance_status_report_v1 {
    uint32_t va_instance_id;
    ams_mel_rf_virtual_aperture_status_t status;
    ams_mel_rf_va_local_function_status_span_v1 local_functions;
} ams_mel_rf_va_instance_status_report_v1;
/* Known Degraded/Failed are OK result data; any unknown enum rejects the query
 * (the whole report, including nested values) with PROVIDER_FAILED. Scalar and
 * View outputs are untouched on failure. Creation outputs must point to NULL.
 * bad_alloc maps to INTERNAL_ERROR; other exceptions to PROVIDER_EXCEPTION. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_id(
    const ams_mel_rf_virtual_aperture *va, uint32_t *out_id, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_status(
    const ams_mel_rf_virtual_aperture *va, ams_mel_rf_virtual_aperture_status_t *out_status,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_instance_status(
    const ams_mel_rf_virtual_aperture *va, uint32_t instance_id,
    ams_mel_rf_virtual_aperture_status_t *out_status, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Plain copied snapshots retain no VA/C2/provider/DSO. Vector order and
 * duplicates are preserved; empty lists/spans are {NULL,0}. View allocates
 * nothing and calls no provider. Borrowed views last until snapshot Close;
 * they survive VA/C2 teardown and unpinned provider DSO unload. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_all_instances(
    const ams_mel_rf_virtual_aperture *va, ams_mel_rf_va_instance_list **out_list,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_instances(
    const ams_mel_rf_virtual_aperture *va, uint32_t face_id,
    ams_mel_rf_va_instance_list **out_list, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_instance_list_view(
    const ams_mel_rf_va_instance_list *list, ams_mel_u32_span_v1 *out_view,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_instance_list_close(
    ams_mel_rf_va_instance_list **list, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Copy of ONE provider-returned value. Returned instance ID is authoritative,
 * even if different from the requested ID. Groups preserve ascending map-key
 * order, including empty vectors; inner status order/length is unchanged.
 * No separate LF queries, list reconciliation, or direct-status comparison. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_instance_status_report(
    const ams_mel_rf_virtual_aperture *va, uint32_t instance_id,
    ams_mel_rf_va_instance_status_report **out_report, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_instance_status_report_view(
    const ams_mel_rf_va_instance_status_report *report,
    const ams_mel_rf_va_instance_status_report_v1 **out_view, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Both snapshot Close operations consume the owner; already-NULL is OK. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_instance_status_report_close(
    ams_mel_rf_va_instance_status_report **report, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_c2_submit_virtual_aperture(
    ams_mel_rf_c2 *c2, const ams_mel_rf_virtual_aperture_config_v1 *config,
    ams_mel_rf_virtual_aperture_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_request_wait(
    const ams_mel_rf_virtual_aperture_request *request, uint32_t timeout_ms,
    ams_mel_rf_virtual_aperture_result_v1 *result, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_request_claim(
    ams_mel_rf_virtual_aperture_request *request,
    ams_mel_rf_virtual_aperture **out_va, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_request_close(
    ams_mel_rf_virtual_aperture_request **request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_view(
    const ams_mel_rf_virtual_aperture *va,
    const ams_mel_rf_virtual_aperture_info_v1 **out_info, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_close(
    ams_mel_rf_virtual_aperture **va, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Same-owner calls (including VA Close) must be externally serialized.
 * Wait timeout is not cancellation. Request Close is nonblocking abandonment.
 * Claim is unique; Job Close does not call finalize or cancelJob. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_submit_job(
    ams_mel_rf_virtual_aperture *va, const ams_mel_rf_job_request_config_v1 *config,
    ams_mel_rf_job_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Same async owner/lifecycle as v1. At least one RX group is required; identical
 * labels are not deduplicated. No descriptor/DataPipe/capability lookup occurs.
 * Pointing and MFADrivenControls callback fields retain upstream defaults. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_submit_job_v2(
    ams_mel_rf_virtual_aperture *va, const ams_mel_rf_job_request_config_v2 *config,
    ams_mel_rf_job_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Same hardened async path/owners as v1/v2, with independent optional estimated
 * point and ordered RX group pointings (duplicates retained). Empty spans make
 * no pointing calls. Unknown kinds and noncanonical active ECEF/LLA UTC reject
 * before provider command creation; inactive payloads/times are not validated.
 * No capability auto-gate. Provider requestJob decides semantic validity.
 * With has_estimated_stab_point=0 the upstream default is never read or set.
 * MFADrivenControls/callback fields remain untouched. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_submit_job_v3(
    ams_mel_rf_virtual_aperture *va, const ams_mel_rf_job_request_config_v3 *config,
    ams_mel_rf_job_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* One nonempty ordered mixed RX/TX sequence, including repeated labels.
 * Same hardened submission/Wait/Claim/Close path. RX retains v3 behavior.
 * TX calls duty, power, frequencies only: no endpoints or expected pointing.
 * No capability lookup, callbacks, TX events, or TX interval execution. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_submit_job_v4(
    ams_mel_rf_virtual_aperture *va, const ams_mel_rf_job_request_config_v4 *config,
    ams_mel_rf_job_request **out_request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_request_wait(
    const ams_mel_rf_job_request *request, uint32_t timeout_ms,
    ams_mel_rf_job_result_v1 *result, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_request_claim(
    ams_mel_rf_job_request *request, ams_mel_rf_job **out_job, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_request_close(
    ams_mel_rf_job_request **request, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_view(
    const ams_mel_rf_job *job, const ams_mel_rf_job_info_v1 **out_info,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Serialize calls on the same public owner with Close. Finalize and Cancel are
 * independently one-shot; Cancel attempted first prohibits Finalize. A pending
 * Wait never modifies out_status. Close does not cancel or wait for the worker. */
/* Synchronous mutating operations: never retry for a longer diagnostic.
 * Add/Flush reject after Finalize or full Cancel has been attempted.
 * Cancel_Remaining is repeatable before/during/after Finalize, but rejects
 * after full Cancel has been attempted. Rejection is PROVIDER_FAILED.
 * Same-owner public operations/Close must be externally serialized. Provider
 * calls run outside JobState's mutex; no new worker/owner is created.
 * bad_alloc => INTERNAL_ERROR, all other exceptions => PROVIDER_EXCEPTION.
 * Unsupported fields retain upstream defaults, including status-enable Never. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_rx_intervals(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v1 intervals,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_flush(
    ams_mel_rf_job *job, char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_cancel_remaining_intervals(
    ams_mel_rf_job *job, char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Repeatable synchronous command, admitted before/during/after Finalize, but
 * blocked after any full Cancel attempt (even False/throw). OK means only that
 * the provider's void method returned without throwing: not acceptance, changed
 * scheduling, or notification. Status registration is optional. IDs and signed
 * femtoseconds are forwarded exactly, including zero and INT64_MIN/MAX; no local
 * lookup, allowance accounting, sentinel translation or quantization occurs.
 * Provider runs outside bridge locks and may deliver status before return.
 * Never automatically retry on exception or a short diagnostic buffer. Explicit
 * application retries require provider-specific knowledge of partial mutation.
 * Same-Job operations, including Close, must be externally serialized. The
 * immutable Job snapshot remains a point-in-time snapshot. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_extend_event(
    ams_mel_rf_job *job, uint32_t interval_id, uint32_t event_id,
    int64_t added_duration_femtoseconds, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_finalize(
    ams_mel_rf_job *job, char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_wait_status(
    const ams_mel_rf_job *job, uint32_t timeout_ms,
    ams_mel_rf_job_status_t *out_status, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_cancel(
    ams_mel_rf_job *job, ams_mel_rf_job_cancel_result_v1 *out_result,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_close(
    ams_mel_rf_job **job, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Query this live C2MEL's getVersionInfo(), not the bridge ABI. Serialize
 * with all use and close of this owner. Same caller-owned output, UTF-8,
 * sizing (including NUL), diagnostic and error rules as
 * ams_mel_rf_data_get_provider_version. Copies survive owner closure. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_c2_get_provider_version(
    const ams_mel_rf_c2 *c2, ams_mel_provider_version_v1 *out_version,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_c2_open(
    const char *library_path, const char *configuration,
    ams_mel_rf_c2 **out_c2, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_c2_close(
    ams_mel_rf_c2 **c2, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Query this live AdminMEL's getVersionInfo(), not the bridge ABI. Serialize
 * with all use and close of this owner. Same caller-owned output, UTF-8,
 * sizing (including NUL), diagnostic and error rules as
 * ams_mel_rf_data_get_provider_version. Copies survive owner closure. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_admin_get_provider_version(
    const ams_mel_rf_admin *admin, ams_mel_provider_version_v1 *out_version,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_admin_open(
    const char *library_path, const char *configuration,
    ams_mel_rf_admin **out_admin, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_admin_command_state(
    ams_mel_rf_admin *admin, ams_mel_rf_mfa_state_t state,
    uint32_t *accepted, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_admin_close(
    ams_mel_rf_admin **admin, char *diagnostic,
    size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Opens library_path with the platform dynamic loader (RTLD_NOW |
 * RTLD_LOCAL), resolves the pinned RF MEL createDataMEL export, and calls it
 * exactly once from private C++ with configuration. configuration is a
 * provider-specific, NUL-terminated UTF-8 string passed verbatim as
 * std::string_view (same input conventions as ams_mel_session_open).
 * library_path, configuration, and out_data must be non-NULL and *out_data
 * must be NULL.
 *
 * Status: AMS_MEL_LIBRARY_LOAD_FAILED (dlopen), AMS_MEL_SYMBOL_NOT_FOUND (no
 * createDataMEL), AMS_MEL_FACTORY_FAILED (factory returned null),
 * AMS_MEL_INTERNAL_ERROR (std::bad_alloc), AMS_MEL_PROVIDER_EXCEPTION (any
 * other factory exception). On every failure *out_data stays NULL and the
 * provider DSO is unloaded. Diagnostics follow ams_mel_session_open. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_open(
    const char *library_path,
    const char *configuration,
    ams_mel_rf_data **out_data,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Queries RFMEL::getVersionInfo with exactly the semantics of
 * ams_mel_session_get_provider_version: caller-owned vendor/description
 * buffers, *_required counts include the NUL, AMS_MEL_BUFFER_TOO_SMALL writes
 * only the *_required fields, provider strings with invalid UTF-8 or an
 * embedded NUL are AMS_MEL_PROVIDER_EXCEPTION, and provider exceptions are
 * contained. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_get_provider_version(
    const ams_mel_rf_data *data,
    ams_mel_provider_version_v1 *out_version,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Live RFMFAInfo::quantizeDuration query. Both input and output are exact signed
 * int64 femtosecond counts; no unit conversion or snapshot is involved. On any
 * failure the output is untouched. Callers must externally serialize this call
 * with DataMEL Close and other operations on the same public owner. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_quantize_duration(
    const ams_mel_rf_data *data,
    int64_t unquantized_femtoseconds,
    int64_t *out_quantized_femtoseconds,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Takes a point-in-time RFMFAInfo snapshot (see ams_mel_rf_mfa_info_v1).
 * Only these getters are called: getNumFaces, containsOpenAdditions,
 * schedulerResolution, getMaxNumUserDefinedContextBytes,
 * getSupportedDataFormats, getFaceIDs and, for each reported face ID only,
 * supportsReceive, supportsTransmit, requiresEndpointAssociation,
 * getAGCProcessingTime, min/maxJobRequestLeadTime, minJobDetailLeadTime, the
 * four switching times, getRx/TxFrequencyRanges, and getSampleFrequencyRange.
 *
 * Some providers (including pinned Squall) answer frequency-range getters with
 * live I/O, so two snapshots may legitimately differ. A returned snapshot is
 * immutable. If any getter throws, the partial snapshot is discarded,
 * *out_info stays NULL, and AMS_MEL_PROVIDER_EXCEPTION is returned
 * (std::bad_alloc: AMS_MEL_INTERNAL_ERROR); the RF owner stays open. A size_t
 * provider value not representable as uint64_t is AMS_MEL_PROVIDER_FAILED.
 * out_info must be non-NULL and *out_info must be NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_get_mfa_info(
    const ams_mel_rf_data *data,
    ams_mel_rf_mfa_info **out_info,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Returns the snapshot record. No provider call is made. The record and every
 * span it references stay valid and unchanged until
 * ams_mel_rf_mfa_info_close, including after RF Close and provider unload. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_mfa_info_view(
    const ams_mel_rf_mfa_info *info,
    const ams_mel_rf_mfa_info_v1 **out_view,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Destroys the snapshot and sets *info to NULL. Idempotent for a NULL owner,
 * makes no provider call, and is independent of RF DataMEL lifetime. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_mfa_info_close(
    ams_mel_rf_mfa_info **info,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Logical Close. The owner is consumed: after Close returns, successfully or
 * not, *data is NULL. Close calls DataMEL::shutdown() exactly once, then
 * destroys the DataMEL, and only then unloads the provider DSO. Close on a
 * NULL owner returns AMS_MEL_OK and never calls shutdown again. Upstream makes
 * requests after shutdown undefined, so once Close starts no provider
 * operation is initiated through this owner; callers must externally
 * serialize every RF Data operation with Close.
 *
 * If shutdown() throws, Close returns AMS_MEL_PROVIDER_EXCEPTION with *data
 * NULL, does NOT retry shutdown, and PERMANENTLY retains the DataMEL and the
 * loaded provider DSO (allocation-free), because the provider graph has no
 * proven shutdown boundary. Process exit is the cleanup boundary. There is no
 * retryable RF Close. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_close(
    ams_mel_rf_data **data,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* ------------------------------------------------------------------------
 * Task 033D RF ProductRxEndpoint ComplexINT16 receive.
 *
 * DataMEL::createProductRxEndpoint(ComplexINT16, region_size_bytes, nullptr)
 * is submitted asynchronously. The claimed endpoint receives provider
 * data-ready callbacks; each accepted callback is copied immediately into an
 * immutable, fully owned event on a bounded DROP-INCOMING queue. Only
 * ComplexINT16 is supported. No RDMA, external/host buffer,
 * getRDMAMemoryRegionParams, other JobDataFormat, RF C2, or Job API is used.
 *
 * Parent-first lifetime: every create request and claimed endpoint is a
 * child of its ams_mel_rf_data. ams_mel_rf_data_close with live children
 * consumes the public owner and returns AMS_MEL_OK; DataMEL::shutdown() runs
 * exactly once, when the final child is released.
 *
 * Provider-code lifetime: pinned RF MEL has no unregister and no callback-
 * quiescence primitive, and setDataReadyCallback takes a non-const lvalue
 * reference that a provider may copy, move from, or keep a reference to.
 * Once setDataReadyCallback has been called (and returned, or threw with
 * unprovable registration state) the bridge PERMANENTLY retains the exact
 * registered std::function object, its callback state, and the provider DSO.
 * It does not retain the DataMEL, the ProductRxEndpoint, the public endpoint
 * owner, or any event. This is deliberate fail-safe retention, not a leak.
 * ------------------------------------------------------------------------ */

/* Owns one asynchronous createProductRxEndpoint completion until the created
 * endpoint is claimed or the request is closed. */
typedef struct ams_mel_rf_product_rx_request ams_mel_rf_product_rx_request;
/* Owns one claimed ProductRxEndpoint lifecycle. */
typedef struct ams_mel_rf_product_rx ams_mel_rf_product_rx;
/* Owns one immutable copied callback product. It retains no provider object,
 * provider memory, endpoint, or DataMEL, and stays readable after endpoint
 * Close, RF Data Close, DataMEL destruction, and provider unload. */
typedef struct ams_mel_rf_product_rx_event ams_mel_rf_product_rx_event;

/* data_format must be AMS_MEL_RF_JOB_DATA_FORMAT_COMPLEX_INT16; anything else
 * is AMS_MEL_INVALID_ARGUMENT before any provider call. region_size_bytes is
 * passed to the provider verbatim (it must fit size_t); the bridge assigns no
 * meaning to any value, including 0. queue_capacity and
 * max_samples_per_event must be nonzero. */
typedef struct ams_mel_rf_product_rx_config_v1 {
    ams_mel_rf_job_data_format_t data_format;
    uint64_t region_size_bytes;
    size_t queue_capacity;
    size_t max_samples_per_event;
} ams_mel_rf_product_rx_config_v1;

/* The facade's own ComplexINT16 value. It makes NO layout-compatibility claim
 * with rfmel::MELComplex<int16_t> (not trivially copyable); every sample is
 * copied element-wise as real = source.real(), imag = source.imag(). */
typedef struct ams_mel_rf_complex_i16_v1 {
    int16_t real;
    int16_t imag;
} ams_mel_rf_complex_i16_v1;

/* data may be NULL only when size is 0. size is an ELEMENT count. */
typedef struct ams_mel_rf_complex_i16_span_v1 {
    const ams_mel_rf_complex_i16_v1 *data;
    size_t size;
} ams_mel_rf_complex_i16_span_v1;

/* Borrowed Cartesian sample pairs; no native MELComplex layout claim. */
#define AMS_MEL_RF_MODULATION_WAVEFORM_BUFFER UINT32_C(6)
typedef struct ams_mel_rf_complex_i8_v1 {
    int8_t real;
    int8_t imag;
} ams_mel_rf_complex_i8_v1;
typedef struct ams_mel_rf_complex_i8_span_v1 {
    const ams_mel_rf_complex_i8_v1 *data;
    size_t size;
} ams_mel_rf_complex_i8_span_v1;

/* The selector accepts only COMPLEX_INT8/COMPLEX_INT16 and selects width,
 * not DataSampleFormat. Native format is always ComplexCartesian. Counts
 * are sample pairs, not bytes. Only the selected span is read. Empty active
 * spans produce non-null empty native vectors of the selected width.
 * Caller storage need only remain stable through the synchronous Add call.
 * Each definition in each Add receives fresh element-wise copied storage;
 * native copies of that definition share it, and may mutate it. Executable
 * sample/timing relationships remain application/provider responsibility. */
typedef struct ams_mel_rf_waveform_buffer_config_v1 {
    ams_mel_rf_job_data_format_t data_format;
    ams_mel_rf_complex_i8_span_v1 samples_i8;
    ams_mel_rf_complex_i16_span_v1 samples_i16;
} ams_mel_rf_waveform_buffer_config_v1;
typedef struct ams_mel_rf_modulation_config_v4 {
    ams_mel_rf_modulation_config_v3 modulation;
    ams_mel_rf_waveform_buffer_config_v1 waveform_buffer;
} ams_mel_rf_modulation_config_v4;
typedef struct ams_mel_rf_modulation_config_span_v4 {
    const ams_mel_rf_modulation_config_v4 *data;
    size_t size;
} ams_mel_rf_modulation_config_span_v4;
typedef struct ams_mel_rf_job_interval_config_v14 {
    ams_mel_rf_job_interval_config_v8 interval;
    uint32_t has_transmit_events;
    ams_mel_rf_tx_event_config_span_v3 transmit_events;
    uint32_t has_modulations;
    ams_mel_rf_modulation_config_span_v4 modulations;
} ams_mel_rf_job_interval_config_v14;
typedef struct ams_mel_rf_job_interval_config_span_v14 {
    const ams_mel_rf_job_interval_config_v14 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v14;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_intervals_v14(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v14 intervals,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Copied scalar descriptor only; no endpoint acquisition or memory ownership.
 * start_address is an opaque numeric address, never a host pointer. num_bytes
 * must fit native size_t. No extent/rate/repeat arithmetic is performed. */
#define AMS_MEL_RF_MODULATION_WAVEFORM_STREAM UINT32_C(7)
typedef uint32_t ams_mel_rf_stream_sample_format_t;
#define AMS_MEL_RF_STREAM_SAMPLE_REAL UINT32_C(0)
#define AMS_MEL_RF_STREAM_SAMPLE_COMPLEX_CARTESIAN UINT32_C(1)
#define AMS_MEL_RF_STREAM_SAMPLE_COMPLEX_POLAR UINT32_C(2)
typedef uint32_t ams_mel_rf_stream_item_format_t;
#define AMS_MEL_RF_STREAM_ITEM_FIXED_POINT_UNSIGNED UINT32_C(0)
#define AMS_MEL_RF_STREAM_ITEM_FIXED_POINT_SIGNED UINT32_C(1)
#define AMS_MEL_RF_STREAM_ITEM_VRT_UNSIGNED_FLOAT UINT32_C(2)
#define AMS_MEL_RF_STREAM_ITEM_VRT_SIGNED_FLOAT UINT32_C(3)
#define AMS_MEL_RF_STREAM_ITEM_FLOAT32 UINT32_C(4)
#define AMS_MEL_RF_STREAM_ITEM_FLOAT64 UINT32_C(5)
#define AMS_MEL_RF_STREAM_ITEM_FLOAT16 UINT32_C(6)
#define AMS_MEL_RF_STREAM_ITEM_FIXED_POINT_UNSIGNED_NON_NORMALIZED UINT32_C(7)
#define AMS_MEL_RF_STREAM_ITEM_FIXED_POINT_SIGNED_NON_NORMALIZED UINT32_C(8)
typedef uint32_t ams_mel_rf_stream_repeat_mode_t;
#define AMS_MEL_RF_STREAM_REPEAT_FROM_TOP UINT32_C(0)
#define AMS_MEL_RF_STREAM_CONTINUE_FROM_PREVIOUS UINT32_C(1)
typedef struct ams_mel_rf_waveform_stream_config_v1 {
    uint64_t endpoint_id;
    uint64_t start_address;
    uint64_t num_bytes;
    uint32_t sample_format;
    uint32_t item_format;
    uint32_t repeat_mode;
} ams_mel_rf_waveform_stream_config_v1;
typedef struct ams_mel_rf_modulation_config_v5 {
    ams_mel_rf_modulation_config_v4 modulation;
    ams_mel_rf_waveform_stream_config_v1 waveform_stream;
} ams_mel_rf_modulation_config_v5;
typedef struct ams_mel_rf_modulation_config_span_v5 {
    const ams_mel_rf_modulation_config_v5 *data;
    size_t size;
} ams_mel_rf_modulation_config_span_v5;
typedef struct ams_mel_rf_job_interval_config_v15 {
    ams_mel_rf_job_interval_config_v8 interval;
    uint32_t has_transmit_events;
    ams_mel_rf_tx_event_config_span_v3 transmit_events;
    uint32_t has_modulations;
    ams_mel_rf_modulation_config_span_v5 modulations;
} ams_mel_rf_job_interval_config_v15;
typedef struct ams_mel_rf_job_interval_config_span_v15 {
    const ams_mel_rf_job_interval_config_v15 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v15;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_intervals_v15(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v15 intervals,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Copied binary user context. Presence 0 ignores the entire span; 1 copies
 * even an empty span into std::any holding std::vector<uint8_t>; other flags
 * reject. No caller storage is retained. This bridge-selected concrete type
 * is not a universal MEL schema. Provider capability limits remain the
 * caller/provider's responsibility; Add performs no capability query. */
typedef struct ams_mel_rf_job_interval_config_v16 {
    ams_mel_rf_job_interval_config_v8 interval;
    uint32_t has_transmit_events;
    ams_mel_rf_tx_event_config_span_v3 transmit_events;
    uint32_t has_modulations;
    ams_mel_rf_modulation_config_span_v5 modulations;
    uint32_t has_user_context;
    ams_mel_u8_span_v1 user_context;
} ams_mel_rf_job_interval_config_v16;
typedef struct ams_mel_rf_job_interval_config_span_v16 {
    const ams_mel_rf_job_interval_config_v16 *data;
    size_t size;
} ams_mel_rf_job_interval_config_span_v16;
AMS_MEL_API ams_mel_status_t ams_mel_rf_job_add_intervals_v16(
    ams_mel_rf_job *job, ams_mel_rf_job_interval_config_span_v16 intervals,
    char *diagnostic, size_t diagnostic_capacity, size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* The fixed representable ProductRxMetadata subset, copied verbatim.
 * phase_coherence_with_prior is exactly 0 or 1. first_rx_event_start_s is
 * UTCTime::getIntegralSeconds().count() and first_rx_event_start_fs is
 * UTCTime::getFractionalFemtoseconds().count(); neither is converted or
 * normalized. rx_stream_ids is getRxStreamIDs() in provider order.
 *
 * Fail closed: a callback whose metadata has userDefinedData, any stabPoint,
 * any receiveEvent, or a present and NON-empty receiveEventAssociations is
 * rejected whole (malformed_or_unsupported) and never truncated. Absent or
 * present-but-empty associations are accepted and carry no data. */
typedef struct ams_mel_rf_product_rx_metadata_v1 {
    uint32_t mel_protocol_version_id;
    uint32_t va_definition_id;
    uint32_t va_instance_id;
    uint32_t job_details_id;
    uint32_t job_interval_id;
    uint32_t lf_type_id;
    uint32_t lf_instance_id;
    uint32_t phase_coherence_with_prior;
    int64_t first_rx_event_start_s;
    int64_t first_rx_event_start_fs;
    ams_mel_u32_span_v1 rx_stream_ids;
} ams_mel_rf_product_rx_metadata_v1;

/* One received product. data_format is always COMPLEX_INT16 in this version
 * and samples.size is the provider callback element count (not bytes). */
typedef struct ams_mel_rf_product_rx_event_v1 {
    uint64_t endpoint_id;
    ams_mel_rf_job_data_format_t data_format;
    ams_mel_rf_complex_i16_span_v1 samples;
    ams_mel_rf_product_rx_metadata_v1 metadata;
} ams_mel_rf_product_rx_event_v1;

/* Additive receive view. data_format selects exactly one span; the inactive
 * span and every empty span are {NULL, 0}. Counts are Cartesian pairs, not
 * bytes. All addresses borrow immutable event-owned storage until event_close.
 * No native MELComplex layout compatibility is assumed. */
typedef struct ams_mel_rf_product_rx_event_v2 {
    uint64_t endpoint_id;
    ams_mel_rf_job_data_format_t data_format;
    ams_mel_rf_complex_i8_span_v1 samples_i8;
    ams_mel_rf_complex_i16_span_v1 samples_i16;
    ams_mel_rf_product_rx_metadata_v1 metadata;
} ams_mel_rf_product_rx_event_v2;

/* Direct spans count signed scalar samples, not bytes or Cartesian pairs. */
typedef struct ams_mel_rf_direct_i8_span_v1 {
    const int8_t *data;
    size_t size;
} ams_mel_rf_direct_i8_span_v1;

typedef struct ams_mel_rf_direct_i16_span_v1 {
    const int16_t *data;
    size_t size;
} ams_mel_rf_direct_i16_span_v1;

/* data_format selects exactly one span. All inactive spans are NULL/0.
 * Empty events retain their format and have four NULL/0 spans. The immutable
 * record and payload borrow event-owned storage until event_close. */
typedef struct ams_mel_rf_product_rx_event_v3 {
    uint64_t endpoint_id;
    ams_mel_rf_job_data_format_t data_format;
    ams_mel_rf_direct_i8_span_v1 direct_samples_i8;
    ams_mel_rf_direct_i16_span_v1 direct_samples_i16;
    ams_mel_rf_complex_i8_span_v1 complex_samples_i8;
    ams_mel_rf_complex_i16_span_v1 complex_samples_i16;
    ams_mel_rf_product_rx_metadata_v1 metadata;
} ams_mel_rf_product_rx_event_v3;

/* Accepts exactly DirectINT8/DirectINT16/ComplexINT8/ComplexINT16 (0..3),
 * validating the exact provider-assigned format before registration. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_submit_product_rx_v3(
    ams_mel_rf_data *data, const ams_mel_rf_product_rx_config_v1 *config,
    ams_mel_rf_product_rx_request **out_request,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_event_view_v3(
    const ams_mel_rf_product_rx_event *event,
    const ams_mel_rf_product_rx_event_v3 **out_view,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Task 034F20 additive block. Packet objects have 512-byte native capacity,
 * but expose only the validated header-derived serialized length (32..512
 * bytes, a multiple of four), unchanged in packet/network byte order.
 * Descriptors and bytes borrow the immutable event owner until event_close.
 * For format 4 max_samples_per_event counts packet objects, not bytes or IQ. */
typedef struct ams_mel_rf_vita_small_packet_v1 {
    ams_mel_u8_span_v1 serialized_bytes;
} ams_mel_rf_vita_small_packet_v1;

typedef struct ams_mel_rf_vita_small_packet_span_v1 {
    const ams_mel_rf_vita_small_packet_v1 *data;
    size_t size;
} ams_mel_rf_vita_small_packet_span_v1;

typedef struct ams_mel_rf_product_rx_event_v4 {
    ams_mel_rf_product_rx_event_v3 event;
    ams_mel_rf_vita_small_packet_span_v1 vita_small_packets;
} ams_mel_rf_product_rx_event_v4;

/* Accepts exactly formats 0..4. The frozen v1/v2/v3 accepted sets remain
 * unchanged. Assigned format must equal requested before registration. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_submit_product_rx_v4(
    ams_mel_rf_data *data, const ams_mel_rf_product_rx_config_v1 *config,
    ams_mel_rf_product_rx_request **out_request,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Formats 0..3 reproduce v3 with an empty packet span. Format 4 has four
 * inactive integer spans and an ordered packet span, including empty events.
 * Older views reject VITA without changing the caller's output pointer. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_event_view_v4(
    const ams_mel_rf_product_rx_event *event,
    const ams_mel_rf_product_rx_event_v4 **out_view,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* End Task 034F20 additive block. */

/* Task 034F21 additive block. Medium storage capacity is 1024 bytes;
 * serialized length is validated independently (32..1024, multiple of four).
 * Format 5 counts packet objects. Bytes remain in packet/network order and
 * descriptors borrow immutable event-owned storage until event_close. */
typedef struct ams_mel_rf_vita_medium_packet_v1 {
    ams_mel_u8_span_v1 serialized_bytes;
} ams_mel_rf_vita_medium_packet_v1;

typedef struct ams_mel_rf_vita_medium_packet_span_v1 {
    const ams_mel_rf_vita_medium_packet_v1 *data;
    size_t size;
} ams_mel_rf_vita_medium_packet_span_v1;

typedef struct ams_mel_rf_product_rx_event_v5 {
    ams_mel_rf_product_rx_event_v4 event;
    ams_mel_rf_vita_medium_packet_span_v1 vita_medium_packets;
} ams_mel_rf_product_rx_event_v5;

/* Accepts exactly formats 0..5; all historical accepted domains are frozen. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_submit_product_rx_v5(
    ams_mel_rf_data *data, const ams_mel_rf_product_rx_config_v1 *config,
    ams_mel_rf_product_rx_request **out_request,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Formats 0..4 reproduce v4 with an empty Medium span. Format 5 has only
 * the Medium span active. Earlier views reject Medium without output writes. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_event_view_v5(
    const ams_mel_rf_product_rx_event *event,
    const ams_mel_rf_product_rx_event_v5 **out_view,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* End Task 034F21 additive block. */

/* Task 034F22 additive block. Large storage capacity is 8192 bytes;
 * serialized length is validated independently (32..8192, multiple of four).
 * Format 6 counts packet objects. Bytes remain in packet/network order and
 * descriptors borrow immutable event-owned storage until event_close. */
typedef struct ams_mel_rf_vita_large_packet_v1 {
    ams_mel_u8_span_v1 serialized_bytes;
} ams_mel_rf_vita_large_packet_v1;

typedef struct ams_mel_rf_vita_large_packet_span_v1 {
    const ams_mel_rf_vita_large_packet_v1 *data;
    size_t size;
} ams_mel_rf_vita_large_packet_span_v1;

typedef struct ams_mel_rf_product_rx_event_v6 {
    ams_mel_rf_product_rx_event_v5 event;
    ams_mel_rf_vita_large_packet_span_v1 vita_large_packets;
} ams_mel_rf_product_rx_event_v6;

/* Accepts exactly formats 0..6; all historical accepted domains are frozen. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_submit_product_rx_v6(
    ams_mel_rf_data *data, const ams_mel_rf_product_rx_config_v1 *config,
    ams_mel_rf_product_rx_request **out_request,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Formats 0..5 reproduce v5 with an empty Large span. Format 6 has only
 * the Large span active. Earlier views reject Large without output writes. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_event_view_v6(
    const ams_mel_rf_product_rx_event *event,
    const ams_mel_rf_product_rx_event_v6 **out_view,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* End Task 034F22 additive block. */

/* Task 034F23 additive block. ExtraLarge storage capacity is 32768 bytes;
 * serialized length is validated independently (32..32768, multiple of four).
 * Format 7 counts packet objects. Bytes remain in packet/network order and
 * descriptors borrow immutable event-owned storage until event_close. */
typedef struct ams_mel_rf_vita_extra_large_packet_v1 {
    ams_mel_u8_span_v1 serialized_bytes;
} ams_mel_rf_vita_extra_large_packet_v1;

typedef struct ams_mel_rf_vita_extra_large_packet_span_v1 {
    const ams_mel_rf_vita_extra_large_packet_v1 *data;
    size_t size;
} ams_mel_rf_vita_extra_large_packet_span_v1;

typedef struct ams_mel_rf_product_rx_event_v7 {
    ams_mel_rf_product_rx_event_v6 event;
    ams_mel_rf_vita_extra_large_packet_span_v1 vita_extra_large_packets;
} ams_mel_rf_product_rx_event_v7;

/* Accepts exactly formats 0..7; all historical accepted domains are frozen. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_submit_product_rx_v7(
    ams_mel_rf_data *data, const ams_mel_rf_product_rx_config_v1 *config,
    ams_mel_rf_product_rx_request **out_request,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Formats 0..6 reproduce v6 with an empty ExtraLarge span. Format 7 has only
 * the ExtraLarge span active. Earlier views reject ExtraLarge without output writes. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_event_view_v7(
    const ams_mel_rf_product_rx_event *event,
    const ams_mel_rf_product_rx_event_v7 **out_view,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* End Task 034F23 additive block. */

/* Task 034F24 additive block. IDs identify observed receive events by packet
 * index; duplicates and all uint32 values are preserved, not referent-validated.
 * present is 0 or 1. Absent and present-empty spans are NULL/0. Borrowed
 * immutable IDs and nested v7 storage live until the existing Event Close. */
typedef struct ams_mel_rf_receive_event_associations_v1 {
    uint32_t present;
    ams_mel_u32_span_v1 event_ids;
} ams_mel_rf_receive_event_associations_v1;

typedef struct ams_mel_rf_product_rx_event_v8 {
    ams_mel_rf_product_rx_event_v7 event;
    ams_mel_rf_receive_event_associations_v1 receive_event_associations;
} ams_mel_rf_product_rx_event_v8;

/* Opt-in association profile, formats 0..7 ONLY (not PDW format 8).
 * Present VITA associations must match packet count. Nonempty integer-format
 * associations reject. Historical submits retain their existing behavior. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_submit_product_rx_v8(
    ams_mel_rf_data *data, const ams_mel_rf_product_rx_config_v1 *config,
    ams_mel_rf_product_rx_request **out_request,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Supports historical events too. Historical views reject nonempty
 * associations without writing their output pointer. No allocation/provider call. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_event_view_v8(
    const ams_mel_rf_product_rx_event *event,
    const ams_mel_rf_product_rx_event_v8 **out_view,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* End Task 034F24 additive block. */

/* Task 034F25: executed-collection stabilization metadata, not Job commands.
 * Reuses the F2 pointing model and units. Order and duplicates are preserved.
 * Empty is NULL/0; nonempty points are immutable Event-owned values, borrowed
 * until Event Close. Only active payloads have meaning. Active UTC fractions
 * must be canonical [0, 10^15); unrepresentable metadata rejects atomically.
 * IEEE classification, infinities and signed zero survive; no NaN payload claim. */
typedef struct ams_mel_rf_product_rx_event_v9 {
    ams_mel_rf_product_rx_event_v8 event;
    ams_mel_rf_pointing_span_v1 stabilization_points;
} ams_mel_rf_product_rx_event_v9;

/* Opt-in stabilization AND v8 association profile; formats 0..7 only.
 * Submit-v1..v8 continue rejecting nonempty stabilization vectors. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_submit_product_rx_v9(
    ams_mel_rf_data *data, const ams_mel_rf_product_rx_config_v1 *config,
    ams_mel_rf_product_rx_request **out_request,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Also accepts historical events with empty stabilization vectors. Views
 * v1..v8 reject nonempty stabilization without output writes; v1..v7 retain
 * association restrictions. Allocation/provider/payload-copy free. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_event_view_v9(
    const ams_mel_rf_product_rx_event *event,
    const ams_mel_rf_product_rx_event_v9 **out_view,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* End Task 034F25 additive block. */

/* Same creation/ownership contract as frozen submit, but accepts ComplexINT8
 * and ComplexINT16 only. Assigned format must equal requested format before
 * registration. Frozen submit remains ComplexINT16-only. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_submit_product_rx_v2(
    ams_mel_rf_data *data,
    const ams_mel_rf_product_rx_config_v1 *config,
    ams_mel_rf_product_rx_request **out_request,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Works for both supported widths. Frozen event_view returns
 * AMS_MEL_INVALID_ARGUMENT on I8 without changing *out_view. Both views use
 * the existing event owner and event_close; no additional owner is created. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_event_view_v2(
    const ams_mel_rf_product_rx_event *event,
    const ams_mel_rf_product_rx_event_v2 **out_view,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* getEndpointID() and getAssignedDataFormat(), each read exactly once after
 * the create future succeeded. assigned_data_format is always COMPLEX_INT16. */
typedef struct ams_mel_rf_product_rx_info_v1 {
    uint64_t endpoint_id;
    ams_mel_rf_job_data_format_t assigned_data_format;
} ams_mel_rf_product_rx_info_v1;

/* Written only for AMS_MEL_OK (error_code AMS_MEL_ERROR_NONE) and
 * AMS_MEL_PROVIDER_FAILED (the mapped MEL ErrorCode for an ErrorOr error;
 * AMS_MEL_ERROR_NONE for any other provider failure). */
typedef struct ams_mel_rf_product_rx_request_result_v1 {
    ams_mel_error_code_t error_code;
} ams_mel_rf_product_rx_request_result_v1;

/* Saturating (UINT64_MAX) counters. Every provider callback increments
 * callbacks_received once and, unless queued, exactly one other counter. */
typedef struct ams_mel_rf_product_rx_counters_v1 {
    uint64_t callbacks_received;
    uint64_t products_queued;
    uint64_t products_dropped_queue_full;
    uint64_t malformed_or_unsupported;
    uint64_t allocation_failures;
    uint64_t callbacks_after_close;
} ams_mel_rf_product_rx_counters_v1;

/* Admits one child create operation, then calls
 * createProductRxEndpoint(ComplexINT16, region_size_bytes, nullptr) outside
 * every bridge lock; one worker thread is the only future.get() caller.
 * *out_request must be NULL. A synchronous provider exception is contained
 * (AMS_MEL_PROVIDER_EXCEPTION; std::bad_alloc: AMS_MEL_INTERNAL_ERROR) and an
 * invalid (future.valid() == false) future is AMS_MEL_PROVIDER_FAILED; then
 * no request is published. Externally serialize with the other operations on
 * the same ams_mel_rf_data. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_data_submit_product_rx(
    ams_mel_rf_data *data,
    const ams_mel_rf_product_rx_config_v1 *config,
    ams_mel_rf_product_rx_request **out_request,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Waits up to timeout_ms (0 polls; a timeout never cancels). The terminal
 * outcome is cached, and every later Wait returns the same status, result,
 * and diagnostic:
 *   AMS_MEL_OK                 created; assigned format validated
 *   AMS_MEL_PROVIDER_FAILED    ErrorOr error (diagnostic = its description),
 *                              unknown ErrorCode, null endpoint, or assigned
 *                              format != ComplexINT16
 *   AMS_MEL_PROVIDER_EXCEPTION future.get() or an endpoint getter threw
 *   AMS_MEL_INTERNAL_ERROR     bridge-owned completion failure
 *   AMS_MEL_TIMEOUT            still pending
 * out_result is untouched for TIMEOUT, PROVIDER_EXCEPTION and INTERNAL_ERROR.
 * Wait and Close on one request must not race. A request stays valid after
 * its ams_mel_rf_data is closed. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_request_wait(
    const ams_mel_rf_product_rx_request *request,
    uint32_t timeout_ms,
    ams_mel_rf_product_rx_request_result_v1 *out_result,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Uniquely claims the created endpoint without blocking: AMS_MEL_TIMEOUT if
 * pending; the cached failure status if creation failed. The first successful
 * claim registers the data-ready callback exactly once (all callback state
 * exists first, so a callback delivered synchronously during registration is
 * queued) and transfers the provider endpoint, its RF child claim, and the
 * cached endpoint ID and format into *out_endpoint. A later claim returns
 * AMS_MEL_PROVIDER_FAILED "RF ProductRx endpoint already claimed".
 *
 * If setDataReadyCallback throws, *out_endpoint stays NULL, the registration
 * is retained permanently (its state is unprovable), the provider endpoint is
 * destroyed, and the failure is cached; registration is never retried.
 * out_endpoint and out_info must be non-NULL and *out_endpoint NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_request_claim(
    ams_mel_rf_product_rx_request *request,
    ams_mel_rf_product_rx **out_endpoint,
    ams_mel_rf_product_rx_info_v1 *out_info,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Idempotent, nonblocking, and NOT cancellation; sets *request to NULL. An
 * endpoint that was created but never claimed is destroyed by the completion
 * worker (never the caller), without callback registration, and its RF child
 * claim is released. A pending future stays owned by its worker. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_request_close(
    ams_mel_rf_product_rx_request **request,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Moves the oldest queued event into *out_event (which must be NULL) and
 * returns AMS_MEL_OK. Empty and receiving: waits up to timeout_ms (0 polls),
 * then AMS_MEL_TIMEOUT. Closed: AMS_MEL_STREAM_STOPPED. At most one Receive
 * may run per endpoint; endpoint Close may race it and wakes it. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_receive(
    ams_mel_rf_product_rx *endpoint,
    uint32_t timeout_ms,
    ams_mel_rf_product_rx_event **out_event,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Consistent counter snapshot; may run concurrently with provider callbacks.
 * Externally serialize with ams_mel_rf_product_rx_close. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_get_counters(
    const ams_mel_rf_product_rx *endpoint,
    ams_mel_rf_product_rx_counters_v1 *out_counters,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Idempotent; sets *endpoint to NULL. Order: (1) logical Close: Closed,
 * queued events discarded, Receive woken; (2) wait until no bridge callback
 * body is executing (current in_flight == 0); (3) only then drop the
 * provider ProductRxEndpoint, outside every bridge lock; (4) release the RF
 * child claim. The drain precedes endpoint destruction because a callback
 * already admitted while Receiving may still be consuming callback-scoped
 * provider memory (samples, metadata) that the provider may own through the
 * ProductRxEndpoint. That drain is NOT provider callback quiescence and does
 * not relax the permanent callback-registration/DSO retention rule; a later
 * provider callback only counts callbacks_after_close and reads no payload.
 * If the released child was the last child of a closed ams_mel_rf_data, the
 * deferred DataMEL::shutdown() runs here (a throwing shutdown returns
 * AMS_MEL_PROVIDER_EXCEPTION and retains the complete DataMEL graph). */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_close(
    ams_mel_rf_product_rx **endpoint,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Returns the event record without any provider call. Every pointer stays
 * valid and unchanged until ams_mel_rf_product_rx_event_close. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_event_view(
    const ams_mel_rf_product_rx_event *event,
    const ams_mel_rf_product_rx_event_v1 **out_view,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Idempotent and provider-independent; sets *event to NULL. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_product_rx_event_close(
    ams_mel_rf_product_rx_event **event,
    char *diagnostic,
    size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Task 034E3: provider-independent, immutable element-group descriptor values.
 * Lookup keys and returned labels are distinct, validated UTF-8 without NUL.
 * Outer entries are ordered by unsigned UTF-8 lookup-key bytes (no locale or
 * normalization); nested pipes preserve std::map key traversal and endpoint
 * IDs ascend unsigned numerically. Aliased objects remain separate occurrences.
 * Empty spans are {NULL, 0}. All pointers borrow snapshot-owned storage. */
typedef struct ams_mel_rf_element_group_snapshot ams_mel_rf_element_group_snapshot;
typedef struct ams_mel_rf_element_group_snapshot_options_v1 {
    uint32_t include_data_pipes; /* exactly 0 or 1; options pointer required */
} ams_mel_rf_element_group_snapshot_options_v1;

typedef struct ams_mel_rf_data_pipe_info_v1 {
    ams_mel_string_view_v1 lookup_label;
    ams_mel_string_view_v1 label;
    ams_mel_u64_span_v1 associated_endpoint_ids;
} ams_mel_rf_data_pipe_info_v1;
typedef struct ams_mel_rf_data_pipe_info_span_v1 {
    const ams_mel_rf_data_pipe_info_v1 *data;
    size_t size;
} ams_mel_rf_data_pipe_info_span_v1;

typedef struct ams_mel_rf_element_group_descriptor_v1 {
    ams_mel_string_view_v1 lookup_label;
    ams_mel_string_view_v1 label;
    ams_mel_rf_element_group_mode_t mode;
    double max_rf_bandwidth_hz;
    double max_sample_rate_samples_per_second;
    double max_data_rate_bits_per_second;
    double max_duty_factor;
    ams_mel_rf_data_pipe_info_span_v1 data_pipes;
} ams_mel_rf_element_group_descriptor_v1;
typedef struct ams_mel_rf_element_group_descriptor_span_v1 {
    const ams_mel_rf_element_group_descriptor_v1 *data;
    size_t size;
} ams_mel_rf_element_group_descriptor_span_v1;
typedef struct ams_mel_rf_element_group_snapshot_v1 {
    uint32_t data_pipes_included;
    ams_mel_rf_element_group_descriptor_span_v1 descriptors;
} ams_mel_rf_element_group_snapshot_v1;

/* One explicit synchronous getElementGroups call, then mandatory getters once
 * per represented occurrence. No atomic multi-getter consistency is promised.
 * include_data_pipes=0 NEVER calls descriptor getDataPipes or any pipe method.
 * =1 copies all pipe keys/labels/endpoint IDs, or rejects the entire snapshot.
 * Inclusion is meaningful even when descriptors/pipes are empty; false means
 * not queried, not unsupported. No association/equality/VA-level pipe/Job calls.
 * Numeric values are forwarded without arithmetic, conversion or normalization:
 * Hz, samples/second, bits/second, dimensionless duty factor. Upstream states
 * 0 < duty factor <= 1; this descriptive API does not clamp/repair values.
 * Negative values, signed zero, infinity and NaN are preserved as values;
 * NaN payload bits are not promised. RX/TX data does not extend Job support.
 * Same-VA external serialization includes Close. No bridge mutex is held during
 * provider calls. An open VA works after public C2 Close. output must be nonnull
 * and initially NULL; invalid arguments make no provider call. Unknown mode,
 * null objects or malformed strings => PROVIDER_FAILED; bad_alloc =>
 * INTERNAL_ERROR; other exceptions => PROVIDER_EXCEPTION. No partial owner.
 * Snapshots retain no provider graph/DSO and survive actual provider unload. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_element_groups(
    const ams_mel_rf_virtual_aperture *va,
    const ams_mel_rf_element_group_snapshot_options_v1 *options,
    ams_mel_rf_element_group_snapshot **out_snapshot,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* No allocation/provider call. output must be nonnull and initially NULL;
 * invalid arguments leave it unchanged. View stays immutable until Close. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_element_group_snapshot_view(
    const ams_mel_rf_element_group_snapshot *snapshot,
    const ams_mel_rf_element_group_snapshot_v1 **out_view,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Consumes/nulls the owner; NULL-idempotent; no provider call. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_element_group_snapshot_close(
    ams_mel_rf_element_group_snapshot **snapshot,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

/* Task 034E5: VA-level connections, DISTINCT from optional E3 descriptor pipes.
 * Only copied strings/endpoints/records are owned; no provider pipe handle or
 * object identity escapes. Outer groups ascend lexicographic unsigned UTF-8
 * key bytes; inner pipes preserve std::map traversal; endpoints ascend uint64.
 * Keys and returned labels remain distinct. Aliases preserve every occurrence.
 * Empty spans/string views are {NULL,0}; all pointers borrow owner storage. */
typedef struct ams_mel_rf_va_data_pipe_connections_snapshot
    ams_mel_rf_va_data_pipe_connections_snapshot;
typedef struct ams_mel_rf_va_data_pipe_group_v1 {
    ams_mel_string_view_v1 element_group_lookup_label;
    ams_mel_rf_data_pipe_info_span_v1 data_pipes;
} ams_mel_rf_va_data_pipe_group_v1;
typedef struct ams_mel_rf_va_data_pipe_group_span_v1 {
    const ams_mel_rf_va_data_pipe_group_v1 *data;
    size_t size;
} ams_mel_rf_va_data_pipe_group_span_v1;
typedef struct ams_mel_rf_va_data_pipe_connections_snapshot_v1 {
    ams_mel_rf_va_data_pipe_group_span_v1 groups;
} ams_mel_rf_va_data_pipe_connections_snapshot_v1;

/* Exactly one VA::getDataPipes and each pipe getter once per occurrence.
 * Output must be initially NULL. Malformed UTF-8/NUL keys/labels or null pipes
 * reject the entire snapshot (PROVIDER_FAILED). No provider/claim/DSO retained;
 * View/Close allocate and call no provider, even after actual DSO unload. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_get_data_pipes(
    const ams_mel_rf_virtual_aperture *va,
    ams_mel_rf_va_data_pipe_connections_snapshot **out_snapshot,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_data_pipe_connections_snapshot_view(
    const ams_mel_rf_va_data_pipe_connections_snapshot *snapshot,
    const ams_mel_rf_va_data_pipe_connections_snapshot_v1 **out_view,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
AMS_MEL_API ams_mel_status_t ams_mel_rf_va_data_pipe_connections_snapshot_close(
    ams_mel_rf_va_data_pipe_connections_snapshot **snapshot,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Synchronous key-addressed commands: validate/copy inputs, obtain exactly one
 * fresh VA::getDataPipes value, select exact keys, invoke the exact mutation
 * once. Missing keys/null target => PROVIDER_FAILED, no mutation. No capability
 * auto-gate, cache, retry or readback. Boolean false/true is OK with accepted 0/1
 * and means ONLY the provider method returned false/true, not RDMA/Q-pairs,
 * connectivity, hardware routing or persistence across queries. Outputs remain
 * untouched on failure. bad_alloc => INTERNAL_ERROR; other exceptions =>
 * PROVIDER_EXCEPTION. Same-VA operations including Close externally serialized;
 * provider calls hold no bridge locks. Open VA remains usable after C2 Close. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_associate_data_pipe_endpoint(
    ams_mel_rf_virtual_aperture *va,
    ams_mel_string_view_v1 element_group_lookup_label,
    ams_mel_string_view_v1 data_pipe_lookup_label,
    uint64_t endpoint_id, uint32_t *out_accepted,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;
/* Input is converted to upstream std::set BEFORE the provider query: ordering
 * insignificant, duplicates collapse, empty set valid and forwarded once. */
AMS_MEL_API ams_mel_status_t ams_mel_rf_virtual_aperture_associate_data_pipe_endpoints(
    ams_mel_rf_virtual_aperture *va,
    ams_mel_string_view_v1 element_group_lookup_label,
    ams_mel_string_view_v1 data_pipe_lookup_label,
    ams_mel_u64_span_v1 endpoint_ids, uint32_t *out_accepted,
    char *diagnostic, size_t diagnostic_capacity,
    size_t *diagnostic_required) AMS_MEL_NOEXCEPT;

#ifdef __cplusplus
}
#endif

#endif /* AMS_MEL_ABI_H */
