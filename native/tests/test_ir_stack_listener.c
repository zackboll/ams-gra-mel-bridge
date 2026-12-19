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

int main(int argc, char **argv)
{
    CHECK(argc == 2);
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
