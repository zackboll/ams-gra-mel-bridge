/* C11 consumer: qualify the exact typed attachment and the inherited calls. */
#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr, "%d: %s (diagnostic: %s)\n", __LINE__, #x, diagnostic); exit(1); \
} } while (0)
#define DIAG diagnostic, sizeof diagnostic, &required
#define OK(x) CHECK((x) == AMS_MEL_OK)

static char diagnostic[160];
static size_t required;
static char log_path[] = "/tmp/ams-channel-lifecycle-XXXXXX";

static unsigned count(const char *event)
{
    unsigned n = 0;
    char line[160];
    FILE *file = fopen(log_path, "r");
    CHECK(file);
    while (fgets(line, sizeof line, file)) if (!strcmp(line, event)) ++n;
    CHECK(!ferror(file) && fclose(file) == 0);
    return n;
}

static void capability(ams_mel_ir_channel_capability *owner, ams_mel_ir_channel_type_t type,
                       ams_mel_uci_id_v1 *identity, char *label, size_t label_capacity, int compare)
{
    const ams_mel_ir_channel_capability_v1 *value = NULL;
    OK(ams_mel_ir_channel_capability_view(owner, &value, DIAG));
    size_t i = 0;
    while (i < value->channel_types.size && value->channel_types.data[i] != type) ++i;
    CHECK(i < value->channel_types.size);
    if (compare) {
        CHECK(!memcmp(identity->uuid, value->channel_id.uuid, sizeof identity->uuid));
        CHECK(identity->descriptive_label.size == value->channel_id.descriptive_label.size);
        CHECK(!identity->descriptive_label.size ||
            !memcmp(label, value->channel_id.descriptive_label.data, identity->descriptive_label.size));
    } else {
        *identity = value->channel_id;
        CHECK(identity->descriptive_label.size < label_capacity);
        if (identity->descriptive_label.size)
            memcpy(label, identity->descriptive_label.data, identity->descriptive_label.size);
        identity->descriptive_label.data = label;
    }
    OK(ams_mel_ir_channel_capability_close(&owner, DIAG));
}

/* Typed calls, not pointer casts. The provider checks the exact object and
 * shared owner on detach; its log is the oracle for call counts. */
#define MATRIX(enable, close_owner, get, handle) do { \
    OK(get(handle, &snapshot, DIAG)); \
    capability(snapshot, type, &identity, label, sizeof label, 0); snapshot = NULL; \
    OK(ams_mel_session_close(&parent, DIAG)); \
    CHECK(!count("control_destroyed\n")); \
    OK(ams_mel_ir_channel_close(&discarded, DIAG)); \
    OK(ams_mel_ir_channel_get_capabilities(view, &snapshot, DIAG)); \
    capability(snapshot, type, &identity, label, sizeof label, 1); snapshot = NULL; \
    if (success) { \
        ams_mel_ir_return_t result = UINT32_MAX; \
        const ams_mel_status_t before = ams_mel_ir_channel_disable(view, &result, DIAG); \
        CHECK(before == (acquisition ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK)); \
        CHECK(!count(disabled) && !count(enabled)); \
        OK(enable(handle, DIAG)); OK(enable(handle, DIAG)); \
        CHECK(count(enabled) == 1); \
        OK(ams_mel_ir_channel_disable(view, &result, DIAG)); \
        CHECK(result == AMS_MEL_IR_RETURN_SUCCESS && count(disabled) == 1); \
        OK(ams_mel_ir_channel_get_capabilities(view, &snapshot, DIAG)); \
        capability(snapshot, type, &identity, label, sizeof label, 1); snapshot = NULL; \
        OK(enable(handle, DIAG)); CHECK(count(enabled) == 2); \
        if (buffer) { \
            CHECK(close_owner(&handle, DIAG) == AMS_MEL_PROVIDER_FAILED && handle); \
            OK(ams_mel_ir_channel_disable(view, &result, DIAG)); \
            OK(ams_mel_ir_channel_unregister_buffer(view, buffer, &result, DIAG)); \
            OK(ams_mel_ir_buffer_close(&buffer, DIAG)); \
        } \
    } else { \
        CHECK(enable(handle, DIAG) == (throws && !acquisition ? AMS_MEL_PROVIDER_EXCEPTION : AMS_MEL_PROVIDER_FAILED)); \
        if (throws) CHECK(!strstr(diagnostic, "provider Return:")); \
        else { \
            char suffix[48]; \
            CHECK(snprintf(suffix, sizeof suffix, "; provider Return: %s", expected) > 0); \
            CHECK(strstr(diagnostic, suffix) && required == strlen(diagnostic) + 1); \
        } \
        CHECK(enable(handle, DIAG) == AMS_MEL_PROVIDER_FAILED); \
        CHECK(!strstr(diagnostic, "provider Return:") && count(enabled) == 1); \
    } \
    CHECK(close_owner(&handle, DIAG) == (sticky_failure ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK)); \
    CHECK(!handle); \
    OK(close_owner(&handle, DIAG)); \
    CHECK(enable(handle, DIAG) == AMS_MEL_INVALID_ARGUMENT); \
    CHECK(ams_mel_ir_channel_get_capabilities(view, &snapshot, DIAG) != AMS_MEL_OK && !snapshot); \
    CHECK(count("channel_detached\n") == 1 && count(disabled) == (success ? 2U : 1U)); \
    CHECK(count("control_destroyed\n") == 1); \
} while (0)

#define CONFIG .channel_type = type, .channel_id = channel, .platform_id = platform, .sensor_location = location
#define TYPED(family, category, event) do { \
    ams_mel_ir_##family *handle = NULL; \
    type = AMS_MEL_IR_CHANNEL_##category; \
    ams_mel_ir_##family##_config_v1 config = {CONFIG}; \
    OK(ams_mel_ir_##family##_open(parent, &config, &handle, DIAG)); \
    OK(ams_mel_ir_channel_from_##family(handle, &view, DIAG)); \
    OK(ams_mel_ir_channel_from_##family(handle, &discarded, DIAG)); \
    enabled = event "_enabled\n"; disabled = event "_disabled\n"; \
    MATRIX(ams_mel_ir_##family##_enable, ams_mel_ir_##family##_close, \
           ams_mel_ir_##family##_get_capabilities, handle); \
} while (0)

/* Direct statements also give the integrated operation a C regression anchor. */
static ams_mel_status_t enable_stacked(ams_mel_ir_stacked *owner, char *out, size_t cap, size_t *need)
{ return ams_mel_ir_stacked_enable(owner, out, cap, need); }

int main(int argc, char **argv)
{
    CHECK(argc == 3);
    const char *profile = argv[1], *mode = argv[2];
    const int acquisition = !strcmp(profile, "image");
    const int success = !strcmp(mode, "cycle"), throws = !strcmp(mode, "throw");
    const int sticky_failure = !success && (acquisition || !strcmp(profile, "image-control"));
    const char *expected = !strcmp(mode, "bad-pointer") ? "1" : !strcmp(mode, "fail") ? "2" :
        !strcmp(mode, "unsupported") ? "3" : !strcmp(mode, "unimplemented") ? "4" :
        !strcmp(mode, "unknown") ? "4294967295" : NULL;
    CHECK(success || throws || expected);
    int fd = mkstemp(log_path);
    CHECK(fd >= 0 && close(fd) == 0 && setenv("AMS_MEL_TEST_LIFETIME_LOG", log_path, 1) == 0);
    char instance[100];
    int n = snprintf(instance, sizeof instance, "lifecycle051:%s:%s", profile, mode);
    CHECK(n > 0 && (size_t)n < sizeof instance);
    ams_mel_session *parent = NULL;
    ams_mel_ir_channel *view = NULL, *discarded = NULL;
    ams_mel_ir_buffer *buffer = NULL;
    ams_mel_ir_channel_capability *snapshot = NULL;
    ams_mel_uci_id_v1 channel = {{0}, {"consumer channel", sizeof "consumer channel" - 1}},
        platform = {{0}, {"consumer platform", sizeof "consumer platform" - 1}}, identity;
    const ams_mel_component_location_v1 location = {1.25, -2.5, 3.75, {"station", 7}, {"platform", 8}};
    char label[100];
    ams_mel_ir_channel_type_t type;
    const char *enabled, *disabled;
    for (size_t i = 0; i < sizeof channel.uuid; ++i) {
        channel.uuid[i] = (uint8_t)(0xa0U + i);
        platform.uuid[i] = (uint8_t)(0xf0U + i);
    }
    OK(ams_mel_session_open(AMS_MEL_TEST_MOCK_PROVIDER, instance, "", &parent, DIAG));
    if (!strcmp(profile, "c2")) TYPED(c2, COMMAND_AND_CONTROL, "c2");
    else if (!strcmp(profile, "health")) TYPED(health, HEALTH_AND_STATUS, "health");
    else if (!strcmp(profile, "instrumentation")) TYPED(instrumentation, INSTRUMENTATION, "instrumentation");
    else if (!strcmp(profile, "scheduling")) TYPED(scheduling, SCHEDULING, "scheduling");
    else if (!strcmp(profile, "track")) TYPED(track, IRST_TRACK, "track");
    else if (acquisition || !strcmp(profile, "image-control")) {
        ams_mel_ir_stream *handle = NULL;
        type = AMS_MEL_IR_CHANNEL_IRST_IMAGE;
        if (acquisition) {
            ams_mel_ir_stream_config_v1 config = {CONFIG, .buffer_count = 1, .buffer_size = 64, .queue_capacity = 2};
            OK(ams_mel_ir_stream_open(parent, &config, &handle, DIAG));
        } else {
            ams_mel_ir_image_control_config_v1 config = {CONFIG};
            OK(ams_mel_ir_image_control_open(parent, &config, &handle, DIAG));
        }
        OK(ams_mel_ir_channel_from_stream(handle, &view, DIAG));
        OK(ams_mel_ir_channel_from_stream(handle, &discarded, DIAG));
        enabled = "channel_enabled\n"; disabled = "channel_disabled\n";
        MATRIX(ams_mel_ir_stream_start, ams_mel_ir_stream_close, ams_mel_ir_stream_get_capabilities, handle);
        CHECK(count("buffer_registered\n") == (acquisition ? 1U : 0U));
    } else {
        ams_mel_ir_stacked *handle = NULL;
        type = AMS_MEL_IR_CHANNEL_STACKED_IMAGE;
        ams_mel_ir_stacked_config_v1 config = {CONFIG};
        if (!strcmp(profile, "stacked-listener")) {
            CHECK(success);
            OK(ams_mel_ir_stacked_open_listener(parent, &config, 2, &handle, DIAG));
            ams_mel_ir_return_t result = UINT32_MAX;
            CHECK(enable_stacked(handle, DIAG) == AMS_MEL_PROVIDER_FAILED);
            CHECK(!strstr(diagnostic, "provider Return:"));
            OK(ams_mel_ir_buffer_open(parent, 32, 7, &buffer, &result, DIAG));
        } else {
            CHECK(!strcmp(profile, "stacked"));
            OK(ams_mel_ir_stacked_open(parent, &config, &handle, DIAG));
        }
        OK(ams_mel_ir_channel_from_stacked(handle, &view, DIAG));
        OK(ams_mel_ir_channel_from_stacked(handle, &discarded, DIAG));
        if (buffer) {
            ams_mel_ir_return_t result = UINT32_MAX;
            OK(ams_mel_ir_channel_register_buffer(view, buffer, &result, DIAG));
        }
        enabled = "stacked_enabled\n"; disabled = "stacked_disabled\n";
        MATRIX(enable_stacked, ams_mel_ir_stacked_close, ams_mel_ir_stacked_get_capabilities, handle);
    }
    CHECK(count("lifecycle_config_verified\n") == 1 && count("channel_attached\n") == 1);
    OK(ams_mel_ir_channel_close(&view, DIAG));
    CHECK(unlink(log_path) == 0);
    return 0;
}
