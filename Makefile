.PHONY: help native test-native test-build-isolation test-ada test-rust test-python format-ada check-ada-format check test-squall-ir test-squall-ir-c test-squall-ir-ada test-squall-ir-rust test-squall-ir-python test-squall-rf-c test-squall-rf-rx test-squall-rf-ada test-squall-rf-ada-admin test-squall-rf-ada-c2 test-squall-rf-ada-va test-squall-rf-ada-job

TEST_TREE := $(CURDIR)/native/build-tests

.PHONY: test-policy test-policy-controls qualify-policy qualify-mel-api-coverage
test-policy: check-mel-api-coverage
	@$(MAKE) test-policy-controls

# Consolidated qualification calls these same controls after its own validation.
test-policy-controls:
	@python3 -W error -m unittest discover -s scripts -p test_doc_source_integrity.py -v
	@python3 -W error -m unittest discover -s scripts -p test_policy_sharding.py -v
	@python3 -W error -m unittest discover -s scripts -p test_native_shutdown_qualification.py -v
	@python3 -W error -m unittest discover -s docs/tests -p pol002_source_tests.py -v
	@python3 -W error -m unittest discover -s docs/tests -p test_qualify_history.py -v
	@python3 -W error -m unittest discover -s docs/tests -p pol002_epoch_tests.py -v
	@python3 -W error -m unittest discover -s docs/tests -p test_bootstrap_ci_policy.py -v
	@$(MAKE) test-docs-ci

qualify-policy:
	@python3 -B scripts/qualify_mel_coverage.py --policy

qualify-mel-api-coverage:
	@python3 -B scripts/qualify_mel_coverage.py

.PHONY: qualify-local qualify-local-full plan-local-qualification
qualify-local:
	@python3 -B scripts/qualify_local.py

qualify-local-full:
	@python3 -B scripts/qualify_local.py --full

plan-local-qualification:
	@python3 -B scripts/qualify_local.py --plan

.PHONY: test-docs-ci docs
.PHONY: check-ada-docs-changed
check-ada-docs-changed:
	@python3 scripts/check_ada_doc_annotations.py --base origin/main

test-docs-ci:
	@python3 -W error -m unittest discover -s docs/tests -p test_documentation_qualification_workflows.py -v
	@python3 -W error -m unittest discover -s docs/tests -p test_docs_ci.py -v
	@python3 -W error -m unittest discover -s docs/tests -p test_rustdoc_publication.py -v
	@python3 -W error -m unittest discover -s docs/tests -p test_python_api_reference.py -v
	@python3 -W error -m unittest discover -s docs/tests -p test_python_publication.py -v
	@python3 -W error -m unittest discover -s scripts -p test_qualify_python_reference.py -v
	@python3 -W error -m unittest discover -s scripts -p test_rustdoc_001_foundation.py -v
	@python3 -W error -m unittest discover -s docs/tests -p test_static_subtype_audit.py -v
	@python3 -W error -m unittest discover -s scripts -p test_doc_coverage.py -v

# Run under the pinned documentation toolchain; output is ignored and fresh-only.
docs:
	@$(DOC_PYTHON) docs/tools/docs_ci.py build --gnatdoc-prefix "$(GNATDOC_PREFIX)"

# Explicitly requires the pinned enhancer interpreter and GNATdoc environment.
# Ordinary provider-free Bootstrap remains independent of documentation downloads.
.PHONY: test-documentation-source
DOC_PYTHON ?= .doc-tools/enhancer/bin/python
test-documentation-source:
	@$(DOC_PYTHON) -W error -m unittest discover -s docs/tests -p source_epoch_regression_tests.py -v

help:
	@printf '%s\n' \
	  'make native       Build the production C ABI library in native/build' \
	  'make test-native  Build/run native tests in native/build-tests' \
	  'make test-build-isolation Prove the production/test build trees stay separate' \
	  'make test-ada     Build/run Ada smoke test using GPRbuild on PATH' \
	  'make test-minimal-ir-ada Opt-in pinned real-provider Ada parity (MINIMAL_MEL_REFERENCE_DIR)' \
	  'make check-ir-api-coverage Offline pinned IR API audit and regression tests' \
	  'make check-mel-api-coverage Validate MEL evidence, catalogs and regression controls' \
	  'make check-mel-api-coverage-current Strictly validate current-tree MEL evidence' \
	  'make generate-mel-api-coverage Regenerate reports from verified evidence' \
	  'make test-mel-api-coverage Exercise MEL coverage regression controls' \
	  'make test-policy [MEL_POLICY_WORKERS=2] Run local policy qualification (2 workers require a clean checkout)' \
	  'make qualify-local Opt-in qualification selected from the clean committed diff to origin/main' \
	  'make qualify-local-full Force the full local campaign (not hosted qualification)' \
	  'make plan-local-qualification Show the local profile and checks without running them' \
	  'make check-mel-api-coverage-delta MEL_BASE=<commit> Check integration against merged inventory' \
	  'make format-ada       Format Ada crate sources with GNATformat' \
	  'make check-ada-format Verify Ada crate sources are GNATformat-clean' \
	  'make check-ada-docs-changed Check structured docs on changed public Ada APIs' \
	  'make test-rust    Test the Rust workspace against native/build-tests' \
	  'make test-python  Test the Python binding against native/build-tests' \
	  'make check        Native + Ada formatting/tests and Git whitespace checks' \
	  'make docs         Build/verify current-Git docs with pinned documentation tools' \
	  'make test-docs-ci Fast documentation artifact/security and coverage tests' \
	  'MEL_BASE=origin/main make qualify-policy  Local policy, delta and reports in a fresh worktree' \
	  'MEL_BASE=origin/main make qualify-mel-api-coverage  Just the live MEL check, delta and reports' \
	  'make test-squall-ir       Opt-in real Squall IR C, Ada, Rust, and Python integration' \
	  'make test-squall-ir-c     Opt-in real Squall IR C integration' \
	  'make test-squall-ir-ada   Opt-in real Squall IR Ada integration' \
	  'make test-squall-ir-rust  Opt-in real Squall IR Rust integration' \
	  'make test-squall-ir-python Opt-in real Squall IR Python integration' \
	  'make test-squall-rf-c     Opt-in real Squall RF DataMEL C smoke' \
	  'make test-squall-rf-rx    Opt-in real Squall RF ComplexINT16 ProductRx receive'
	@printf '%s\n' 'make test-squall-rf-ada   Opt-in safe Ada Squall RF ComplexINT16 receive'
	@printf '%s\n' 'make test-squall-rf-ada-admin Opt-in safe Ada Squall RF Admin control'
	@printf '%s\n' 'make test-squall-rf-ada-c2 Opt-in safe Ada Squall RF C2 lifecycle'
	@printf '%s\n' 'make test-squall-rf-ada-va Opt-in safe Ada Squall RF VA snapshot'
	@printf '%s\n' 'make test-squall-rf-ada-job Opt-in safe Ada Squall RF Job request'

native:
	@sh native/scripts/build.sh

test-native:
	@sh native/scripts/test.sh

test-ada:
	@sh scripts/test_ada.sh

.PHONY: test-minimal-ir-ada
test-minimal-ir-ada:
	@sh integration/minimal-mel-example/run-ada.sh

.PHONY: check-ir-api-coverage
.PHONY: check-mel-api-coverage check-mel-api-coverage-current generate-mel-api-coverage test-mel-api-coverage
MEL_POLICY_WORKERS ?= 1
check-mel-api-coverage:
ifeq ($(MEL_POLICY_WORKERS),2)
	@python3 -W error scripts/mel_policy.py local-preflight
endif
	@$(MAKE) check-ir-api-coverage
	@$(MAKE) test-mel-api-coverage
	@$(MAKE) check-mel-api-coverage-current

check-mel-api-coverage-current:
	@python3 scripts/check_mel_api_coverage.py

generate-mel-api-coverage:
	@python3 scripts/check_mel_api_coverage.py --write

test-mel-api-coverage:
	@tmp=$$(mktemp -d) && trap 'rm -rf "$$tmp"' EXIT && \
	 python3 -W error scripts/mel_policy.py local --workers "$(MEL_POLICY_WORKERS)" --output "$$tmp/report.json"

.PHONY: check-mel-api-coverage-delta
check-mel-api-coverage-delta:
	@python3 scripts/mel_delta.py

check-ir-api-coverage:
	@python3 scripts/check_ir_api_coverage.py
	@python3 -m unittest discover -s scripts -p 'test_ir_api_coverage.py' -v

format-ada:
	@sh scripts/format_ada.sh format

check-ada-format:
	@sh scripts/format_ada.sh check

test-build-isolation:
	@sh native/scripts/test-build-tree-isolation.sh

# Repository contract tests run against the test-enabled facade and the mock
# providers in the test tree.  Ordinary downstream builds keep the production
# default in native/build.
test-rust: test-native
	@AMS_MEL_NATIVE_LIB_DIR="$(TEST_TREE)/lib" \
	 AMS_MEL_TEST_PROVIDER_DIR="$(TEST_TREE)/test-providers" \
	 cargo test --manifest-path rust/Cargo.toml --workspace

test-python: test-native
	@PYTHONPATH="$(CURDIR)/python" \
	 AMS_MEL_NATIVE_LIB="$(TEST_TREE)/lib/libams_mel_c.so.0" \
	 AMS_MEL_TEST_PROVIDER_DIR="$(TEST_TREE)/test-providers" \
	 python3 -W error -m unittest discover -s python/tests -v
	@PYTHONPATH="$(CURDIR)/python" \
	 AMS_MEL_NATIVE_LIB="$(TEST_TREE)/lib/libams_mel_c.so.0" \
	 python3 -W error -m compileall -q python/ams_mel

check:
	@sh scripts/check.sh

test-squall-ir:
	@integration/squall/run.sh all

test-squall-ir-c:
	@integration/squall/run.sh c

test-squall-ir-ada:
	@integration/squall/run.sh ada

test-squall-ir-rust:
	@integration/squall/run.sh rust

test-squall-ir-python:
	@integration/squall/run.sh python

test-squall-rf-c:
	@integration/squall/run-rf.sh

test-squall-rf-rx:
	@integration/squall/run-rf.sh rx

test-squall-rf-ada:
	@integration/squall/run-rf.sh ada

test-squall-rf-ada-admin:
	@integration/squall/run-rf.sh admin

test-squall-rf-ada-c2:
	@integration/squall/run-rf.sh c2

test-squall-rf-ada-va:
	@integration/squall/run-rf.sh va

test-squall-rf-ada-job:
	@integration/squall/run-rf.sh job
