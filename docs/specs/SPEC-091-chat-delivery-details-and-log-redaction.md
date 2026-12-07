---
id: SPEC-091
title: Save Delivery Details Typed in Chat, and Redact the Bot Token from Logs
status: complete
tags: [backend, negotiation, security]
---

# Context and Objectives

- Prod order `456c6476`: the buyer typed a name, a phone number and an address, then confirmed twice. The agent replied "Your order is all set" but never called `collect_shipping_info`. The order stayed `pending_info`, and the seller got no address.
- The HTTP client logs every request URL. Telegram URLs carry the bot token, so the token reached the Vercel logs.

# Acceptance Criteria

- When a buyer with a `pending_info` order sends a plain "yes" or "confirm", the server saves the delivery details. It no longer depends on the model:
  - If the buyer has a saved profile, it saves those details (SPEC-085).
  - If not, it extracts the details the buyer typed in chat since the order.
- The server rejects an extracted value unless it appears in the buyer's own messages: the name, the last 8 phone digits, and the first part of the address.
- Saving goes through `collect_shipping_info`. That sets the order to `confirmed` and sends the address to the seller on Telegram.
- No log line contains a Telegram bot token.

# Technical Design and Contracts

- `shipping_confirm.extract_shipping_from_chat(user_id, since)`:
  - Reads the buyer's `messages` (role `human`) since the order's `created_at`.
  - Runs a temperature-0 JSON extraction.
  - Validates the result with `_valid_details`.
- `core/logger.py` installs a log record factory that rewrites `/bot<id>:<secret>` to `/bot<redacted>` in each message and its arguments.

# Implementation Files

- `backend/domains/negotiation/shipping_confirm.py`, `backend/core/logger.py`
- `backend/tests/test_shipping_profile.py`, `backend/tests/test_log_redaction.py`
