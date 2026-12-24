#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>

#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(e) do { if (!(e)) { fprintf(stderr, "%d: %s\n", __LINE__, #e); exit(1); } } while (0)
#define DIAG NULL, 0, NULL
#define OK(e) CHECK((e) == AMS_MEL_OK)

static const ams_mel_ir_stacked_config_v1 config = {
    .channel_type = AMS_MEL_IR_CHANNEL_STACKED_IMAGE
};

struct Listener {
    ams_mel_ir_stacked *owner;
    ams_mel_ir_channel *view;
    ams_mel_ir_buffer *buffer;
};

/* The public handles cannot be consumed after uncertain hand-back. Keep their
 * addresses reachable through process exit, as an application must do on this
 * path; the leak checker can still inspect every other allocation. */
static volatile struct Listener retained_listener;

static ams_mel_ir_buffer *register_buffer(ams_mel_session *session,
                                        ams_mel_ir_channel *view, uint32_t stack_id)
{
    ams_mel_ir_buffer *buffer = NULL;
    ams_mel_ir_return_t result;
    OK(ams_mel_ir_buffer_open(session, 32, stack_id, &buffer, &result, DIAG));
    OK(ams_mel_ir_channel_register_buffer(view, buffer, &result, DIAG));
    return buffer;
}

static struct Listener attach(ams_mel_session *session, size_t depth, uint32_t stack_id)
{
    struct Listener listener = {0};
    OK(ams_mel_ir_stacked_open_listener(session, &config, depth, &listener.owner, DIAG));
    CHECK(ams_mel_ir_stacked_enable(listener.owner, DIAG) == AMS_MEL_PROVIDER_FAILED);
    OK(ams_mel_ir_channel_from_stacked(listener.owner, &listener.view, DIAG));
    listener.buffer = register_buffer(session, listener.view, stack_id);
    return listener;
}

static void unregister_buffer(ams_mel_ir_channel *view, ams_mel_ir_buffer **buffer,
                              unsigned char expected)
{
    ams_mel_ir_return_t result;
    unsigned char synthetic;
    OK(ams_mel_ir_channel_unregister_buffer(view, *buffer, &result, DIAG));
    OK(ams_mel_ir_buffer_read_storage(*buffer, 0, &synthetic, 1, DIAG));
    CHECK(synthetic == expected);
    OK(ams_mel_ir_buffer_close(buffer, DIAG));
    CHECK(!*buffer);
}

static void detach(struct Listener *listener)
{
    ams_mel_ir_return_t result;
    CHECK(ams_mel_ir_stacked_close(&listener->owner, DIAG) == AMS_MEL_PROVIDER_FAILED);
    OK(ams_mel_ir_channel_disable(listener->view, &result, DIAG));
    unregister_buffer(listener->view, &listener->buffer, 0xa5);
    OK(ams_mel_ir_channel_close(&listener->view, DIAG));
    OK(ams_mel_ir_stacked_close(&listener->owner, DIAG));
}

static void observe_detach(ams_mel_session *session)
{
    struct Listener listener = attach(session, 1, 40);
    ams_mel_ir_return_t result;
    ams_mel_ir_detach_result_v1 observed;
    ams_mel_ir_detach_observation *ticket = NULL;
    OK(ams_mel_ir_stacked_enable(listener.owner, DIAG));
    OK(ams_mel_ir_stacked_close_with_result_v1(&listener.owner, &observed, &ticket));
    CHECK(listener.owner && !ticket && observed.owner_disposition == AMS_MEL_IR_DETACH_OWNER_REJECTED);
    CHECK(observed.detach_state == AMS_MEL_IR_DETACH_NO_ATTEMPT &&
          observed.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED);
    OK(ams_mel_ir_channel_disable(listener.view, &result, DIAG));
    unregister_buffer(listener.view, &listener.buffer, 0xa5);
    OK(ams_mel_ir_channel_close(&listener.view, DIAG));
    OK(ams_mel_ir_stacked_close_with_result_v1(&listener.owner, &observed, &ticket));
    CHECK(!listener.owner && !ticket && observed.owner_disposition == AMS_MEL_IR_DETACH_OWNER_CONSUMED);
    CHECK(observed.detach_state == AMS_MEL_IR_DETACH_RETURNED && observed.provider_return == 0U &&
          observed.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED && !observed.disable_failed);
}

static void check_zero_capacity(ams_mel_session *session, ams_mel_ir_stacked **owner)
{
    const char expected[] = "invalid Stacked configuration";
    char message[sizeof expected + 1];
    size_t required = 999;
    ams_mel_ir_stacked *saved = *owner;
    memset(message, 'X', sizeof message);
    CHECK(ams_mel_ir_stacked_open_listener(session, &config, 0, owner, message,
          sizeof expected, &required) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(*owner == saved && required == sizeof expected && strcmp(message, expected) == 0);
    CHECK(message[sizeof expected] == 'X');
    required = 999;
    CHECK(ams_mel_ir_stacked_open_listener(session, &config, 0, owner, NULL, 0,
          &required) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(*owner == saved && required == sizeof expected);
    memset(message, 'X', sizeof message);
    CHECK(ams_mel_ir_stacked_open_listener(session, &config, 0, owner, message, 5,
          &required) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(*owner == saved && required == sizeof expected && strcmp(message, "inva") == 0);
    CHECK(message[5] == 'X');
}

static void check_header(ams_mel_ir_stack_header **header, uint32_t id);

static void receive_fifo_and_close(ams_mel_session **session)
{
    struct Listener first = attach(*session, 2, 40);
    ams_mel_ir_buffer *second = register_buffer(*session, first.view, 7);
    ams_mel_ir_buffer *overflow = register_buffer(*session, first.view, 90);
    struct Listener other = attach(*session, 2, 21);
    ams_mel_ir_stack_header *a = NULL, *b = NULL, *isolated = NULL, *empty = NULL;
    ams_mel_ir_return_t result;
    OK(ams_mel_ir_stacked_enable(first.owner, DIAG));
    OK(ams_mel_ir_stacked_enable(other.owner, DIAG));
    OK(ams_mel_ir_channel_disable(first.view, &result, DIAG));
    CHECK(ams_mel_ir_stacked_close(&first.owner, DIAG) == AMS_MEL_PROVIDER_FAILED);
    unregister_buffer(first.view, &second, 0xa6);
    unregister_buffer(first.view, &overflow, 0xa7);
    CHECK(ams_mel_ir_stacked_close(&first.owner, DIAG) == AMS_MEL_PROVIDER_FAILED);
    unregister_buffer(first.view, &first.buffer, 0xa5);
    OK(ams_mel_ir_stacked_receive_header(first.owner, 0, &a, DIAG));
    OK(ams_mel_ir_stacked_receive_header(other.owner, 0, &isolated, DIAG));
    OK(ams_mel_ir_stacked_receive_header(first.owner, 0, &b, DIAG));
    CHECK(ams_mel_ir_stacked_receive_header(first.owner, 0, &empty, DIAG) == AMS_MEL_STREAM_STOPPED && !empty);
    CHECK(ams_mel_ir_stacked_receive_header(other.owner, 0, &empty, DIAG) == AMS_MEL_TIMEOUT && !empty);
    OK(ams_mel_ir_channel_close(&first.view, DIAG));
    OK(ams_mel_ir_stacked_close(&first.owner, DIAG));
    detach(&other);
    OK(ams_mel_session_close(session, DIAG));
    OK(ams_mel_shutdown(1000, DIAG));
    check_header(&a, 40);
    check_header(&b, 7);
    check_header(&isolated, 21);
}

static void check_header(ams_mel_ir_stack_header **header, uint32_t id)
{
    const uint8_t capability[16] = {0x80, 0x7f};
    const uint8_t activity[16] = {0, 0xff};
    ams_mel_ir_stack_header_v1 fields;
    OK(ams_mel_ir_stack_header_view(*header, &fields));
    CHECK(fields.stack_id == id && fields.packed_pixels_size == UINT32_C(0xfedcba98));
    CHECK(fields.width == 65535 && fields.height == 32768);
    CHECK(fields.dead_pixel_mask == UINT32_C(0x80000001));
    CHECK(fields.platform_id == 65244 && fields.stack_depth == 43981);
    CHECK(fields.txa_fom == 9 && fields.bit_depth == 24 && fields.pixel_depth == 17);
    CHECK(memcmp(fields.capability_id.uuid, capability, sizeof capability) == 0);
    CHECK(memcmp(fields.activity_id.uuid, activity, sizeof activity) == 0);
    CHECK(fields.capability_id.descriptive_label.size == 6);
    CHECK(memcmp(fields.capability_id.descriptive_label.data, "cap-\xce\xbc", 6) == 0);
    CHECK(fields.activity_id.descriptive_label.size == 0);
    OK(ams_mel_ir_stack_header_close(header));
    OK(ams_mel_ir_stack_header_close(header));
    CHECK(*header == NULL);
}

static ams_mel_ir_stacked *hook_owner;
static ams_mel_ir_stacked_release_observer *hook_observer;
static int dispose_in_hook;
static unsigned hook_calls;

static void check_release(ams_mel_ir_stacked_release_observer *observer, uint32_t reason,
                          uint32_t attempted, uint32_t kind, uint32_t present,
                          uint32_t code, uint64_t expected_loss)
{
    ams_mel_ir_stacked_release_event_v1 event;
    uint64_t lost = UINT64_MAX;
    OK(ams_mel_ir_stacked_release_observer_poll_v1(observer, &event, &lost));
    CHECK(event.reason == reason && event.attempted == attempted && lost == expected_loss);
    CHECK(event.result.release_kind == kind && event.result.has_provider_return == present);
    CHECK(event.result.provider_return == code && event.result.image_cleanup == AMS_MEL_IR_RELEASE_CLEANUP_NOT_OBSERVED);
}

static void check_observer_empty(ams_mel_ir_stacked_release_observer *observer, uint64_t expected_loss)
{
    ams_mel_ir_stacked_release_event_v1 event = {.reason = UINT32_MAX};
    uint64_t lost = UINT64_MAX;
    CHECK(ams_mel_ir_stacked_release_observer_poll_v1(observer, &event, &lost) == AMS_MEL_TIMEOUT);
    CHECK(event.reason == UINT32_MAX && lost == expected_loss);
}

static void during_release(void)
{
    ams_mel_ir_stack_header *header = NULL;
    CHECK(ams_mel_ir_stacked_receive_header(hook_owner, 0, &header, DIAG) == AMS_MEL_STREAM_STOPPED);
    CHECK(!header); /* An early queued header would be readable, even during Enable. */
    check_release(hook_observer, AMS_MEL_IR_STACKED_RELEASE_NULL_BUFFER, 0,
                  AMS_MEL_IR_RELEASE_NO_OPERATION, 0, 0, 0);
    check_observer_empty(hook_observer, 0); /* Even after nested callbacks returned Fail. */
    if (dispose_in_hook) {
        OK(ams_mel_ir_stacked_release_observer_close_v1(&hook_observer));
        CHECK(!hook_observer);
    }
    ++hook_calls;
}

static unsigned count_event(const char *path, const char *event)
{
    FILE *log = fopen(path, "r");
    CHECK(log);
    char line[160];
    unsigned count = 0;
    while (fgets(line, sizeof line, log)) {
        line[strcspn(line, "\n")] = '\0';
        if (!strcmp(event, line)) ++count;
    }
    CHECK(!ferror(log) && fclose(log) == 0);
    return count;
}

static void observe_release_paths(const char *scenario)
{
    const int overflow = !strcmp(scenario, "overflow"), saturated = !strcmp(scenario, "saturated");
    const int malformed = !strcmp(scenario, "malformed"), inactive = !strcmp(scenario, "inactive");
    const int mismatched = !strcmp(scenario, "mismatched"), unsafe = !strcmp(scenario, "unsafe");
    const int max = !strcmp(scenario, "max"), refused = !strcmp(scenario, "refusal");
    const int throws = !strcmp(scenario, "throw"), deferred = !strcmp(scenario, "deferred");
    const int wrap = !strcmp(scenario, "wrap");
    const int poisoned = max || refused || throws || deferred || unsafe;
    dispose_in_hook = !strcmp(scenario, "dispose");
    char path[] = "/tmp/ams-mel-stack-release.XXXXXX";
    int fd = mkstemp(path);
    CHECK(fd >= 0 && close(fd) == 0 && setenv("AMS_MEL_TEST_LIFETIME_LOG", path, 1) == 0);
    ams_mel_session *session = NULL;
    char instance[80];
    CHECK(snprintf(instance, sizeof instance, "stack-listener:observe-%s", scenario) > 0);
    OK(ams_mel_session_open(AMS_MEL_TEST_MOCK_PROVIDER, instance, "", &session, DIAG));
    ams_mel_ir_stacked *control = NULL;
    OK(ams_mel_ir_stacked_open(session, &config, &control, DIAG));
    char diagnostic[100];
    size_t required = 0;
    CHECK(ams_mel_ir_stacked_release_observer_open_v1(control, 1, &hook_observer, diagnostic,
          sizeof diagnostic, &required) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(!hook_observer && !strcmp(diagnostic, "Stacked release observation requires a stack listener"));
    CHECK(required == strlen(diagnostic) + 1U);
    OK(ams_mel_ir_stacked_close(&control, DIAG));

    struct Listener listener = attach(session, 1, UINT32_MAX);
    hook_owner = listener.owner;
    const size_t capacity = saturated ? 1U : wrap ? 72U : 8U;
    CHECK(ams_mel_ir_stacked_release_observer_open_v1(listener.owner, 0, &hook_observer, DIAG) == AMS_MEL_INVALID_ARGUMENT);
    OK(ams_mel_ir_stacked_release_observer_open_v1(listener.owner, capacity, &hook_observer, DIAG));
    ams_mel_ir_stacked_release_observer *duplicate = NULL;
    CHECK(ams_mel_ir_stacked_release_observer_open_v1(listener.owner, 1, &duplicate, DIAG) == AMS_MEL_INVALID_ARGUMENT && !duplicate);
    check_observer_empty(hook_observer, 0);

    const int hook = overflow || deferred || dispose_in_hook;
    if (hook) {
        void *pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_LOCAL);
        CHECK(pin);
        void (*install)(unsigned, void (*)(void));
        *(void **)(&install) = dlsym(pin, "mock_stacked_reentry");
        CHECK(install);
        install(3, during_release);
        CHECK(dlclose(pin) == 0);
    }
    CHECK(ams_mel_ir_stacked_enable(listener.owner, DIAG) == (poisoned && !unsafe ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
    CHECK(hook_calls == (unsigned)hook);
    if (dispose_in_hook) {
        CHECK(!hook_observer);
        OK(ams_mel_ir_stacked_release_observer_open_v1(listener.owner, 1, &hook_observer, DIAG));
    }

    ams_mel_ir_stack_header *header = NULL;
    if (poisoned && !unsafe) {
        CHECK(ams_mel_ir_stacked_receive_header(listener.owner, 0, &header, DIAG) == AMS_MEL_PROVIDER_FAILED);
    } else if (unsafe || malformed || mismatched) {
        CHECK(ams_mel_ir_stacked_receive_header(listener.owner, 0, &header, DIAG) == AMS_MEL_TIMEOUT);
    } else {
        OK(ams_mel_ir_stacked_receive_header(listener.owner, 0, &header, DIAG));
        ams_mel_ir_stack_header_v1 value;
        OK(ams_mel_ir_stack_header_view(header, &value));
        CHECK(value.stack_id == (wrap ? UINT32_MAX : 57U));
        OK(ams_mel_ir_stack_header_close(&header));
        CHECK(ams_mel_ir_stacked_receive_header(listener.owner, 0, &header, DIAG) == AMS_MEL_TIMEOUT);
    }

    ams_mel_ir_return_t returned;
    if (!poisoned || unsafe) {
        OK(ams_mel_ir_channel_disable(listener.view, &returned, DIAG));
        OK(ams_mel_ir_channel_unregister_buffer(listener.view, listener.buffer, &returned, DIAG));
    }
    if (!poisoned) OK(ams_mel_ir_buffer_close(&listener.buffer, DIAG));
    OK(ams_mel_ir_channel_close(&listener.view, DIAG));
    ams_mel_ir_detach_result_v1 detach_result;
    ams_mel_ir_detach_observation *ticket = NULL;
    OK(ams_mel_ir_stacked_close_with_result_v1(&listener.owner, &detach_result, &ticket));
    CHECK(!ticket);
    if (poisoned) {
        CHECK(listener.owner && detach_result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_REJECTED);
        CHECK(detach_result.detach_state == AMS_MEL_IR_DETACH_NO_ATTEMPT);
        CHECK(ams_mel_ir_buffer_close(&listener.buffer, DIAG) == AMS_MEL_PROVIDER_FAILED);
    } else {
        CHECK(!listener.owner && detach_result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_CONSUMED);
        CHECK(detach_result.detach_state == AMS_MEL_IR_DETACH_RETURNED && detach_result.provider_return == 0);
    }
    OK(ams_mel_session_close(&session, DIAG));
    CHECK(ams_mel_shutdown(poisoned ? 0U : 1000U, DIAG) == (poisoned ? AMS_MEL_TIMEOUT : AMS_MEL_OK));
    CHECK(count_event(path, "stack_observed_first_release") == (unsafe || wrap ? 0U : inactive ? 2U : 1U));
    CHECK(count_event(path, "stack_observed_second_release") == (unsigned)(overflow || deferred || saturated));
    CHECK(count_event(path, "channel_detached") == (poisoned ? 1U : 2U));
    CHECK(count_event(path, "control_destroyed") == (poisoned ? 0U : 1U));
    CHECK(unlink(path) == 0);

    const uint64_t loss = saturated ? 2U : 0U;
    if (!hook && !unsafe)
        check_release(hook_observer, AMS_MEL_IR_STACKED_RELEASE_NULL_BUFFER, 0,
                      AMS_MEL_IR_RELEASE_NO_OPERATION, 0, 0, loss);
    if (deferred) {
        check_release(hook_observer, AMS_MEL_IR_STACKED_RELEASE_DEFERRED, 1, AMS_MEL_IR_RELEASE_REFUSED, 1, UINT32_MAX, 0);
        check_release(hook_observer, AMS_MEL_IR_STACKED_RELEASE_HEADER_NOT_PUBLISHED, 1, AMS_MEL_IR_RELEASE_SUCCEEDED, 1, 0, 0);
        check_release(hook_observer, AMS_MEL_IR_STACKED_RELEASE_DEFERRED, 0, AMS_MEL_IR_RELEASE_UNCERTAIN, 0, 0, 0);
    } else if (unsafe) {
        check_release(hook_observer, AMS_MEL_IR_STACKED_RELEASE_UNSAFE_ADMISSION, 0, AMS_MEL_IR_RELEASE_UNCERTAIN, 0, 0, 0);
    } else if (max || refused || throws) {
        check_release(hook_observer, AMS_MEL_IR_STACKED_RELEASE_HEADER_NOT_PUBLISHED, 1,
                      throws ? AMS_MEL_IR_RELEASE_EXCEPTION : AMS_MEL_IR_RELEASE_REFUSED,
                      !throws, max ? UINT32_MAX : refused ? 0x80000002U : 0U, 0);
    } else if (!saturated && !dispose_in_hook) {
        if (wrap)
            for (unsigned i = 0; i < 70; ++i)
                check_release(hook_observer, AMS_MEL_IR_STACKED_RELEASE_DEFERRED, 1, AMS_MEL_IR_RELEASE_SUCCEEDED, 1, 0, 0);
        check_release(hook_observer, malformed ? AMS_MEL_IR_STACKED_RELEASE_HEADER_COPY_REJECTED :
                      mismatched ? AMS_MEL_IR_STACKED_RELEASE_INACTIVE_OR_MISMATCHED : AMS_MEL_IR_STACKED_RELEASE_HEADER_ACCEPTED,
                      1, AMS_MEL_IR_RELEASE_SUCCEEDED, 1, 0, 0);
        if (overflow || inactive)
            check_release(hook_observer, overflow ? AMS_MEL_IR_STACKED_RELEASE_HEADER_QUEUE_FULL : AMS_MEL_IR_STACKED_RELEASE_INACTIVE_OR_MISMATCHED,
                          1, AMS_MEL_IR_RELEASE_SUCCEEDED, 1, 0, 0);
    }
    check_observer_empty(hook_observer, loss);
    OK(ams_mel_ir_stacked_release_observer_close_v1(&hook_observer));
    OK(ams_mel_ir_stacked_release_observer_close_v1(&hook_observer));
    if (poisoned) retained_listener = listener;
}

static void drive_interop_batch(ams_mel_ir_channel *view)
{
    ams_mel_ir_return_request *request = NULL;
    ams_mel_ir_return_result_v1 result;
    OK(ams_mel_ir_channel_send_keepalive(view, &request, DIAG));
    OK(ams_mel_ir_return_request_wait(request, 1000, &result, DIAG));
    CHECK(result.value == AMS_MEL_IR_RETURN_SUCCESS);
    OK(ams_mel_ir_return_request_close(&request, DIAG));
}

static void check_image_isolation(ams_mel_session *session, ams_mel_ir_stacked *stack)
{
    const ams_mel_ir_stream_config_v1 image_config = {
        .channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE,
        .buffer_count = 3, .buffer_size = 64, .queue_capacity = 3
    };
    ams_mel_ir_stream *image = NULL;
    ams_mel_ir_stack_header *header = NULL;
    uint8_t pixels[64];
    ams_mel_ir_frame_v1 frame = {.pixels = pixels, .pixel_capacity = sizeof pixels};
    CHECK(ams_mel_ir_stacked_receive_header(stack, 0, &header, DIAG) == AMS_MEL_TIMEOUT && !header);
    OK(ams_mel_ir_stream_open(session, &image_config, &image, DIAG));
    OK(ams_mel_ir_stream_start(image, DIAG));
    for (uint32_t id = 1U; id <= 3U; ++id) {
        OK(ams_mel_ir_stream_receive(image, 1000, &frame, DIAG));
        CHECK(frame.frame_id == id && frame.pixel_required == 12U);
    }
    OK(ams_mel_ir_stream_close(&image, DIAG));
    CHECK(ams_mel_ir_stacked_receive_header(stack, 0, &header, DIAG) == AMS_MEL_TIMEOUT && !header);
}

static void check_interop_queue(const char *scenario)
{
    const int refused = !strcmp(scenario, "refusal"), throws = !strcmp(scenario, "throw");
    const int failed = refused || throws;
    const unsigned depth = !strcmp(scenario, "one") ? 1U : 2U;
    char path[] = "/tmp/ams-mel-stack-interop.XXXXXX";
    const int fd = mkstemp(path);
    CHECK(fd >= 0 && close(fd) == 0 && setenv("AMS_MEL_TEST_LIFETIME_LOG", path, 1) == 0);
    ams_mel_session *session = NULL;
    OK(ams_mel_session_open(AMS_MEL_TEST_MOCK_PROVIDER, refused ? "stack-listener:interop-refusal" :
                            throws ? "stack-listener:interop-throw" : "stack-listener:interop",
                            "", &session, DIAG));
    struct Listener listener = attach(session, depth, 40);
    ams_mel_ir_buffer *second = register_buffer(session, listener.view, 7);
    ams_mel_ir_buffer *third = register_buffer(session, listener.view, 90);
    ams_mel_ir_stacked_release_observer *observer = NULL;
    OK(ams_mel_ir_stacked_release_observer_open_v1(listener.owner, 16, &observer, DIAG));
    if (failed) {
        CHECK(ams_mel_ir_stacked_enable(listener.owner, DIAG) == AMS_MEL_PROVIDER_FAILED);
        for (unsigned i = 0; i < depth; ++i)
            check_release(observer, AMS_MEL_IR_STACKED_RELEASE_HEADER_ACCEPTED, 1,
                          AMS_MEL_IR_RELEASE_SUCCEEDED, 1, 0, 0);
        check_release(observer, AMS_MEL_IR_STACKED_RELEASE_HEADER_QUEUE_FULL, 1,
                      throws ? AMS_MEL_IR_RELEASE_EXCEPTION : AMS_MEL_IR_RELEASE_REFUSED,
                      !throws, refused ? UINT32_MAX : 0U, 0);
        check_observer_empty(observer, 0);
        ams_mel_ir_stack_header *header = NULL;
        CHECK(ams_mel_ir_stacked_receive_header(listener.owner, 0, &header, DIAG) ==
              AMS_MEL_PROVIDER_FAILED && !header);
        ams_mel_ir_return_t code;
        CHECK(ams_mel_ir_channel_unregister_buffer(listener.view, third, &code, DIAG) == AMS_MEL_PROVIDER_FAILED);
        CHECK(ams_mel_ir_stacked_close(&listener.owner, DIAG) == AMS_MEL_PROVIDER_FAILED);
        OK(ams_mel_ir_channel_close(&listener.view, DIAG));
        OK(ams_mel_session_close(&session, DIAG));
        CHECK(ams_mel_shutdown(0, DIAG) == AMS_MEL_TIMEOUT);
        // The bridge deliberately retains uncertain checkouts and registrations.
        static ams_mel_ir_buffer *volatile retained_buffers[2];
        retained_buffers[0] = second;
        retained_buffers[1] = third;
        CHECK(retained_buffers[0] && retained_buffers[1]);
        retained_listener = listener;
    } else {
        ams_mel_ir_stack_header *saved[6] = {0};
        ams_mel_ir_stack_header *empty = NULL;
        OK(ams_mel_ir_stacked_enable(listener.owner, DIAG));
        for (unsigned batch = 0; batch < 3U; ++batch) {
            if (batch) drive_interop_batch(listener.view);
            if (batch == 2U) {
                // Leave the FIFO saturated for shutdown, then drain after Disable.
                ams_mel_ir_return_t code;
                OK(ams_mel_ir_channel_disable(listener.view, &code, DIAG));
            }
            for (unsigned i = 0; i < depth; ++i)
                OK(ams_mel_ir_stacked_receive_header(listener.owner, 0, &saved[batch * depth + i], DIAG));
            CHECK(ams_mel_ir_stacked_receive_header(listener.owner, 0, &empty, DIAG) ==
                  (batch == 2U ? AMS_MEL_STREAM_STOPPED : AMS_MEL_TIMEOUT) && !empty);
            if (batch == 0U) check_image_isolation(session, listener.owner);
        }
        ams_mel_ir_return_t code;
        OK(ams_mel_ir_channel_unregister_buffer(listener.view, listener.buffer, &code, DIAG));
        OK(ams_mel_ir_channel_unregister_buffer(listener.view, second, &code, DIAG));
        OK(ams_mel_ir_channel_unregister_buffer(listener.view, third, &code, DIAG));
        OK(ams_mel_ir_buffer_close(&listener.buffer, DIAG));
        OK(ams_mel_ir_buffer_close(&second, DIAG));
        OK(ams_mel_ir_buffer_close(&third, DIAG));
        OK(ams_mel_ir_channel_close(&listener.view, DIAG));
        OK(ams_mel_ir_stacked_close(&listener.owner, DIAG));
        OK(ams_mel_session_close(&session, DIAG));
        OK(ams_mel_shutdown(1000, DIAG));
        for (unsigned batch = 0; batch < 3U; ++batch) {
            for (unsigned i = 0; i < 3U; ++i) {
                if (i < depth) check_header(&saved[batch * depth + i], 3U * batch + i + 1U);
                check_release(observer, i < depth ? AMS_MEL_IR_STACKED_RELEASE_HEADER_ACCEPTED :
                              AMS_MEL_IR_STACKED_RELEASE_HEADER_QUEUE_FULL, 1,
                              AMS_MEL_IR_RELEASE_SUCCEEDED, 1, 0, 0);
            }
        }
        check_release(observer, AMS_MEL_IR_STACKED_RELEASE_INACTIVE_OR_MISMATCHED, 1,
                      AMS_MEL_IR_RELEASE_SUCCEEDED, 1, 0, 0);
        check_observer_empty(observer, 0);
    }
    OK(ams_mel_ir_stacked_release_observer_close_v1(&observer));
    CHECK(count_event(path, "stack_interop_release_attempt") == (failed ? 3U : 10U));
    CHECK(count_event(path, "stack_interop_callback_fail") == 1U);
    CHECK(unlink(path) == 0);
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    static const char interop[] = "interop-";
    if (!strncmp(argv[1], interop, sizeof interop - 1U)) {
        check_interop_queue(argv[1] + sizeof interop - 1U);
        return 0;
    }
    static const char observe[] = "stack-listener:observe-";
    if (!strncmp(argv[1], observe, sizeof observe - 1U)) {
        observe_release_paths(argv[1] + sizeof observe - 1U);
        return 0;
    }
    ams_mel_session *session = NULL;
    ams_mel_ir_stacked *ordinary = NULL;
    ams_mel_ir_stack_header *first_header = NULL, *other_header = NULL;
    OK(ams_mel_session_open(AMS_MEL_TEST_MOCK_PROVIDER, argv[1], "", &session, DIAG));
    if (!strcmp(argv[1], "stack-listener:detach-result")) {
        observe_detach(session);
        OK(ams_mel_session_close(&session, DIAG));
        OK(ams_mel_shutdown(1000, DIAG));
        return 0;
    }
    check_zero_capacity(session, &ordinary);
    CHECK(ams_mel_ir_stacked_open_listener(session, &config, 65, &ordinary, DIAG) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(!ordinary);
    OK(ams_mel_ir_stacked_open(session, &config, &ordinary, DIAG));
    check_zero_capacity(session, &ordinary);
    CHECK(ams_mel_ir_stacked_receive_header(ordinary, 0, &first_header, DIAG) == AMS_MEL_INVALID_ARGUMENT);
    OK(ams_mel_ir_stacked_close(&ordinary, DIAG));
    if (strstr(argv[1], ":fifo")) {
        receive_fifo_and_close(&session);
        return 0;
    } else if (strcmp(argv[1], "stack-listener-refused") == 0) {
        CHECK(ams_mel_ir_stacked_open_listener(session, &config, 1, &ordinary, DIAG) == AMS_MEL_FACTORY_FAILED);
        CHECK(!ordinary);
    } else {
        struct Listener first = attach(session, 1, UINT32_MAX);
        CHECK(ams_mel_ir_stacked_receive_header(first.owner, 0, &first_header, DIAG) == AMS_MEL_STREAM_STOPPED);
        if (strstr(argv[1], ":fail") || strstr(argv[1], ":throw")) {
            ams_mel_ir_return_t result;
            CHECK(ams_mel_ir_stacked_enable(first.owner, DIAG) == AMS_MEL_PROVIDER_FAILED);
            CHECK(ams_mel_ir_stacked_receive_header(first.owner, 0, &first_header, DIAG) == AMS_MEL_PROVIDER_FAILED);
            CHECK(ams_mel_ir_channel_unregister_buffer(first.view, first.buffer, &result, DIAG) == AMS_MEL_PROVIDER_FAILED);
            CHECK(ams_mel_ir_buffer_close(&first.buffer, DIAG) == AMS_MEL_PROVIDER_FAILED);
            CHECK(ams_mel_ir_stacked_close(&first.owner, DIAG) == AMS_MEL_PROVIDER_FAILED);
            OK(ams_mel_ir_channel_close(&first.view, DIAG));
            OK(ams_mel_session_close(&session, DIAG));
            CHECK(ams_mel_shutdown(0, DIAG) == AMS_MEL_TIMEOUT);
            retained_listener = first;
            return 0;
        }
        OK(ams_mel_ir_stacked_enable(first.owner, DIAG));
        if (strstr(argv[1], ":malformed")) {
            CHECK(ams_mel_ir_stacked_receive_header(first.owner, 0, &first_header, DIAG) == AMS_MEL_TIMEOUT);
        } else {
            struct Listener other = attach(session, 1, 11);
            ams_mel_ir_return_t result;
            OK(ams_mel_ir_stacked_enable(other.owner, DIAG));
            OK(ams_mel_ir_channel_disable(other.view, &result, DIAG));
            OK(ams_mel_ir_stacked_receive_header(other.owner, 0, &other_header, DIAG));
            CHECK(ams_mel_ir_stacked_receive_header(other.owner, 0, &first_header, DIAG) == AMS_MEL_STREAM_STOPPED);
            OK(ams_mel_ir_stacked_enable(other.owner, DIAG));
            detach(&other);
            OK(ams_mel_ir_stacked_receive_header(first.owner, 0, &first_header, DIAG));
            CHECK(ams_mel_ir_stacked_receive_header(first.owner, 0, &first_header, DIAG) == AMS_MEL_INVALID_ARGUMENT);
            ams_mel_ir_stack_header *empty = NULL;
            CHECK(ams_mel_ir_stacked_receive_header(first.owner, 1, &empty, DIAG) == AMS_MEL_TIMEOUT);
        }
        detach(&first);
    }
    OK(ams_mel_session_close(&session, DIAG));
    OK(ams_mel_shutdown(1000, DIAG));
    if (first_header) check_header(&first_header, UINT32_MAX);
    if (other_header) check_header(&other_header, 11);
    return 0;
}
