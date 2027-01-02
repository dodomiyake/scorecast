const test = require("node:test");
const assert = require("node:assert");

const match = (code, home, away, status, hg, ag) => ({
  competition: { code }, utcDate: "2027-01-02T15:00:00Z", status,
  homeTeam: { name: home, shortName: null }, awayTeam: { name: away, shortName: null },
  score: { fullTime: { home: hg, away: ag } },
});

function load() {
  delete require.cache[require.resolve("../api/scores.js")];
  return require("../api/scores.js");
}
async function call(handler, url = "/api/scores") {
  const out = { headers: {} };
  await handler({ url }, {
    setHeader: (k, v) => { out.headers[k] = v; },
    status(c) { out.code = c; return this; },
    json(b) { out.body = b; },
  });
  return out;
}

test("trims to covered leagues and never returns the key", async (t) => {
  process.env.FOOTBALL_DATA_API_KEY = "secret-key";
  let sent;
  t.mock.method(global, "fetch", async (url, o) => {
    sent = o.headers["X-Auth-Token"];
    return { ok: true, json: async () => ({ matches: [
      match("PL", "Arsenal FC", "Chelsea FC", "FINISHED", 2, 1), match("WC", "A", "B", "FINISHED", 0, 0)] }) };
  });
  const r = await call(load());
  assert.equal(sent, "secret-key");
  assert.deepEqual(r.body.matches.map((m) => [m.div, m.hg, m.ag]), [["E0", 2, 1]]);
  assert.ok(!JSON.stringify(r).includes("secret-key"));
});

test("a second request inside a minute does not call the provider", async (t) => {
  const f = t.mock.method(global, "fetch", async () => ({ ok: true, json: async () => ({ matches: [] }) }));
  const h = load();
  await call(h); await call(h);
  assert.equal(f.mock.callCount(), 1);
});

test("query strings, outages and a missing key are all contained", async (t) => {
  const f = t.mock.method(global, "fetch", async () => ({ ok: false, status: 429 }));
  t.mock.method(console, "error", () => {});
  const h = load();
  assert.equal((await call(h, "/api/scores?x=1")).code, 400);
  assert.equal(f.mock.callCount(), 0);
  const r = await call(h);
  assert.equal(r.body.ok, false);
  assert.match(r.headers["Cache-Control"], /s-maxage=60/);
  delete process.env.FOOTBALL_DATA_API_KEY;
  assert.equal((await call(load())).body.reason, "not configured");
});
