#!/usr/bin/env node
/* global URL, console, process */
// Fail when user-facing text in the storefront skips the i18n dictionary.
//
// Parses every .ts/.tsx file under app/, components/, hooks/ and lib/ with
// the TypeScript compiler and reports:
//   1. JSX text that contains letters, e.g. <p>Loading…</p>.
//   2. String and template literals that read like prose (a space between
//      letters, or a capitalised word) where they can reach the screen:
//      JSX expressions, text attributes (placeholder, title, alt, aria-*),
//      and arguments or object values outside the ignored contexts below.
// Text inside t("…"), imports, class names, URLs, comparisons, and type
// positions is ignored. Mark a deliberate exception with a comment on the
// line above or the same line: `// i18n-ignore: <reason>`.
//
// Also checks that every locale dictionary has the same keys as English.
//
// Usage: node scripts/check-i18n.mjs   (exit 1 on any finding)

import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import ts from "typescript";

const ROOT = new URL("..", import.meta.url).pathname;
const DIRS = ["app", "components", "hooks", "lib"];
const SKIP_FILES = new Set(["lib/i18n.tsx"]);

const TEXT_ATTRS = new Set([
  "placeholder",
  "title",
  "alt",
  "label",
  "aria-label",
  "aria-description",
  "aria-placeholder",
  "aria-roledescription",
  "aria-valuetext",
]);
const NON_TEXT_ATTRS = new Set([
  "className",
  "href",
  "src",
  "id",
  "key",
  "type",
  "role",
  "name",
  "autoComplete",
  "inputMode",
  "pattern",
  "rel",
  "target",
  "method",
  "action",
  "htmlFor",
  "lang",
  "dir",
  "sizes",
  "style",
  "data-testid",
]);
// Object keys whose string values never reach the screen.
const NON_TEXT_KEYS = new Set([
  "className",
  "href",
  "src",
  "method",
  "credentials",
  "headers",
  "id",
  "key",
  "type",
  "kind",
  "role",
  "color",
  "variant",
  "status",
  "mode",
  "cache",
  "redirect",
  "behavior",
  "block",
  "inline",
  "queryKey",
  "Content-Type",
  "Accept",
]);
// Calls whose string arguments are not user-facing.
const NON_TEXT_CALLS = new Set([
  "t",
  "translate",
  "fetch",
  "api",
  "console.log",
  "console.warn",
  "console.error",
  "console.info",
  "console.debug",
  "router.push",
  "router.replace",
  "redirect",
  "useSearchParams",
  "searchParams.get",
  "params.get",
  "localStorage.getItem",
  "localStorage.setItem",
  "window.localStorage.getItem",
  "window.localStorage.setItem",
  "document.cookie.split",
  "encodeURIComponent",
  "decodeURIComponent",
  "addEventListener",
  "removeEventListener",
  "window.addEventListener",
  "window.removeEventListener",
  "document.addEventListener",
  "document.removeEventListener",
  "new EventSource",
  "new URL",
  "new URLSearchParams",
  "Intl.NumberFormat",
  "toLocaleDateString",
  "toLocaleString",
  "split",
  "replace",
  "startsWith",
  "endsWith",
  "includes",
  "indexOf",
  "padStart",
  "join",
  "match",
  "test",
  "querySelector",
  "getElementById",
  "setAttribute",
  "createElement",
  "postMessage",
]);

function walk(dir, out = []) {
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) walk(full, out);
    else if (/\.(tsx?|jsx?)$/.test(name) && !/\.d\.ts$/.test(name)) out.push(full);
  }
  return out;
}

// Reads like prose: two letters around a space, or a capitalised word.
function looksLikeText(value) {
  const v = value.trim();
  if (!/\p{L}{2}/u.test(v)) return false;
  if (/^(https?:|mailto:|tel:|\/|#|\.\/|@\/)/.test(v)) return false; // URLs and paths
  if (/^[\w.-]+\.(png|jpe?g|svg|webp|ico|css|json)$/i.test(v)) return false;
  if (/^[a-z0-9_.:\-[\]/]+$/.test(v)) return false; // identifiers, keys, tokens
  if (/^[a-z][a-zA-Z0-9]*$/.test(v)) return false; // camelCase
  if (/^[A-Z0-9_]+$/.test(v)) return false; // CONSTANTS
  if (/^[a-z-]+\s[a-z-:\s/[\]().]+$/.test(v) && /(^|\s)(flex|grid|text-|bg-|border|px-|py-|p-|m[xytrbl]?-|w-|h-|gap-|rounded|font-|items-|justify-|hidden|block|inline|absolute|relative)/.test(v)) {
    return false; // Tailwind class lists
  }
  return /\p{L}\s+\p{L}/u.test(v) || /^\p{Lu}\p{Ll}/u.test(v) || /[.!?…:]$/.test(v) || /\p{Script=Han}/u.test(v);
}

function calleeName(expr) {
  if (ts.isIdentifier(expr)) return expr.text;
  if (ts.isPropertyAccessExpression(expr)) {
    const left = calleeName(expr.expression);
    return left ? `${left}.${expr.name.text}` : expr.name.text;
  }
  return "";
}

function hasIgnoreComment(source, node) {
  const { line } = source.getLineAndCharacterOfPosition(node.getStart(source));
  const lines = source.text.split("\n");
  return [lines[line], lines[line - 1]].some((l) => l && /i18n-ignore/.test(l));
}

// Is this literal in a position where it cannot reach the screen?
function inIgnoredContext(node) {
  let child = node;
  let parent = node.parent;
  while (parent) {
    if (ts.isImportDeclaration(parent) || ts.isExportDeclaration(parent)) return true;
    if (ts.isTypeNode(parent) || ts.isTypeAliasDeclaration(parent) || ts.isInterfaceDeclaration(parent)) return true;
    if (ts.isLiteralTypeNode?.(parent)) return true;
    if (ts.isCaseClause(parent) && parent.expression === child) return true;
    if (ts.isElementAccessExpression(parent) && parent.argumentExpression === child) return true;
    if (ts.isBinaryExpression(parent)) {
      const op = parent.operatorToken.kind;
      if (
        [
          ts.SyntaxKind.EqualsEqualsEqualsToken,
          ts.SyntaxKind.ExclamationEqualsEqualsToken,
          ts.SyntaxKind.EqualsEqualsToken,
          ts.SyntaxKind.ExclamationEqualsToken,
          ts.SyntaxKind.InKeyword,
        ].includes(op)
      ) {
        return true;
      }
    }
    if (ts.isPropertyAssignment(parent) && parent.name === child) return true; // object key
    if (ts.isPropertyAssignment(parent) && parent.initializer === child) {
      const key = parent.name.getText().replace(/['"]/g, "");
      if (NON_TEXT_KEYS.has(key)) return true;
    }
    if (ts.isJsxAttribute(parent)) {
      const name = parent.name.getText();
      if (TEXT_ATTRS.has(name)) return false;
      if (NON_TEXT_ATTRS.has(name) || name.startsWith("data-") || name.startsWith("on")) return true;
      return false;
    }
    if (ts.isCallExpression(parent) || ts.isNewExpression(parent)) {
      const name = calleeName(parent.expression);
      const short = name.split(".").pop();
      const prefixed = ts.isNewExpression(parent) ? `new ${name}` : name;
      if (NON_TEXT_CALLS.has(name) || NON_TEXT_CALLS.has(prefixed) || NON_TEXT_CALLS.has(short)) return true;
      if (/^(cn|clsx|classNames|twMerge)$/.test(name)) return true;
    }
    if (ts.isTaggedTemplateExpression(parent)) return true;
    // Directives such as "use client".
    if (ts.isExpressionStatement(parent) && ts.isSourceFile(parent.parent)) return true;
    // Stop climbing at statement level.
    if (ts.isStatement(parent) && !ts.isBlock(parent)) break;
    child = parent;
    parent = parent.parent;
  }
  return false;
}

const findings = [];

for (const dir of DIRS) {
  let files = [];
  try {
    files = walk(join(ROOT, dir));
  } catch {
    continue;
  }
  for (const file of files) {
    const rel = relative(ROOT, file);
    if (SKIP_FILES.has(rel)) continue;
    const text = readFileSync(file, "utf8");
    const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);

    const report = (node, value) => {
      if (hasIgnoreComment(source, node)) return;
      const { line } = source.getLineAndCharacterOfPosition(node.getStart(source));
      findings.push(`${rel}:${line + 1}  ${JSON.stringify(value.trim().replace(/\s+/g, " ").slice(0, 90))}`);
    };

    const visit = (node) => {
      if (ts.isJsxText(node)) {
        const value = node.getText(source);
        if (/\p{L}/u.test(value)) report(node, value);
      } else if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) {
        if (looksLikeText(node.text) && !inIgnoredContext(node)) report(node, node.text);
      } else if (ts.isTemplateExpression(node)) {
        const raw = [node.head.text, ...node.templateSpans.map((s) => s.literal.text)].join(" ");
        if (looksLikeText(raw) && !inIgnoredContext(node)) report(node, node.getText(source));
      }
      ts.forEachChild(node, visit);
    };
    visit(source);
  }
}

// Every locale must define every English key.
const i18nSource = readFileSync(join(ROOT, "lib/i18n.tsx"), "utf8");
const dicts = {};
for (const match of i18nSource.matchAll(/const (en|ms|zh)(?:: Dictionary)? = \{([\s\S]*?)\n\};/g)) {
  dicts[match[1]] = new Set([...match[2].matchAll(/^\s+"([\w.]+)":/gm)].map((m) => m[1]));
}
for (const locale of ["ms", "zh"]) {
  for (const key of dicts.en ?? []) {
    if (!dicts[locale]?.has(key)) findings.push(`lib/i18n.tsx  ${locale} is missing "${key}"`);
  }
}

if (findings.length) {
  console.error(`Untranslated text (${findings.length}). Use t("…") from lib/i18n.tsx, or mark with // i18n-ignore: <reason>\n`);
  for (const f of findings) console.error(`  ${f}`);
  process.exitCode = 1;
} else {
  console.log("i18n: every user-facing string goes through t().");
}
