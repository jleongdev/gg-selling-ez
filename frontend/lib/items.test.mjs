import { describe, expect, test } from "bun:test";

import { conditionLabel } from "./format";
import { effectivePrice, localizedItem, savingsForPrice } from "./items";

test("RM35 public and RM28 authorized show RM7 and 20% savings", () => {
  const item = { price: 35, discounted_price: 28 };
  expect(effectivePrice(item)).toBe(28);
  expect(savingsForPrice(item.price, effectivePrice(item))).toEqual({ amount: 7, fraction: 0.2 });
  expect(item.price).toBe(35);
});

test.each([undefined, null, 0, -1, 35, 36])("unavailable or invalid quote %s shows no savings", (quote) => {
  const item = { price: 35, discounted_price: quote };
  expect(effectivePrice(item)).toBe(35);
  expect(savingsForPrice(item.price, effectivePrice(item))).toBeNull();
});

test("savings preserve sen when subtracting fractional MYR prices", () => {
  expect(savingsForPrice(50, 31.5)).toEqual({ amount: 18.5, fraction: 0.37 });
});

describe("Telegram storefront listing translations", () => {
  const item = {
    name: "Steel bottle",
    description: "Used for one year. Includes original case.",
    condition: "Like New",
    translations: {
      zh: {
        name: "钢制水瓶",
        description: "使用了一年，附原装盒。",
        condition: "Like New",
      },
      ms: {
        name: "Botol keluli",
        description: "Digunakan selama satu tahun. Termasuk kotak asal.",
        condition: "Like New",
      },
    },
  };

  for (const [locale, expected, label] of [
    ["en", item, "Like new"],
    ["zh", item.translations.zh, "几乎全新"],
    ["ms", item.translations.ms, "Seperti baharu"],
  ]) {
    test(`${locale} resolves text and condition from a published Telegram listing`, () => {
      for (const translations of [item.translations, JSON.stringify(item.translations)]) {
        const result = localizedItem({ ...item, translations }, locale);
        expect(result).toEqual({
          name: expected.name,
          description: expected.description,
          condition: expected.condition,
        });
        expect(conditionLabel(result.condition, locale)).toBe(label);
      }
    });
  }
});
