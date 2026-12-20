#ifndef AMS_MEL_TEST_UNLOAD_QUIESCENCE_H
#define AMS_MEL_TEST_UNLOAD_QUIESCENCE_H

/* For an internal subprocess or subcase that cannot be named in the CTest
 * registry. Call only from test main, with a static scenario description. */
void ams_mel_test_expect_retained_provider(const char *scenario);

#endif
