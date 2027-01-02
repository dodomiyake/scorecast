"""Give each portfolio app's free Supabase database a little real activity.

Supabase pauses free projects after about a week without enough queries, which
took several live demos down. This runs a few one-row reads against each one.

It stores no keys. Two sites ship their public ("anon"/"publishable") key in
their own JavaScript, which is read fresh on every run, so rotating a key needs
no change here. The third is checked through a page that reads its database. Row-level security applies as it does to any visitor;
nothing is written, and no returned data is printed.

It lives in this repository because GitHub switches off scheduled jobs in public
repositories after 60 days without a commit, and this one commits daily.
"""

import base64
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

APPS = [
    {"name": "RentCheck", "site": "https://rentcheck-three.vercel.app",
     "ref": "hxqjxisttfydzhtkwehn", "tables": ["entitlements", "saved_properties"]},
    {"name": "Feyse Clothing Labels", "site": "https://feyseclothinglabel.vercel.app",
     # Its public pages never load the key, but this one reads the products
     # table on every visit and only shows these links when that worked.
     "page": "/products", "proof": "Request this"},
    {"name": "FeyseFit", "site": "https://feysefit.vercel.app",
     "ref": "beqkjbveqxiozdqpwywi", "tables": ["marketplace_designers", "designer_profiles"]},
]
PAGES = ["/", "/sign-in", "/login", "/sign-up", "/signup", "/auth", "/register", "/account"]
QUERIES = 4
KEY_RE = re.compile(r"sb_publishable_[A-Za-z0-9_-]{20,}|eyJ[\w-]{10,}\.eyJ[\w-]{20,}\.[\w-]{20,}")


def get(url, headers=None):
    """(status, text); a refused or unreachable address is a status, not a crash."""
    req = urllib.request.Request(url, headers={"User-Agent": "portfolio-database-check", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError) as e:
        return 0, str(e)


def public_key(text, ref):
    """The public key for this project, or None. Never returns a privileged one."""
    if f"{ref}.supabase.co" not in text:
        return None
    for key in KEY_RE.findall(text):
        if key.startswith("sb_publishable_"):
            return key
        part = key.split(".")[1]
        try:
            claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        except ValueError:
            continue
        if claims.get("role") == "anon" and claims.get("ref") == ref:
            return key
    return None


def find_key(app):
    seen = set()
    for page in PAGES:
        status, html = get(app["site"] + page)
        if status != 200:
            continue
        key = public_key(html, app["ref"])
        if key:
            return key
        for src in re.findall(r'(?:src|href)="([^"]+\.js[^"]*)"', html):
            url = urllib.parse.urljoin(app["site"] + page, src.replace("&amp;", "&"))
            if url in seen or not url.startswith(app["site"]):
                continue
            seen.add(url)
            key = public_key(get(url)[1], app["ref"])
            if key:
                return key
    return None


def check_page(app):
    for _ in range(QUERIES):
        status, html = get(app["site"] + app["page"])
        if status != 200:
            return f"{app['page']} returned HTTP {status}"
        if app["proof"] not in html:
            return f"{app['page']} loaded without its data; the database may be paused"
        time.sleep(2)
    return None


def check(app):
    if "page" in app:
        return check_page(app)
    key = find_key(app)
    if not key:
        return "could not find the site's public key (is the site up?)"
    headers = {"apikey": key}
    if key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {key}"
    last = ""
    for table in app["tables"]:
        url = f"https://{app['ref']}.supabase.co/rest/v1/{table}?select=*&limit=1"
        good = 0
        for _ in range(QUERIES):
            status, body = get(url, headers)
            # 42501 is Postgres itself saying no, so the query did reach it
            if status == 200 or '"42501"' in body:
                good += 1
            else:
                last = f"{table}: HTTP {status}"
                break
            time.sleep(2)
        if good == QUERIES:
            return None
    return f"database did not answer ({last}); it may be paused"


def main():
    failed = False
    for app in APPS:
        problem = check(app)
        print(f"::error::{app['name']}: {problem}" if problem else f"{app['name']}: awake")
        failed = failed or bool(problem)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
