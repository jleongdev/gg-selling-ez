import { describe, expect, test } from "bun:test";

import { conditionLabel } from "./format";
import { localizedItem } from "./items";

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
