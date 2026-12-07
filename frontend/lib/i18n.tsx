"use client";

// Storefront i18n (SPEC-088). English, Malay and Chinese, matching the three
// languages every listing is drafted in. No routing: the choice lives in
// localStorage, sets <html lang>, and re-renders listings in place.
//
//   const { t, locale, setLocale } = useI18n();
//   t("browse.title");
//   t("item.buyNowPrice", { price: "RM89.00" });

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

export const LOCALES = ["en", "ms", "zh"] as const;
export type Locale = (typeof LOCALES)[number];

export const LOCALE_LABELS: Record<Locale, { short: string; name: string }> = {
  en: { short: "EN", name: "English" },
  ms: { short: "BM", name: "Bahasa Melayu" },
  zh: { short: "中文", name: "中文" },
};

// Intl tags for dates.
export const INTL_LOCALE: Record<Locale, string> = { en: "en-MY", ms: "ms-MY", zh: "zh-CN" };

const en = {
  // Header and footer
  "nav.home": "gg-selling-ez home",
  "nav.browse": "Browse",
  "nav.signIn": "Sign in",
  "nav.register": "Register",
  "nav.profile": "Your profile",
  "nav.signOut": "Sign out",
  "nav.language": "Language",
  "footer.tagline": "— second-hand items, negotiated by AI. Demo build for the ILMU Hackathon.",

  // Toasts
  "toast.signedOut": "Signed out",
  "toast.signedOutBody": "You have signed out of gg-selling-ez.",
  "toast.signedOutLocal": "Signed out on this browser",
  "toast.signedOutLocalBody": "We couldn't reach the server. Sign in again to end other sessions.",
  "toast.dismiss": "Dismiss notification",
  "toast.region": "Notifications",

  // Landing
  "home.title": "Buy and sell second-hand items, negotiated by AI",
  "home.lead":
    "gg-selling-ez connects buyers with AI-powered sellers who haggle in real time, so every deal feels fair and effortless. Browse the catalogue, chat with a seller, and pay securely with Stripe. No endless back-and-forth — just quick, honest offers.",
  "home.video": "Demo video coming soon",
  "home.startTitle": "Start Selling or Start Buying",
  "home.sellTitle": "Start Selling",
  "home.sellBody": "List your items through our Telegram bot and let the AI handle the haggling.",
  "home.sellCta": "Start Selling on Telegram",
  "home.buyTitle": "Start Buying",
  "home.buyBody": "Browse the catalogue, then sign in when you want to negotiate a price.",
  "home.buyCta": "Start Buying",

  // Catalog
  "browse.title": "Browse items",
  "browse.lead": "Second-hand listings. Chat with a sales agent to negotiate a price.",
  "browse.refreshing": "Refreshing…",
  "browse.loading": "Loading items…",
  "browse.loadError": "Could not load items",
  "browse.search": "Search",
  "browse.searchPlaceholder": "Search item descriptions",
  "browse.status": "Status",
  "browse.all": "All items",
  "browse.available": "Available",
  "browse.sold": "Sold",
  "browse.empty": "No items found",
  "browse.emptyBody": "Items appear here once sellers list them through the Telegram bot.",
  "card.noPhoto": "No photo",
  "card.soldBy": "Sold by {name}",
  "card.consignment": "Consignment item",

  // Item page
  "item.back": "Back to catalog",
  "item.listed": "Listed {date}",
  "item.sold": "Sold",
  "item.description": "Description",
  "item.noDescription": "No description provided.",
  "item.seller": "Seller",
  "item.anonymousSeller": "Anonymous seller",
  "item.soldClosed": "Sold — negotiation closed",
  "item.startingCheckout": "Starting checkout…",
  "item.buyNowPrice": "Buy now · {price}",
  "item.negotiate": "Negotiate with sales agent",
  "item.loading": "Loading item…",
  "item.notFound": "This item does not exist.",

  // Chat
  "chat.backToItem": "Back to item",
  "chat.loadError": "This item could not be loaded.",
  "chat.signInTitle": "Sign in to negotiate",
  "chat.signInBody":
    "The sales agent needs to know who it is talking to. Sign in or create an account to chat about this item.",
  "chat.humanTakeover": "A human seller has taken over",
  "chat.listedNegotiating": "Listed {price} · negotiating with the sales agent",
  "chat.currentPrice": "Current price",
  "chat.starting": "Starting…",
  "chat.buyNow": "Buy now",
  "chat.loadingOlder": "Loading…",
  "chat.loadOlder": "Load older messages",
  "chat.empty": "Ask the sales agent anything about this item, or send an offer. It replies in English, Malay or Chinese.",
  "chat.you": "You",
  "chat.agent": "Sales agent",
  "chat.typing": "Sales agent is typing…",
  "chat.shipped": "Your order has shipped. Ask here if you have any questions.",
  "chat.confirmed": "Your order is confirmed. The seller is preparing it for shipping.",
  "chat.bought": "You bought this item. Reply here to confirm your delivery details.",
  "chat.soldClosed": "This item is sold — negotiation is closed.",
  "chat.agreedPrice": "Agreed price: {price}",
  "chat.placeholderSold": "This item is sold",
  "chat.placeholderReply": "Reply to the sales agent",
  "chat.placeholderWait": "Wait {seconds}s before the next message",
  "chat.placeholder": "Send a message or an offer, e.g. 40",
  "chat.send": "Send",
  "chat.dealAgreed": "Deal agreed",
  "chat.negotiatedPrice": "Negotiated price",
  "chat.securePayment": "Secure payment by Stripe · link valid for 3 days",
  "chat.trackParcel": "Track your parcel",
  "chat.errTimeout": "The sales agent ran out of time on that reply. Try again.",
  "chat.errSession": "Your session ended. Please sign in again.",
  "chat.errRateSeconds": "Too many messages — try again in {seconds}s.",
  "chat.errRate": "Too many messages. Please wait a moment.",
  "chat.errServer": "The server is unreachable. Please try again.",
  "chat.errOlder": "Could not load older messages.",

  // Shared
  "common.serverUnreachable": "The server is unreachable.",

  // Conditions
  "condition.new": "New",
  "condition.like_new": "Like new",
  "condition.good": "Good",
  "condition.fair": "Fair",
  "condition.poor": "Poor",
};

export type MessageKey = keyof typeof en;
type Dictionary = Record<MessageKey, string>;

const ms: Dictionary = {
  "nav.home": "Laman utama gg-selling-ez",
  "nav.browse": "Layari",
  "nav.signIn": "Log masuk",
  "nav.register": "Daftar",
  "nav.profile": "Profil anda",
  "nav.signOut": "Log keluar",
  "nav.language": "Bahasa",
  "footer.tagline": "— barangan terpakai, dirunding oleh AI. Binaan demo untuk ILMU Hackathon.",

  "toast.signedOut": "Telah log keluar",
  "toast.signedOutBody": "Anda telah log keluar daripada gg-selling-ez.",
  "toast.signedOutLocal": "Log keluar pada pelayar ini",
  "toast.signedOutLocalBody": "Pelayan tidak dapat dihubungi. Log masuk semula untuk menamatkan sesi lain.",
  "toast.dismiss": "Tutup pemberitahuan",
  "toast.region": "Pemberitahuan",

  "home.title": "Beli dan jual barangan terpakai, dirunding oleh AI",
  "home.lead":
    "gg-selling-ez menghubungkan pembeli dengan penjual berkuasa AI yang tawar-menawar secara langsung, supaya setiap urusan terasa adil dan mudah. Layari katalog, berbual dengan penjual dan bayar dengan selamat melalui Stripe. Tiada tawar-menawar tanpa henti — hanya tawaran yang cepat dan jujur.",
  "home.video": "Video demo akan datang",
  "home.startTitle": "Mula Menjual atau Mula Membeli",
  "home.sellTitle": "Mula Menjual",
  "home.sellBody": "Senaraikan barangan anda melalui bot Telegram kami dan biar AI uruskan tawar-menawar.",
  "home.sellCta": "Mula Menjual di Telegram",
  "home.buyTitle": "Mula Membeli",
  "home.buyBody": "Layari katalog, kemudian log masuk apabila anda mahu merunding harga.",
  "home.buyCta": "Mula Membeli",

  "browse.title": "Layari barangan",
  "browse.lead": "Senarai barangan terpakai. Berbual dengan ejen jualan untuk merunding harga.",
  "browse.refreshing": "Menyegar semula…",
  "browse.loading": "Memuatkan barangan…",
  "browse.loadError": "Barangan tidak dapat dimuatkan",
  "browse.search": "Cari",
  "browse.searchPlaceholder": "Cari dalam keterangan barangan",
  "browse.status": "Status",
  "browse.all": "Semua barangan",
  "browse.available": "Tersedia",
  "browse.sold": "Terjual",
  "browse.empty": "Tiada barangan dijumpai",
  "browse.emptyBody": "Barangan dipaparkan di sini selepas penjual menyenaraikannya melalui bot Telegram.",
  "card.noPhoto": "Tiada foto",
  "card.soldBy": "Dijual oleh {name}",
  "card.consignment": "Barangan konsainan",

  "item.back": "Kembali ke katalog",
  "item.listed": "Disenaraikan {date}",
  "item.sold": "Terjual",
  "item.description": "Keterangan",
  "item.noDescription": "Tiada keterangan diberikan.",
  "item.seller": "Penjual",
  "item.anonymousSeller": "Penjual tanpa nama",
  "item.soldClosed": "Terjual — rundingan ditutup",
  "item.startingCheckout": "Memulakan pembayaran…",
  "item.buyNowPrice": "Beli sekarang · {price}",
  "item.negotiate": "Runding dengan ejen jualan",
  "item.loading": "Memuatkan barangan…",
  "item.notFound": "Barangan ini tidak wujud.",

  "chat.backToItem": "Kembali ke barangan",
  "chat.loadError": "Barangan ini tidak dapat dimuatkan.",
  "chat.signInTitle": "Log masuk untuk merunding",
  "chat.signInBody":
    "Ejen jualan perlu tahu siapa yang sedang bercakap dengannya. Log masuk atau buat akaun untuk berbual tentang barangan ini.",
  "chat.humanTakeover": "Penjual sebenar telah mengambil alih",
  "chat.listedNegotiating": "Disenaraikan {price} · berunding dengan ejen jualan",
  "chat.currentPrice": "Harga semasa",
  "chat.starting": "Memulakan…",
  "chat.buyNow": "Beli sekarang",
  "chat.loadingOlder": "Memuatkan…",
  "chat.loadOlder": "Muatkan mesej lama",
  "chat.empty": "Tanya ejen jualan apa-apa tentang barangan ini, atau hantar tawaran. Ia membalas dalam bahasa Inggeris, Melayu atau Cina.",
  "chat.you": "Anda",
  "chat.agent": "Ejen jualan",
  "chat.typing": "Ejen jualan sedang menaip…",
  "chat.shipped": "Pesanan anda telah dihantar. Tanya di sini jika ada soalan.",
  "chat.confirmed": "Pesanan anda telah disahkan. Penjual sedang menyediakannya untuk penghantaran.",
  "chat.bought": "Anda telah membeli barangan ini. Balas di sini untuk mengesahkan butiran penghantaran.",
  "chat.soldClosed": "Barangan ini telah terjual — rundingan ditutup.",
  "chat.agreedPrice": "Harga dipersetujui: {price}",
  "chat.placeholderSold": "Barangan ini telah terjual",
  "chat.placeholderReply": "Balas kepada ejen jualan",
  "chat.placeholderWait": "Tunggu {seconds}s sebelum mesej seterusnya",
  "chat.placeholder": "Hantar mesej atau tawaran, cth. 40",
  "chat.send": "Hantar",
  "chat.dealAgreed": "Perjanjian dicapai",
  "chat.negotiatedPrice": "Harga dirunding",
  "chat.securePayment": "Pembayaran selamat melalui Stripe · pautan sah selama 3 hari",
  "chat.trackParcel": "Jejak bungkusan anda",
  "chat.errTimeout": "Ejen jualan kehabisan masa untuk balasan itu. Cuba lagi.",
  "chat.errSession": "Sesi anda telah tamat. Sila log masuk semula.",
  "chat.errRateSeconds": "Terlalu banyak mesej — cuba lagi dalam {seconds}s.",
  "chat.errRate": "Terlalu banyak mesej. Sila tunggu sebentar.",
  "chat.errServer": "Pelayan tidak dapat dihubungi. Sila cuba lagi.",
  "chat.errOlder": "Mesej lama tidak dapat dimuatkan.",

  "common.serverUnreachable": "Pelayan tidak dapat dihubungi.",

  "condition.new": "Baharu",
  "condition.like_new": "Seperti baharu",
  "condition.good": "Baik",
  "condition.fair": "Sederhana",
  "condition.poor": "Kurang baik",
};

const zh: Dictionary = {
  "nav.home": "gg-selling-ez 首页",
  "nav.browse": "浏览",
  "nav.signIn": "登录",
  "nav.register": "注册",
  "nav.profile": "我的资料",
  "nav.signOut": "退出登录",
  "nav.language": "语言",
  "footer.tagline": "— 二手好物，由 AI 议价。ILMU 黑客松演示版本。",

  "toast.signedOut": "已退出登录",
  "toast.signedOutBody": "你已退出 gg-selling-ez。",
  "toast.signedOutLocal": "已在此浏览器退出登录",
  "toast.signedOutLocalBody": "无法连接服务器。请重新登录以结束其他会话。",
  "toast.dismiss": "关闭通知",
  "toast.region": "通知",

  "home.title": "买卖二手好物，由 AI 帮你议价",
  "home.lead":
    "gg-selling-ez 让买家与 AI 卖家实时议价，让每笔交易都公平又轻松。浏览商品目录，与卖家聊天，并通过 Stripe 安全付款。不用来回拉扯，只有快速、诚实的报价。",
  "home.video": "演示视频即将推出",
  "home.startTitle": "开始卖或开始买",
  "home.sellTitle": "开始卖",
  "home.sellBody": "通过我们的 Telegram 机器人上架商品，让 AI 替你议价。",
  "home.sellCta": "在 Telegram 开始卖",
  "home.buyTitle": "开始买",
  "home.buyBody": "先浏览商品目录，想议价时再登录。",
  "home.buyCta": "开始买",

  "browse.title": "浏览商品",
  "browse.lead": "二手商品列表。与销售代理聊天来议价。",
  "browse.refreshing": "正在刷新…",
  "browse.loading": "正在加载商品…",
  "browse.loadError": "无法加载商品",
  "browse.search": "搜索",
  "browse.searchPlaceholder": "搜索商品描述",
  "browse.status": "状态",
  "browse.all": "全部商品",
  "browse.available": "在售",
  "browse.sold": "已售出",
  "browse.empty": "没有找到商品",
  "browse.emptyBody": "卖家通过 Telegram 机器人上架后，商品会显示在这里。",
  "card.noPhoto": "暂无图片",
  "card.soldBy": "卖家：{name}",
  "card.consignment": "寄卖商品",

  "item.back": "返回商品目录",
  "item.listed": "上架于 {date}",
  "item.sold": "已售出",
  "item.description": "商品描述",
  "item.noDescription": "暂无描述。",
  "item.seller": "卖家",
  "item.anonymousSeller": "匿名卖家",
  "item.soldClosed": "已售出 — 议价已结束",
  "item.startingCheckout": "正在前往付款…",
  "item.buyNowPrice": "立即购买 · {price}",
  "item.negotiate": "与销售代理议价",
  "item.loading": "正在加载商品…",
  "item.notFound": "此商品不存在。",

  "chat.backToItem": "返回商品",
  "chat.loadError": "无法加载此商品。",
  "chat.signInTitle": "登录后即可议价",
  "chat.signInBody": "销售代理需要知道在和谁对话。请登录或注册账号，就这件商品开始聊天。",
  "chat.humanTakeover": "真人卖家已接手对话",
  "chat.listedNegotiating": "标价 {price} · 正在与销售代理议价",
  "chat.currentPrice": "当前价格",
  "chat.starting": "正在开始…",
  "chat.buyNow": "立即购买",
  "chat.loadingOlder": "正在加载…",
  "chat.loadOlder": "加载更早的消息",
  "chat.empty": "可以向销售代理询问这件商品的任何问题，或直接出价。它会用英文、马来文或中文回复。",
  "chat.you": "你",
  "chat.agent": "销售代理",
  "chat.typing": "销售代理正在输入…",
  "chat.shipped": "你的订单已发货。如有疑问，请在这里提问。",
  "chat.confirmed": "你的订单已确认，卖家正在准备发货。",
  "chat.bought": "你已购买此商品。请在这里回复以确认收货信息。",
  "chat.soldClosed": "此商品已售出 — 议价已结束。",
  "chat.agreedPrice": "成交价：{price}",
  "chat.placeholderSold": "此商品已售出",
  "chat.placeholderReply": "回复销售代理",
  "chat.placeholderWait": "请等待 {seconds} 秒后再发送",
  "chat.placeholder": "发送消息或出价，例如 40",
  "chat.send": "发送",
  "chat.dealAgreed": "已达成交易",
  "chat.negotiatedPrice": "议定价格",
  "chat.securePayment": "由 Stripe 安全付款 · 链接 3 天内有效",
  "chat.trackParcel": "查看物流",
  "chat.errTimeout": "销售代理回复超时，请重试。",
  "chat.errSession": "你的会话已结束，请重新登录。",
  "chat.errRateSeconds": "消息过多 — 请在 {seconds} 秒后重试。",
  "chat.errRate": "消息过多，请稍候。",
  "chat.errServer": "无法连接服务器，请重试。",
  "chat.errOlder": "无法加载更早的消息。",

  "common.serverUnreachable": "无法连接服务器。",

  "condition.new": "全新",
  "condition.like_new": "几乎全新",
  "condition.good": "良好",
  "condition.fair": "一般",
  "condition.poor": "较差",
};

const DICTIONARIES: Record<Locale, Dictionary> = { en, ms, zh };
const STORAGE_KEY = "gg-locale";

export function translate(locale: Locale, key: MessageKey, vars?: Record<string, string | number>): string {
  const template = DICTIONARIES[locale][key] ?? en[key];
  if (!vars) return template;
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in vars ? String(vars[name]) : match,
  );
}

interface I18nApi {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: (key: MessageKey, vars?: Record<string, string | number>) => string;
}

const I18nContext = createContext<I18nApi | null>(null);

function isLocale(value: unknown): value is Locale {
  return typeof value === "string" && (LOCALES as readonly string[]).includes(value);
}

export function I18nProvider({ children }: { children: React.ReactNode }) {
  // The server renders English; the saved choice applies after mount.
  const [locale, setLocaleState] = useState<Locale>("en");

  useEffect(() => {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (isLocale(saved)) {
      setLocaleState(saved);
      return;
    }
    const browser = navigator.language.toLowerCase();
    if (browser.startsWith("ms") || browser.startsWith("id")) setLocaleState("ms");
    else if (browser.startsWith("zh")) setLocaleState("zh");
  }, []);

  useEffect(() => {
    document.documentElement.lang = locale === "zh" ? "zh-Hans" : locale;
  }, [locale]);

  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next);
    window.localStorage.setItem(STORAGE_KEY, next);
  }, []);

  const t = useCallback(
    (key: MessageKey, vars?: Record<string, string | number>) => translate(locale, key, vars),
    [locale],
  );

  const api = useMemo(() => ({ locale, setLocale, t }), [locale, setLocale, t]);
  return <I18nContext.Provider value={api}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nApi {
  const context = useContext(I18nContext);
  if (!context) throw new Error("useI18n must be used inside I18nProvider");
  return context;
}
