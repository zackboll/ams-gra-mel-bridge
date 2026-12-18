#include <ams_mel/abi.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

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

static struct Listener attach(ams_mel_session *session, uint32_t stack_id)
{
    struct Listener listener = {0};
    ams_mel_ir_return_t result;
    OK(ams_mel_ir_stacked_open_listener(session, &config, 1, &listener.owner, DIAG));
    CHECK(ams_mel_ir_stacked_enable(listener.owner, DIAG) == AMS_MEL_PROVIDER_FAILED);
    OK(ams_mel_ir_channel_from_stacked(listener.owner, &listener.view, DIAG));
    OK(ams_mel_ir_buffer_open(session, 32, stack_id, &listener.buffer, &result, DIAG));
    OK(ams_mel_ir_channel_register_buffer(listener.view, listener.buffer, &result, DIAG));
    return listener;
}

static void detach(struct Listener *listener)
{
    ams_mel_ir_return_t result;
    unsigned char synthetic;
    CHECK(ams_mel_ir_stacked_close(&listener->owner, DIAG) == AMS_MEL_PROVIDER_FAILED);
    OK(ams_mel_ir_channel_disable(listener->view, &result, DIAG));
    OK(ams_mel_ir_channel_unregister_buffer(listener->view, listener->buffer, &result, DIAG));
    OK(ams_mel_ir_buffer_read_storage(listener->buffer, 0, &synthetic, 1, DIAG));
    CHECK(synthetic == 0xa5);
    OK(ams_mel_ir_buffer_close(&listener->buffer, DIAG));
    OK(ams_mel_ir_channel_close(&listener->view, DIAG));
    OK(ams_mel_ir_stacked_close(&listener->owner, DIAG));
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

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    ams_mel_session *session = NULL;
    ams_mel_ir_stacked *ordinary = NULL;
    ams_mel_ir_stack_header *first_header = NULL, *other_header = NULL;
    OK(ams_mel_session_open(AMS_MEL_TEST_MOCK_PROVIDER, argv[1], "", &session, DIAG));
    CHECK(ams_mel_ir_stacked_open_listener(session, &config, 0, &ordinary, DIAG) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_stacked_open_listener(session, &config, 65, &ordinary, DIAG) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(!ordinary);
    OK(ams_mel_ir_stacked_open(session, &config, &ordinary, DIAG));
    CHECK(ams_mel_ir_stacked_receive_header(ordinary, 0, &first_header, DIAG) == AMS_MEL_INVALID_ARGUMENT);
    OK(ams_mel_ir_stacked_close(&ordinary, DIAG));
    if (strcmp(argv[1], "stack-listener-refused") == 0) {
        CHECK(ams_mel_ir_stacked_open_listener(session, &config, 1, &ordinary, DIAG) == AMS_MEL_FACTORY_FAILED);
        CHECK(!ordinary);
    } else {
        struct Listener first = attach(session, UINT32_MAX);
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
            return 0;
        }
        OK(ams_mel_ir_stacked_enable(first.owner, DIAG));
        if (strstr(argv[1], ":malformed")) {
            CHECK(ams_mel_ir_stacked_receive_header(first.owner, 0, &first_header, DIAG) == AMS_MEL_TIMEOUT);
        } else {
            struct Listener other = attach(session, 11);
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
