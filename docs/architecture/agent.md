# AI Agent Architecture

The AI negotiation agent and multimodal listing analyzer run inside `backend/domains/negotiation/`.
All model calls route to **ILMU AI Cloud** (`https://api.ilmu.ai/v1`) through `ChatOpenAI`.

---

## 1. Model Configuration (`llm_factory.py`)

- **Chat and Tool Calling:** `ILMU_MODEL` (default `ilmu-v3.1`).
- **Vision and Listing Analysis:** `ILMU_VISION_MODEL` (default `ilmu-vision-v1.3`).
- **Authentication:** `ILMU_API_KEY` and `ILMU_BASE_URL` (`https://api.ilmu.ai/v1`), injected via Infisical `/Backend`.
- **Concurrency and Bounds:** `llm_session()` pins `ProviderInfo(provider="cloud_ilmu", ...)` in a `ContextVar` and limits concurrent turns with an `asyncio.Semaphore` (`ILMU_MAX_CONCURRENCY`), bounded retries (`ILMU_MAX_RETRIES`), and request timeout (`ILMU_REQUEST_TIMEOUT`).

---

## 2. Unified ReAct Negotiation Agent (`bot.py`)

Each buyer message runs through a single LangGraph ReAct agent (`create_react_agent`) with direct access to domain tools:

- **Catalog:** `get_item_info`, `search_items`, `list_all_items`
- **Negotiation Guardrails:** `evaluate_offer`, `assess_discount_eligibility`
- **Checkout and Orders:** `create_checkout_link`, `cancel_payment_link`, `collect_shipping_info`, `check_user_orders`
- **External and Escalation:** `web_search`, `transfer_to_human`

### Price Floor Protection
- `min_price` is never included in system prompts or client API responses.
- `evaluate_offer` reads `min_price` on the server, enforces the monotonic negotiation ratchet (RM5 steps, never moves upward), and returns an explicit action (`ACCEPT`, `ACCEPT_FLOOR`, `COUNTER`, `HOLD`, or `REJECT_FLOOR`).
- `sanitize_payment_links` ensures only server-issued Stripe Checkout URLs leave the agent.

---

## 3. Multimodal Listing Analysis (`tools/image_analyzer.py`)

- Accepts up to 4 item photos encoded as base64 `image_url` blocks (standard OpenAI multimodal format).
- Calls `ilmu-vision-v1.3` to generate a 3-language draft (English, Bahasa Melayu, Simplified Chinese) with title, description, condition, and category.
- Reused by both the admin console and Jackson's Telegram Seller Bot.
