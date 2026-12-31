"""One-way Android sync. Invoked by the native screen only, never by HTTP."""
import hashlib
import json
import re

import requests

from portfolio_csv import Refused, parse

STATE = "github_portfolio_v1"
LIMIT = 2_000_000
SHA = re.compile("[0-9a-f]{40}")


def fetch(repo, token, endpoint="", raw=False):
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}", repo):
        raise Refused("Enter the repository as owner/name.")
    if not re.fullmatch(r"github_pat_[A-Za-z0-9_]{20,255}", token):
        raise Refused("Use a fine-grained GitHub token with read-only Contents access.")
    headers = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github.raw+json" if raw else "application/vnd.github+json"}
    with requests.Session() as session:
        session.trust_env = False
        with session.get("https://api.github.com/repos/" + repo + endpoint, headers=headers,
                         stream=True, allow_redirects=False, timeout=(6, 15)) as response:
            if response.status_code != 200:
                raise Refused("GitHub refused the request. Check the repository, files, rate limit and token.")
            payload = bytearray()
            for chunk in response.iter_content(16384):
                payload.extend(chunk)
                if len(payload) > LIMIT:
                    raise Refused("GitHub response exceeds the sync size limit.")
            return payload.decode("utf-8-sig") if raw else json.loads(payload)


def fingerprint(server, brokers):
    # Local edits, complete restores and changes during a preview must pause sync.
    rows = {}
    for table in ("positions", "trades", "holdings"):
        extra = " and kind in ('cash','closed')" if table == "holdings" else ""
        columns = server.SAVED[table]
        selected = server.sql(f"select {columns} from {table} where platform in ({','.join('?' * len(brokers))}){extra}", brokers)
        rows[table] = sorted(json.dumps(row, default=str) for row in selected)
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


class Proposal:
    def __init__(self, server, revision, connection, brokers, data, old, baseline, warning, digest):
        self.server, self.revision, self.connection = server, revision, connection
        self.brokers, self.old, self.baseline = brokers, old, baseline
        self.tables, _, _ = server.read_export({"format": "desk-terminal-export", "version": 1, "data": data})
        self.digest = digest
        self.message = ""
        if warning:
            manual = sum(r.get("manual_price_eur") is not None for r in data["positions"])
            self.message = (warning + "\n\nReplace positions, trades, cash and closed results for " + ", ".join(brokers) +
                            f"?\n{len(data['positions'])} positions, {len(data['trades'])} trades, {manual} snapshot prices. "
                            "A safety copy is kept. Alerts and watchlists stay on this phone. "
                            "Future updates apply automatically while the app is open.")

    def apply(self):
        s = self.server
        with s.atomic():
            if s.setting(STATE) != self.old or fingerprint(s, self.brokers) != self.baseline:
                raise Refused("Portfolio changed during sync. Check again.")
            s.back_up(full=True)
            for table in ("positions", "trades", "holdings", "isins"):
                columns, rows = self.tables[table]
                if table != "isins":
                    extra = " and kind in ('cash','closed')" if table == "holdings" else ""
                    for broker in self.brokers:
                        s.sql(f"delete from {table} where platform=?{extra}", [broker])
                for row in rows:
                    s.sql(f"insert into {table} ({','.join(columns)}) values ({','.join('?' * len(columns))})", row)
            s.put_setting("own", "1")
            s.put_setting(STATE, json.dumps(dict(revision=self.revision, connection=self.connection, brokers=self.brokers,
                                                digest=self.digest,
                                                baseline=fingerprint(s, self.brokers))))


def check(server, repo, token, connection, manual):
    old = server.setting(STATE)
    previous = json.loads(old) if old else {}
    first = previous.get("connection") != connection
    if first and not manual:
        raise Refused("Finish connecting in Portfolio.")
    if fetch(repo, token).get("private") is not True:
        raise Refused("Choose a private repository.")
    revision = fetch(repo, token, "/branches/main")["commit"]["sha"]
    if not SHA.fullmatch(revision):
        raise Refused("Invalid GitHub revision.")
    warning = "Connect to " + repo + " on main?" if first else ""
    if not first:
        base = previous["revision"]
        if not SHA.fullmatch(base):
            raise Refused("Reconnect this repository.")
        if revision != base:
            comparison = fetch(repo, token, f"/compare/{base}...{revision}?per_page=1")
            if comparison.get("status") != "ahead":
                raise Refused("GitHub history changed. Review it before reconnecting.")
        with server.db_lock:
            if fingerprint(server, previous["brokers"]) != previous["baseline"]:
                warning = "Local portfolio changes detected. Applying will replace those changes."
            elif revision == base:
                return None
    if warning and not manual:
        raise Refused("Local changes. Open GitHub sync to review.")

    files = {name: fetch(repo, token, f"/contents/data/{name}.csv?ref={revision}", True)
             for name in ("positions", "transactions", "summary", "closed_positions")}
    digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    with server.db_lock:
        # A README-only commit must not displace a useful safety copy.
        if not warning and previous.get("digest") == digest:
            if server.setting(STATE) != old or fingerprint(server, previous["brokers"]) != previous["baseline"]:
                raise Refused("Local changes. Open GitHub sync to review.")
            server.put_setting(STATE, json.dumps(dict(previous, revision=revision)))
            return None
        known = dict(server.sql("select isin,symbol from isins"))

    # Use the same ISIN search and EUR listing preference as broker imports.
    def lookup(isin):
        try:
            return server.listing({"isin": isin, "name": "", "symbol": "", "currency": "EUR", "class": ""})[0]
        except Exception:
            return None

    brokers, data = parse(files, known, lookup)
    with server.db_lock:
        baseline = fingerprint(server, brokers)
        if not first:
            if brokers != previous["brokers"]:
                warning = "The list of brokers changed. Omitted brokers will remain on the phone."
            elif baseline != previous["baseline"]:
                warning = "Local portfolio edits will be replaced."
        if not data["positions"]:
            warning = "This snapshot closes all open positions. Review before continuing."
        if warning and not manual:
            raise Refused("Review pending changes in GitHub sync.")
        return Proposal(server, revision, connection, brokers, data, old, baseline, warning, digest)


def preview(repo, token, connection, manual):
    import desk_android
    try:
        return check(desk_android.server, repo, token, connection, manual)
    except Refused as error:
        return str(error)
    except Exception:
        return "Cannot read this snapshot. Check the connection and CSV files."
