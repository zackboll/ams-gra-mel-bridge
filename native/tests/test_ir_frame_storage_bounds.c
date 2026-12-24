#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define ARGS NULL, 0, NULL
#define CALL(fn, ...) CHECK(fn(__VA_ARGS__, ARGS) == AMS_MEL_OK)

static unsigned count(const char *path, const char *event)
{
    FILE *file = fopen(path, "r");
    CHECK(file != NULL);
    unsigned result = 0;
    char line[128];
    while (fgets(line, sizeof line, file)) if (!strcmp(line, event)) ++result;
    CHECK(!ferror(file) && !fclose(file));
    return result;
}

static void check_bounds(ams_mel_ir_frame_storage_bounds_v1 bounds,
                         uint64_t capacity, uint64_t offset, uint64_t extent)
{
    CHECK(bounds.allocation_bytes == 32);
    CHECK(bounds.buffer_capacity_bytes == capacity);
    CHECK(bounds.buffer_offset_bytes == 0);
    CHECK(bounds.image_offset_bytes == offset);
    CHECK(bounds.image_bytes == extent);
}

static ams_mel_ir_frame_storage_bounds_v1 observe(const ams_mel_ir_frame_snapshot *frame,
    uint32_t id, uint32_t width, uint64_t capacity, uint64_t offset, uint64_t extent)
{
    ams_mel_ir_frame_storage_bounds_v1 bounds;
    for (unsigned i = 0; i < 2; ++i) {
        CHECK(ams_mel_ir_frame_snapshot_storage_bounds_v1(frame, &bounds) == AMS_MEL_OK);
        check_bounds(bounds, capacity, offset, extent);
    }
    CHECK(ams_mel_ir_frame_snapshot_storage_bounds_v1(frame, NULL) == AMS_MEL_INVALID_ARGUMENT);
    const ams_mel_ir_frame_snapshot_v1 *view = NULL;
    CALL(ams_mel_ir_frame_snapshot_view, frame, &view);
    CHECK(view->frame_id == id && view->width == width && view->height == 3);
    CHECK(view->row_offset == 7 && view->column_offset == 9);
    CHECK(view->pixels.size == extent);
    for (size_t i = 0; i < view->pixels.size; ++i) CHECK(view->pixels.data[i] == id + i);
    return bounds;
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    const char *mode = argv[1];
    const bool subframe = !strcmp(mode, "subframe");
    const bool throws = !strcmp(mode, "release-throw");
    const bool uncertain = throws || !strcmp(mode, "release-fail");
    const bool malformed = !uncertain && !subframe && strcmp(mode, "valid");
    char path[] = "/tmp/ams-mel-bounds-XXXXXX";
    const int fd = mkstemp(path);
    CHECK(fd >= 0 && !close(fd));
    CHECK(!setenv("AMS_MEL_TEST_LIFETIME_LOG", path, 1));
    char scenario[100];
    CHECK(snprintf(scenario, sizeof scenario, "registration020-acquisition-pixel-bounds-%s", mode) > 0);
    ams_mel_session *session = NULL;
    ams_mel_ir_stream *stream = NULL;
    ams_mel_ir_channel *channel = NULL;
    ams_mel_ir_buffer *buffer = NULL;
    ams_mel_ir_frame_snapshot *frame = NULL;
    const ams_mel_ir_stream_config_v1 config = {
        .channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE, .buffer_count = 1,
        .buffer_size = 32, .queue_capacity = 2};
    uint32_t provider = UINT32_MAX;
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &session);
    CALL(ams_mel_ir_stream_open, session, &config, &stream);
    if (!uncertain) {
        const uint32_t host = AMS_MEL_IR_BUFFER_HOST;
        CALL(ams_mel_ir_channel_from_stream, stream, &channel);
        CALL(ams_mel_ir_buffer_open, session, 32, -20, &buffer, &provider);
        CHECK(provider == AMS_MEL_IR_RETURN_SUCCESS);
        CALL(ams_mel_ir_buffer_set_flags, buffer, &host, 1);
        CALL(ams_mel_ir_channel_register_buffer, channel, buffer, &provider);
        CHECK(provider == AMS_MEL_IR_RETURN_SUCCESS);
    }
    CALL(ams_mel_ir_stream_start, stream);
    const unsigned getters = uncertain || !strcmp(mode, "dimensions") ? 1 : 2;
    const char *const getter_events[] = {"bounds_get_buffer_address\n", "bounds_get_image_address\n",
                                        "bounds_get_size\n"};
    for (size_t i = 0; i < sizeof getter_events / sizeof *getter_events; ++i)
        CHECK(count(path, getter_events[i]) == getters);
    ams_mel_ir_stream_counters_v1 counters;
    CALL(ams_mel_ir_stream_get_counters, stream, &counters);
    CHECK(counters.malformed_or_unsupported_frames == (unsigned)malformed);
    CHECK(count(path, "pixel_released\n") == (unsigned)malformed);

    ams_mel_ir_frame_storage_bounds_v1 saved = {0};
    if (!malformed && !uncertain) {
        ams_mel_ir_representation_v1 representation;
        CALL(ams_mel_ir_stream_receive_snapshot_v2, stream, 0, &frame, &representation);
        CHECK(representation.row_pitch_bytes == (subframe ? 2U : 4U));
        saved = observe(frame, 33, subframe ? 2U : 4U, 17, 5, subframe ? 6U : 12U);
        CHECK(count(path, "pixel_released\n") == 0);
        CALL(ams_mel_ir_frame_snapshot_close, &frame);
    }
    CALL(ams_mel_ir_stream_receive_snapshot, stream, 0, &frame);
    CHECK(count(path, "pixel_released\n") == (uncertain ? 0U : 1U));
    CHECK(ams_mel_ir_stream_receive_snapshot(stream, 0, &(ams_mel_ir_frame_snapshot *){NULL}, ARGS)
          == AMS_MEL_TIMEOUT);
    if (buffer) {
        /* Registration stays frozen until the internal lease also returns. */
        (void)observe(frame, 32, 4, 32, 0, 12);
        CHECK(count(path, "pixel_released\n") == 1);
        CALL(ams_mel_ir_frame_snapshot_close, &frame);
        CALL(ams_mel_ir_channel_disable, channel, &provider);
        CHECK(provider == AMS_MEL_IR_RETURN_SUCCESS);
        CALL(ams_mel_ir_channel_unregister_buffer, channel, buffer, &provider);
        CHECK(provider == AMS_MEL_IR_RETURN_SUCCESS);
        CALL(ams_mel_ir_buffer_close, &buffer);
        CALL(ams_mel_ir_channel_close, &channel);

        /* Reacquire only the internal buffer to test parent-first closure. */
        CALL(ams_mel_ir_stream_start, stream);
        CALL(ams_mel_ir_stream_receive_snapshot, stream, 0, &frame);
    }
    CALL(ams_mel_session_close, &session);
    CALL(ams_mel_ir_stream_close, &stream);
    CHECK(count(path, "channel_detached\n") == 0);
    const unsigned released = uncertain ? 0 : 2;
    CHECK(count(path, "pixel_released\n") == released);
    const ams_mel_ir_frame_storage_bounds_v1 internal =
        observe(frame, uncertain ? 32U : 64U, 4, uncertain ? 17U : 32U, uncertain ? 5U : 0U, 12);
    for (size_t i = 0; i < sizeof getter_events / sizeof *getter_events; ++i)
        CHECK(count(path, getter_events[i]) == getters + !uncertain);
    CHECK(count(path, "pixel_released\n") == released);
    ams_mel_ir_release_result_v1 result;
    CALL(ams_mel_ir_frame_snapshot_close_v1, &frame, &result);
    CHECK(frame == NULL);
    CHECK(result.release_kind == (throws ? AMS_MEL_IR_RELEASE_EXCEPTION :
        uncertain ? AMS_MEL_IR_RELEASE_REFUSED : AMS_MEL_IR_RELEASE_SUCCEEDED));
    CHECK(result.has_provider_return == (unsigned)!throws);
    if (!throws) CHECK(result.provider_return == (uncertain ? AMS_MEL_IR_RETURN_FAIL : AMS_MEL_IR_RETURN_SUCCESS));
    CALL(ams_mel_ir_frame_snapshot_close_v1, &frame, &result);
    CHECK(result.release_kind == AMS_MEL_IR_RELEASE_NO_OPERATION);
    CHECK(count(path, "pixel_released\n") == released + 1);

    ams_mel_ir_frame_storage_bounds_v1 unchanged = {21, 22, 23, 24, 25};
    CHECK(ams_mel_ir_frame_snapshot_storage_bounds_v1(frame, &unchanged) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(unchanged.allocation_bytes == 21 && unchanged.buffer_capacity_bytes == 22 &&
          unchanged.buffer_offset_bytes == 23 && unchanged.image_offset_bytes == 24 && unchanged.image_bytes == 25);
    CHECK(ams_mel_ir_frame_snapshot_storage_bounds_v1(NULL, NULL) == AMS_MEL_INVALID_ARGUMENT);
    if (uncertain) {
        CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_TIMEOUT);
        CHECK(count(path, "channel_detached\n") == 0 && count(path, "manager_destroyed\n") == 0);
    } else {
        CALL(ams_mel_shutdown, 10000);
        CHECK(count(path, "channel_detached\n") == 1 && count(path, "manager_destroyed\n") == 1);
    }
    check_bounds(internal, uncertain ? 17U : 32U, uncertain ? 5U : 0U, 12);
    if (!malformed && !uncertain) check_bounds(saved, 17, 5, subframe ? 6U : 12U);
    CHECK(!unlink(path));
    /* The deliberately retained graph cannot finish normal process-exit drain.
     * End this dedicated test process only after checking permanent retention. */
    if (uncertain) _Exit(EXIT_SUCCESS);
    return 0;
}
