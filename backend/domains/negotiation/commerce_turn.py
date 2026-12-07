"""Server-owned replies for buyer offers, checkout, and payment status."""

import re
from uuid import uuid4

from langchain_core.messages import HumanMessage

from core.cache import redis_client
from core.logger import logger
from core.money import positive_myr
from core.stripe_client import MYR_MINIMUM_CHARGE_SEN
from domains.billing import BillingService
from domains.catalog import CatalogService

from .context import pending_discount
from .offer_text import buyer_confirms, buyer_offer
from .shipping_confirm import apply_saved_shipping_on_yes
from .tools.negotiation import evaluate_offer
from .tools.payment import cancel_payment_link, create_checkout_link

_TTL = 3 * 86400
_RELEASE = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) end return 0"
_CHECKOUT = re.compile(r"\b(checkout|pay(?:ment)? link|buy now)\b|付款链接|结账|結帳|pautan bayar", re.I)
_REQUEST_LINK = re.compile(
    r"\b(?:send|generate|give|create|need|want|show)\b.{0,32}\bpay(?:ment)? link\b|"
    r"\bproceed to checkout\b|(?:给我|發給我|生成|发送).{0,10}付款链接|(?:hantar|beri|jana).{0,18}pautan bayar",
    re.I,
)
_DECLINED_CHECKOUT = re.compile(r"\b(?:don['’]t|do not|not yet|no need|jangan|tak mahu)\b|不要|不用|暂不", re.I)
_STATUS = re.compile(
    r"\b(?:i (?:just )?paid|already paid|did (?:i pay|my payment)|payment (?:status|confirmed|successful)|"
    r"order status|has (?:it|my order) shipped|tracking (?:number|status)|where is my (?:order|parcel))\b|"
    r"已付款|付款成功|支付成功|已发货|已發貨|付款状态|物流|sudah bayar|status (?:bayaran|pesanan|penghantaran)",
    re.I,
)
_PRICE = re.compile(
    r"\b(?:best price|lowest price|any discount|how much|what(?:'s| is) the price)\b|最低价|多少钱|harga terbaik|harga berapa",
    re.I,
)
_MODEL_COMMERCE = re.compile(
    r"\b(?:RM|MYR)\s*\d|\d+(?:\.\d+)?\s*(?:ringgit|sen\b|块|塊|元)|https?://[^\s/]*stripe\.com|"
    r"\b\d+(?:\.\d+)?\s*(?:is a deal|works for me)\b|"
    r"\b(?:offer|counter|accept|deal|sell|price|pay|take it|checkout)\b[^\d\n]{0,24}\d|"
    r"\b(?:works for me|deal agreed|final price)\b|成交|接受.{0,8}\d",
    re.I | re.S,
)
_PAYMENT_CLAIM = re.compile(
    r"\b(?:payment|order|parcel|shipment)\b.{0,35}\b(?:received|complete[ds]?|confirmed|processed|successful|shipped|dispatched|delivered)\b|"
    r"\b(?:thank(?:s| you).*pay|paid|shipped|dispatched|delivered|shipping (?:details|address)|tracking number|"
    r"your purchase went through)\b|"
    r"付款成功|支付成功|已付款|已收到.{0,8}(?:付款|款项)|已发货|已發貨|收货地址|"
    r"bayaran.{0,16}(?:diterima|berjaya|disahkan)|sudah bayar|telah dihantar|alamat penghantaran",
    re.I | re.S,
)

_COPY = {
    "reject": (
        "I can’t accept that offer. You can make another offer.",
        "我无法接受这个报价。您可以重新出价。",
        "Saya tidak dapat menerima tawaran itu. Anda boleh membuat tawaran lain.",
    ),
    "hold": (
        "I can’t agree to that price yet. Is that your final offer?",
        "我暂时无法接受这个价格。这是您的最终报价吗？",
        "Saya belum dapat bersetuju dengan harga itu. Adakah itu tawaran terakhir anda?",
    ),
    "offer": (
        "I can offer RM{price:.2f}. Reply yes to confirm.",
        "我可以出价 RM{price:.2f}。回复「是」确认。",
        "Saya boleh menawarkan RM{price:.2f}. Balas ya untuk mengesahkan.",
    ),
    "accept": (
        "I accept RM{price:.2f}. Reply yes for the checkout link.",
        "我接受 RM{price:.2f}。回复「是」获取付款链接。",
        "Saya menerima RM{price:.2f}. Balas ya untuk mendapatkan pautan pembayaran.",
    ),
    "confirm": (
        "Please confirm RM{price:.2f} to get the checkout link.",
        "请确认 RM{price:.2f} 以获取付款链接。",
        "Sahkan RM{price:.2f} untuk mendapatkan pautan pembayaran.",
    ),
    "no_agreement": (
        "There is no confirmed offer to check out. You can send a price offer.",
        "目前没有可结账的已确认报价。您可以出价。",
        "Tiada tawaran yang disahkan untuk pembayaran. Anda boleh membuat tawaran.",
    ),
    "select_item": (
        "Open a listing before making an offer or requesting checkout.",
        "请先打开商品页面，再出价或请求结账。",
        "Buka penyenaraian sebelum membuat tawaran atau meminta pembayaran.",
    ),
    "checkout_wait": ("Checkout can wait.", "可以稍后再结账。", "Pembayaran boleh dibuat kemudian."),
    "unavailable": (
        "I can’t verify a price for this item right now.",
        "目前无法核实此商品的价格。",
        "Saya tidak dapat mengesahkan harga barang ini buat masa ini.",
    ),
    "busy": (
        "Your previous request is still processing. Please wait a moment.",
        "您的上一条请求仍在处理中，请稍候。",
        "Permintaan anda sebelum ini masih diproses. Sila tunggu sebentar.",
    ),
    "link": ("Pay RM{price:.2f}", "支付 RM{price:.2f}", "Bayar RM{price:.2f}"),
    "awaiting": (
        "Use the checkout link to pay. Payment is still pending.",
        "请使用付款链接付款。目前尚未确认付款。",
        "Gunakan pautan pembayaran untuk membayar. Bayaran masih belum disahkan.",
    ),
    "link_failed": (
        "I couldn’t create the checkout link. You can ask me to retry.",
        "无法创建付款链接。您可以让我重试。",
        "Saya tidak dapat menjana pautan pembayaran. Anda boleh meminta saya mencuba semula.",
    ),
    "provider_amount": (
        "The payment provider cannot process this amount.",
        "付款服务无法处理此金额。",
        "Penyedia pembayaran tidak dapat memproses jumlah ini.",
    ),
    "no_payment": (
        "I haven’t verified a completed payment for this item.",
        "目前尚未核实此商品已付款。",
        "Saya belum dapat mengesahkan bayaran bagi barang ini.",
    ),
    "paid": (
        "Payment is confirmed. The order has not shipped yet.",
        "付款已确认，订单尚未发货。",
        "Bayaran telah disahkan. Pesanan belum dihantar.",
    ),
    "shipped": ("Your order has shipped.", "您的订单已发货。", "Pesanan anda telah dihantar."),
    "delivered": ("Your order has been delivered.", "您的订单已送达。", "Pesanan anda telah diterima."),
    "saved": (
        "Your delivery details have been saved.",
        "您的收货信息已保存。",
        "Butiran penghantaran anda telah disimpan.",
    ),
    "listed": (
        "The current price is RM{price:.2f}. You can make an offer.",
        "当前价格为 RM{price:.2f}。您可以出价。",
        "Harga semasa ialah RM{price:.2f}. Anda boleh membuat tawaran.",
    ),
}


def _reply(lang, key, **fields):
    return _COPY[key][{"en": 0, "zh": 1, "ms": 2}.get(lang, 0)].format(**fields)


def _status_reply(lang, order):
    if not order:
        return _reply(lang, "no_payment")
    status = order["status"]
    return _reply(lang, status if status in ("shipped", "delivered") else "paid")


def _verified_order(user_id, item_id):
    if not item_id:
        return None
    try:
        return BillingService.verified_order_for_item(user_id, item_id)
    except Exception:
        logger.exception("Could not verify a buyer order for item %s", item_id)
        return None


def commerce_reply(user_id: str, item_id: str | None, text: str, lang: str) -> str | None:
    offer = buyer_offer(text, require_intent=True)
    confirms = buyer_confirms(text, offer or 0)
    checkout = bool(_CHECKOUT.search(text))
    price_question = bool(_PRICE.search(text))
    if checkout and _DECLINED_CHECKOUT.search(text):
        return _reply(lang, "checkout_wait")
    if not item_id:
        return _reply(lang, "select_item") if offer is not None or checkout else None
    if _STATUS.search(text):
        return _status_reply(lang, _verified_order(user_id, item_id))
    cancel = text.strip().lower() in {"cancel", "取消", "batal", "cancel payment link"}
    if offer is None and not (confirms or checkout or price_question or cancel):
        return None

    lock_key = f"negotiation:commerce-turn:{user_id}:{item_id}"
    token = uuid4().hex
    if not redis_client.set(lock_key, token, nx=True, ex=120):
        return _reply(lang, "busy")
    try:
        return _priced_reply(user_id, item_id, text, lang, offer, confirms, checkout, cancel)
    finally:
        redis_client.eval(_RELEASE, 1, lock_key, token)


def _priced_reply(user_id, item_id, text, lang, offer, confirms, checkout, cancel):
    key = f"negotiation:checkout-offer:{user_id}:{item_id}"
    if cancel:
        redis_client.delete(key)
        return cancel_payment_link.func(item_id)
    item = CatalogService.get_live_item_with_floor_price(item_id)
    if not item or item.get("status") != "available":
        order = _verified_order(user_id, item_id)
        if order:
            if (
                confirms
                and order["status"] == "pending_info"
                and apply_saved_shipping_on_yes(user_id, item_id, text, order_id=str(order["id"]))
            ):
                return _reply(lang, "saved")
            return _status_reply(lang, order)
        return _reply(lang, "unavailable")
    try:
        listed, floor = CatalogService.price_limits(item)
        standing = BillingService.get_active_negotiated_price(user_id, item_id)
        current = positive_myr(standing) if standing is not None else listed
        if not floor <= current <= listed:
            current = listed
    except ValueError:
        return _reply(lang, "unavailable")

    confirmation_price = redis_client.get(key)
    pending = BillingService.get_pending_payment(user_id, item_id)
    valid_pending = pending and positive_myr(pending["agreed_price"]) == current
    can_confirm = (confirmation_price and positive_myr(confirmation_price) == current) or valid_pending
    if can_confirm and ((confirms and (offer is None or offer == current)) or (checkout and offer is None)):
        if checkout and not confirms and not valid_pending and not _REQUEST_LINK.search(text):
            return _reply(lang, "confirm", price=current)
        return _checkout_reply(item_id, user_id, current, lang)

    if offer is None:
        return _reply(lang, "no_agreement" if confirms or checkout else "listed", price=current)

    outcome = evaluate_offer.func(item_id, float(offer), messages=[HumanMessage(text)]).partition(":")[0]
    if outcome == "REJECT_FLOOR":
        return _reply(lang, "reject")
    if outcome == "HOLD":
        return _reply(lang, "hold")
    if outcome not in ("ACCEPT", "COUNTER"):
        return _reply(lang, "unavailable")
    committed = pending_discount.get()
    price = positive_myr(committed) if committed is not None else listed
    if not floor <= price <= listed:
        pending_discount.set(None)
        return _reply(lang, "unavailable")
    redis_client.setex(key, _TTL, str(price))
    if confirms and buyer_confirms(text, price):
        return _checkout_reply(item_id, user_id, price, lang)
    return _reply(lang, "accept" if outcome == "ACCEPT" else "offer", price=price)


def _checkout_reply(item_id, user_id, price, lang):
    result = create_checkout_link.func(item_id, float(price), messages=[HumanMessage("yes")])
    payment = BillingService.get_pending_payment(user_id, item_id)
    if payment and positive_myr(payment["agreed_price"]) == price and payment["payment_url"] in result:
        label = _reply(lang, "link", price=price)
        return f"{_reply(lang, 'awaiting')}\n\n[{label}]({payment['payment_url']})"
    if int(price * 100) < MYR_MINIMUM_CHARGE_SEN or "cannot process" in result.lower():
        return _reply(lang, "provider_amount")
    if result.startswith(("Error creating", "Error saving")):
        return _reply(lang, "link_failed")
    return _reply(lang, "unavailable")


def guard_model_reply(text: str, user_id: str, item_id: str | None, lang: str) -> str:
    if _PAYMENT_CLAIM.search(text):
        return _status_reply(lang, _verified_order(user_id, item_id))
    if item_id and _MODEL_COMMERCE.search(text):
        return _reply(lang, "no_agreement")
    return text
