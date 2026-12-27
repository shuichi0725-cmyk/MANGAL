import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("cloudflare:email", () => ({ EmailMessage: class {} }));

// 転送の表の読み直し(2026-12-27)。 KV と R2 は入れ物だけ真似る。 時計は手で進める。
const MIN = 60 * 1000;
let table, kvReads, kvDown, serve;

const env = {
  REDIRECTS: {
    async get() {
      kvReads++;
      if (kvDown) throw new Error("KV down");
      return JSON.stringify(table);
    },
  },
  BUCKET: {
    async get(key) {
      if (key === "manga/now.html") return { body: "NOW", httpEtag: '"e"' };
      return key === "404.html" ? { body: "NF" } : null;
    },
  },
};
const get = async (path) => {
  const r = await serve.fetch(new Request("https://mangal-db.com" + path), env, { waitUntil() {} });
  return [r.status, r.headers.get("location")];
};

beforeEach(async () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-12-27T10:00:00Z"));
  vi.stubGlobal("caches", { default: { match: async () => undefined, put: async () => {} } });
  table = { "/manga/old-1": "/manga/now" };
  kvReads = 0;
  kvDown = false;
  vi.resetModules(); // 控えはモジュールの変数 = 毎回まっさらにする
  serve = (await import("./r2-serve.js")).default;
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});
const later = (ms) => vi.setSystemTime(Date.now() + ms);

describe("転送の表: 404 を返す直前の読み直し", () => {
  it("公開の直後に足された転送が、控えの6時間を待たずに効く", async () => {
    expect(await get("/manga/old-1")).toEqual([301, "https://mangal-db.com/manga/now"]);
    table = { ...table, "/author/nerima": "/author/nerimajimu" }; // 週次で表が新しくなった
    later(6 * MIN);
    expect(await get("/author/nerima")).toEqual([301, "https://mangal-db.com/author/nerimajimu"]);
    expect(kvReads).toBe(2);
    expect(await get("/manga/old-1")).toEqual([301, "https://mangal-db.com/manga/now"]);
    expect(kvReads).toBe(2);
  });
  it("無い頁を続けて叩かれても、表を読むのは5分に1回まで", async () => {
    for (let i = 0; i < 20; i++) expect((await get(`/manga/nothing-${i}`))[0]).toBe(404);
    expect(kvReads).toBe(1);
    later(6 * MIN);
    for (let i = 0; i < 20; i++) expect((await get(`/manga/nothing-${i}`))[0]).toBe(404);
    expect(kvReads).toBe(2);
  });
  it("在る頁と、部品・画像の404では読み直さない", async () => {
    expect((await get("/manga/now"))[0]).toBe(200);
    later(60 * MIN);
    expect((await get("/manga/now"))[0]).toBe(200);
    expect((await get("/_next/static/chunks/gone.js"))[0]).toBe(404);
    expect((await get("/no-image.png"))[0]).toBe(404);
    expect(kvReads).toBe(1);
  });
  it("読み直しに失敗しても、前の控えで動き続ける", async () => {
    expect((await get("/manga/old-1"))[0]).toBe(301);
    kvDown = true;
    later(10 * MIN);
    expect((await get("/manga/nothing"))[0]).toBe(404);
    expect(await get("/manga/old-1")).toEqual([301, "https://mangal-db.com/manga/now"]);
  });
});
