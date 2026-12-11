# ==============================================================================
# Yardstiq CLI Smoke & Integration Test Makefile
# ==============================================================================

# CLI executable (override with: make test-cli YS="python -m yardstiq.cli.main_cli")
YS ?= ys

PROBLEM ?= sample_algo
DATASET ?= dataset.json
QPU ?= LOCAL-AER 
RUN_CONFIG ?= max-shot 10

MODULE_FILE ?= ../yardstiq/problem/_00_module/example_modules_source.py 
MODULE_ID ?=

ALGO_FILE ?= ../yardstiq/problem/_000_example/example_algo_source.py
ALGO_ID ?=

RESOURCE_NAME ?= LOCAL-AER
REQUIREMENTS ?=

# Build optional -r flags from REQUIREMENTS (space-separated list)
REQ_FLAGS := $(foreach req,$(REQUIREMENTS),-r $(req))

.PHONY: help test-all test-help test-init test-reset \
        test-module test-module-help test-module-ls test-module-info test-module-add \
        test-algorithm test-algorithm-help test-algorithm-ls test-algorithm-info test-algorithm-add \
        test-resource test-resource-ls test-resource-ls-local  test-resource-info-local

help:
	@echo "Available targets:"
	@echo "  make test-all                Run all CLI command checks"
	@echo "  make test-help               Test 'ys'"
	@echo "  make test-init               Test 'ys init'"
	@echo "  make test-reset              Test 'ys reset --yes'"
	@echo "  make test-run                Test 'ys run $(PROBLEM) $(DATASET) $(QPU) --local'"
	@echo "  make test-module             Test all 'ys module' commands"
	@echo "  make test-algorithm          Test all 'ys algorithm' commands"
	@echo "  make test-resource           Test all 'ys resource' commands"
	@echo ""
	@echo "Overridable variables:"
	@echo "  YS='$(YS)'"
	@echo "  MODULE_FILE='$(MODULE_FILE)' MODULE_ID='$(MODULE_ID)'"
	@echo "  ALGO_FILE='$(ALGO_FILE)' ALGO_ID='$(ALGO_ID)'"
	@echo "  PROBLEM='$(PROBLEM)' DATASET='$(DATASET)' QPU='$(QPU)'"
	@echo "  RESOURCE_NAME='$(RESOURCE_NAME)' REQUIREMENTS='$(REQUIREMENTS)'"

# --- Full suite ---------------------------------------------------------------

test-all: test-help test-reset test-init test-module test-algorithm test-resource
	@echo "\n✔ All CLI commands executed successfully."
	@rm -rf local_ys.db

# --- Top-level commands -------------------------------------------------------

test-help:
	@echo "==> Testing: $(YS)"
	@$(YS) || true

test-init:
	@echo "==> Testing: $(YS) init"
	@$(YS) init

test-reset:
	@echo "==> Testing: $(YS) reset --yes"
	@$(YS) reset --yes


# --- Module commands ----------------------------------------------------------

test-module: test-module-help test-module-add test-module-ls test-module-info

test-module-help:
	@echo "==> Testing: $(YS) module"
	@$(YS) module || true

test-module-add:
	@$(YS) reset --yes
	@echo "==> Testing: $(YS) module add $(MODULE_FILE) $(REQ_FLAGS)"
	@$(YS) module add $(MODULE_FILE) $(REQ_FLAGS)

test-module-ls:
	@echo "==> Testing: $(YS) module ls"
	@$(YS) module ls

test-module-info:
	@echo "==> Testing: $(YS) module info \"$(MODULE_ID)\""
	@$(YS) module info "$(MODULE_ID)"

# --- Algorithm commands -------------------------------------------------------

test-algorithm: test-algorithm-help test-algorithm-add test-algorithm-ls test-algorithm-info

test-algorithm-help:
	@echo "==> Testing: $(YS) algorithm"
	@$(YS) algorithm || true

test-algorithm-add:
	@echo "==> Testing: $(YS) algorithm add $(PROBLEM) $(ALGO_FILE) $(REQ_FLAGS)"
	@$(YS) algorithm add $(PROBLEM) $(ALGO_FILE) $(REQ_FLAGS)

test-algorithm-ls:
	@echo "==> Testing: $(YS) algorithm ls"
	@$(YS) algorithm ls

test-algorithm-info:
	@echo "==> Testing: $(YS) algorithm info \"$(ALGO_ID)\""
	@$(YS) algorithm info "$(ALGO_ID)"

# --- Resource commands --------------------------------------------------------

test-resource: test-resource-ls test-resource-ls-local  test-resource-info-local

test-resource-ls:
	@echo "==> Testing: $(YS) resource ls"
	@$(YS) resource ls

test-resource-ls-local:
	@echo "==> Testing: $(YS) resource ls --local"
	@$(YS) resource ls --local

test-resource-info-local:
	@echo "==> Testing: $(YS) resource info $(RESOURCE_NAME) --local"
	@$(YS) resource info "$(RESOURCE_NAME)" --local
