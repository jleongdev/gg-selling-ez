---
id: SPEC-093
title: Server Guard for Prices the Agent States
status: complete
priority: high
tags: [negotiation, security, backend]
assigned: agent
---

# Context & Objectives

The agent offered prices below the floor without a call to `evaluate_offer`.
Checkout rejected the price, but the buyer already saw the promise.

# Acceptance Criteria

- [x] The server runs `evaluate_offer` when a buyer names a price below the listing.
- [x] A second call for the same offer in one turn does not concede again.
- [x] A reply that states an unauthorised price is replaced with a fixed message.
- [x] The stream sends the reply only after the check, when an item is in context.

# Technical Design & Contracts

The authorised price is the server-recorded negotiated price, or the listed price.
The guard permits a lower amount in a clause that only refuses it.
It also permits amounts that item or order tools returned in the same turn.

Limits: the guard does not read amounts without a currency word.
It does not check chats that have no item in context.

# Test-Driven Development (TDD) Scenarios

- [x] **Scenario 1:** The production replies with RM25 and RM40 are replaced.
- [x] **Scenario 2:** A refusal of the buyer's offer is not changed.

# Implementation Files

- `backend/domains/negotiation/price_guard.py` - Offer check and reply guard
- `backend/domains/negotiation/bot.py` - Apply both steps to each turn
- `backend/tests/test_price_guard.py` - Tests
