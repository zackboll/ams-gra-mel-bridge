#include <ams_mel/abi.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #x); exit(1); } } while (0)

struct owner {
    int is_admin;
    ams_mel_rf_admin *admin;
    ams_mel_rf_c2 *c2;
};

static void open_owner(struct owner *o, const char *scenario)
{
    char config[64];
    int length = snprintf(config, sizeof config, "%s:version-%s",
                          o->is_admin ? "admin" : "c2", scenario);
    CHECK(length > 0 && (size_t)length < sizeof config);
    if (o->is_admin) {
        CHECK(ams_mel_rf_admin_open(AMS_MEL_TEST_MOCK_RF_PROVIDER, config,
                                    &o->admin, NULL, 0, NULL) == AMS_MEL_OK);
    } else {
        CHECK(ams_mel_rf_c2_open(AMS_MEL_TEST_MOCK_RF_PROVIDER, config,
                                 &o->c2, NULL, 0, NULL) == AMS_MEL_OK);
    }
}

static void close_owner(struct owner *o)
{
    if (o->is_admin) {
        CHECK(ams_mel_rf_admin_close(&o->admin, NULL, 0, NULL) == AMS_MEL_OK);
    } else {
        CHECK(ams_mel_rf_c2_close(&o->c2, NULL, 0, NULL) == AMS_MEL_OK);
    }
    CHECK(!o->admin && !o->c2);
}

static ams_mel_status_t query(const struct owner *o, ams_mel_provider_version_v1 *v,
                              char *diag, size_t capacity, size_t *required)
{
    return o->is_admin
        ? ams_mel_rf_admin_get_provider_version(o->admin, v, diag, capacity, required)
        : ams_mel_rf_c2_get_provider_version(o->c2, v, diag, capacity, required);
}

static void exercise(int is_admin)
{
    struct owner o = {.is_admin = is_admin};
    const char *expected = is_admin ? "Admin 📡" : "C2 📡";
    char vendor[32] = "old", description[32] = "prior", diag[128];
    size_t required = 0;
    ams_mel_provider_version_v1 v = {.api_version = 11, .library_version = 22};
    CHECK(query(&o, &v, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    open_owner(&o, "full");
    CHECK(query(&o, NULL, diag, sizeof diag, &required) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(query(&o, &v, NULL, 1, NULL) == AMS_MEL_INVALID_ARGUMENT);
    v.vendor_capacity = 1;
    CHECK(query(&o, &v, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    v.vendor_capacity = 0;
    v.description_capacity = 1;
    CHECK(query(&o, &v, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    v.description_capacity = 0;
    CHECK(query(&o, &v, diag, 5, &required) == AMS_MEL_BUFFER_TOO_SMALL);
    CHECK(!strcmp(diag, "prov") && required == sizeof "provider version buffer too small");
    CHECK(v.vendor_required == sizeof "µVendor" && v.description_required == strlen(expected) + 1);
    v.vendor = vendor;
    v.description = description;
    for (int i = 0; i < 2; ++i) {
        v.vendor_capacity = v.vendor_required - (i == 0);
        v.description_capacity = v.description_required - (i == 1);
        CHECK(query(&o, &v, NULL, 0, NULL) == AMS_MEL_BUFFER_TOO_SMALL);
        CHECK(v.api_version == 11 && v.library_version == 22);
        CHECK(!strcmp(vendor, "old") && !strcmp(description, "prior"));
    }
    v.description_capacity = v.description_required;
    CHECK(query(&o, &v, diag, sizeof diag, &required) == AMS_MEL_OK);
    CHECK(!diag[0] && required == 1);
    ams_mel_provider_version_v1 probe = {0};
    CHECK(query(&o, &probe, NULL, 0, NULL) == AMS_MEL_BUFFER_TOO_SMALL);
    close_owner(&o);
    CHECK(query(&o, &probe, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(v.api_version == UINT32_MAX && v.library_version == UINT32_C(0x89abcdef));
    CHECK(!strcmp(vendor, "µVendor") && !strcmp(description, expected));

    open_owner(&o, "empty");
    v.vendor_capacity = v.description_capacity = 1;
    CHECK(query(&o, &v, NULL, 0, NULL) == AMS_MEL_OK);
    CHECK(v.vendor_required == 1 && v.description_required == 1);
    CHECK(!v.api_version && !v.library_version && !vendor[0] && !description[0]);
    close_owner(&o);

    static const struct { const char *scenario; ams_mel_status_t status; const char *error; } failures[] = {
        {"utf8", AMS_MEL_PROVIDER_EXCEPTION, "provider version contains invalid UTF-8 or NUL"},
        {"nul", AMS_MEL_PROVIDER_EXCEPTION, "provider version contains invalid UTF-8 or NUL"},
        {"throw", AMS_MEL_PROVIDER_EXCEPTION, "mock RF version exception"},
        {"unknown", AMS_MEL_PROVIDER_EXCEPTION, "unknown provider exception"},
        {"alloc", AMS_MEL_INTERNAL_ERROR, "allocation failed"}
    };
    for (size_t i = 0; i < sizeof failures / sizeof failures[0]; ++i) {
        open_owner(&o, failures[i].scenario);
        v.vendor_capacity = sizeof vendor;
        v.description_capacity = sizeof description;
        CHECK(query(&o, &v, diag, sizeof diag, &required) == failures[i].status);
        CHECK(!strcmp(diag, failures[i].error) && required == strlen(diag) + 1);
        CHECK(v.vendor_required == 1 && v.description_required == 1);
        CHECK(!v.api_version && !v.library_version && !vendor[0] && !description[0]);
        close_owner(&o);
    }
}

int main(void)
{
    exercise(1);
    exercise(0);
    puts("PASS: RF Admin and C2 provider versions");
    return 0;
}
