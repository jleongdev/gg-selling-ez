---
id: SPEC-092
title: Counter-Offer Step for Cheap Items
status: complete
priority: high
tags: [negotiation, backend]
assigned: agent
---

# Context & Objectives

An item listed at RM10 with an RM5 floor never received a counter-offer.
The RM5 step rounded each concession to RM0, so `evaluate_offer` returned `HOLD:`.

# Acceptance Criteria

- [x] Items listed below RM50 use an RM1 counter step.
- [x] Items listed at RM50 or more keep the RM5 step.
- [x] Floor price rules do not change.

# Technical Design & Contracts

`evaluate_offer` selects the step from the listed price.
`CHEAP_ITEM_THRESHOLD_RM` and `CHEAP_ITEM_COUNTER_STEP_RM` are in `config.py`.

# Test-Driven Development (TDD) Scenarios

- [x] **Scenario 1:** Price RM10, offer RM5. The counter is RM9.
- [x] **Scenario 2:** Price RM50, offer RM30. The counter is RM45.

# Implementation Files

- `backend/domains/negotiation/config.py` - Step constants
- `backend/domains/negotiation/tools/negotiation.py` - Step selection
- `backend/tests/test_agent_tools_negotiation.py` - Tests
