---
id: SPEC-094
title: A Valid Offer Always Moves the Price
status: complete
priority: high
tags: [negotiation, backend]
assigned: agent
---

# Context & Objectives

At RM84, offers from about RM75 to RM83 held the price for good.
The server also missed casual offers such as "75 can?".

# Acceptance Criteria

- [x] If the RM5 concession rounds to zero, use RM1 steps, at least RM1.
- [x] If the counter is not above the offer, accept the offer.
- [x] Offers below the floor still get no concession.
- [x] The server reads a number that only offer words surround.

# Technical Design & Contracts

`evaluate_offer` no longer returns `HOLD:`.
`casual_offer` returns a price only when every other word is in `OFFER_WORDS`.
A buyer who repeats one offer moves the price down in each round.

# Test-Driven Development (TDD) Scenarios

- [x] **Scenario 1:** At RM84, RM80 gets RM83 and RM75 gets RM82.
- [x] **Scenario 2:** A postcode or a set number is not an offer.

# Implementation Files

- `backend/domains/negotiation/tools/negotiation.py` - Counter rule
- `backend/domains/negotiation/price_guard.py` - Casual offer reading
