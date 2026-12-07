import { afterEach, expect, test } from "bun:test";
import process from "node:process";
import { GET } from "../app/items/[id]/telegram/route";

const nodeEnv = process.env.NODE_ENV;
const id = "07eb8048-e89a-491b-b33b-d63bc4b203d4";
const path = `/items/${id}`;

afterEach(() => {
  if (nodeEnv === undefined) delete process.env.NODE_ENV;
  else process.env.NODE_ENV = nodeEnv;
});

function openLink(host) {
  // Next can normalize the request URL's host. The Host header carries the
  // loopback address and port used by the browser.
  const request = new globalThis.Request(`http://localhost${path}/telegram`, {
    headers: { host },
  });
  return GET(request, { params: Promise.resolve({ id }) });
}

test.each([3000, 3001])("Telegram links redirect to localhost on port %i", async (port) => {
  process.env.NODE_ENV = "development";
  const response = await openLink(`127.0.0.1:${port}`);
  expect(response.status).toBe(307);
  expect(response.headers.get("location")).toBe(`http://localhost:${port}${path}`);
});

test.each(["shop.example", "127.0.0.1:99999"])("development redirect rejects host %s", async (host) => {
  process.env.NODE_ENV = "development";
  expect((await openLink(host)).status).toBe(404);
});

test("the loopback redirect is unavailable in production", async () => {
  process.env.NODE_ENV = "production";
  expect((await openLink("127.0.0.1:3000")).status).toBe(404);
});
