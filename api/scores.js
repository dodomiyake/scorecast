// Same-day scores from football-data.org, trimmed to what the page needs.
//
// The key stays here on the server. Responses are shared through Vercel's edge
// cache for a minute, so visitor numbers do not change how often the provider
// is called (the free plan allows 10 calls a minute).
//
// Needs the environment variable FOOTBALL_DATA_API_KEY.

const DIVS = { PL: "E0", ELC: "E1", BL1: "D1", FL1: "F1", DED: "N1", PD: "SP1", SA: "I1", PPL: "P1" };
const TTL_MS = 60 * 1000;

let last = null; // { at, body } — survives while the instance is warm

const day = (ms) => new Date(ms).toISOString().slice(0, 10);

function trim(data) {
  return (data.matches || [])
    .filter((m) => DIVS[m.competition && m.competition.code] && m.homeTeam && m.awayTeam && m.utcDate)
    .map((m) => {
      const ft = (m.score && m.score.fullTime) || {};
      const num = (v) => (Number.isInteger(v) ? v : null);
      return {
        div: DIVS[m.competition.code],
        utc: m.utcDate,
        status: m.status,
        home: [m.homeTeam.name, m.homeTeam.shortName].filter(Boolean).join(" "),
        away: [m.awayTeam.name, m.awayTeam.shortName].filter(Boolean).join(" "),
        hg: num(ft.home),
        ag: num(ft.away),
      };
    });
}

module.exports = async function handler(req, res) {
  const send = (body) => {
    // Failures are 200s too: only then does the edge cache hold them, which
    // stops an outage or a missing key turning into a call per visitor.
    res.setHeader("Cache-Control", "public, max-age=0, s-maxage=60, stale-while-revalidate=60");
    res.setHeader("X-Robots-Tag", "noindex");
    res.status(200).json(body);
  };

  // A query string would be cached separately, so it could be used to get
  // round the shared minute. Nothing legitimate sends one, except Vercel's own
  // access token on a private preview.
  if (process.env.VERCEL_ENV !== "preview" && (req.url || "").includes("?")) {
    res.status(400).json({ ok: false, reason: "no parameters accepted" });
    return;
  }

  const key = process.env.FOOTBALL_DATA_API_KEY;
  if (!key) return send({ ok: false, reason: "not configured" });
  if (last && Date.now() - last.at < TTL_MS) return send(last.body);

  try {
    const now = Date.now(), DAY = 86400000;
    const url = `https://api.football-data.org/v4/matches?dateFrom=${day(now - DAY)}&dateTo=${day(now + DAY)}`;
    const r = await fetch(url, { headers: { "X-Auth-Token": key }, signal: AbortSignal.timeout(8000) });
    if (!r.ok) throw new Error(`provider returned ${r.status}`);
    last = { at: now, body: { ok: true, at: new Date(now).toISOString(), matches: trim(await r.json()) } };
    return send(last.body);
  } catch (e) {
    console.error("scores:", e.message);
    // an older copy still carries its own "at", so the page can say how old it is
    return send(last ? last.body : { ok: false, reason: "provider unavailable" });
  }
};
module.exports.trim = trim;
