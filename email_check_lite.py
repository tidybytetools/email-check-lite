#!/usr/bin/env python3
"""email-check-lite: check a list of email addresses before you send to them.

  email-check-lite ana@example.com bob@gmial.com
  email-check-lite --file list.txt --json
  email-check-lite --file list.txt --no-dns          # shape checks only, fully offline

Checks: the address shape, whether the domain has a mail server (MX record),
throwaway inboxes, shared inboxes like info@, and common typos like gmial.com.
It never sends an email and never talks to a mail server, so it cannot say for sure
that a mailbox exists. It says what it checked. Free and open source (MIT). Part of Tidy Byte Tools.
"""
import argparse
import difflib
import functools
import json
import logging
import os
import re
import sys
import time

__version__ = "1.0.0"
log = logging.getLogger("email-check-lite")
MAX_LINES = 100_000

ROLE = {"admin", "billing", "contact", "enquiries", "hello", "help", "hr", "info", "jobs", "marketing",
        "noreply", "no-reply", "office", "orders", "postmaster", "press", "sales", "support", "team", "webmaster"}
# A short starter list. The cloud version uses a list of over 100,000 throwaway domains.
DISPOSABLE = {"mailinator.com", "guerrillamail.com", "10minutemail.com", "tempmail.com", "temp-mail.org",
              "yopmail.com", "trashmail.com", "sharklasers.com", "getnada.com", "dispostable.com",
              "throwawaymail.com", "maildrop.cc", "fakeinbox.com", "mintemail.com", "mohmal.com",
              "emailondeck.com", "burnermail.io", "spamgourmet.com", "mailnesia.com", "tempail.com"}
COMMON = ["gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com", "aol.com", "live.com",
          "protonmail.com", "proton.me", "gmx.com", "mail.com", "zoho.com", "yandex.com", "msn.com",
          "comcast.net", "att.net", "verizon.net", "me.com", "googlemail.com", "yahoo.co.uk", "hotmail.co.uk"]
LOCAL_OK = re.compile(r"^[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*$")
LABEL_OK = re.compile(r"^(?!-)[A-Za-z0-9-]{1,63}(?<!-)$")


def shape(raw):
    """Return (email, domain, reason). reason is None when the shape is fine."""
    e = str(raw or "").strip().strip("<>").strip()
    if e.lower().startswith("mailto:"):
        e = e[7:]
    if not e:
        return None, None, "empty"
    if len(e) > 254 or e.count("@") != 1:
        return None, None, "needs exactly one @" if e.count("@") != 1 else "too long"
    local, domain = e.rsplit("@", 1)
    domain = domain.lower().rstrip(".")
    try:
        domain = domain.encode("idna").decode("ascii")  # international domains
    except UnicodeError:
        return None, None, "the part after @ is not a valid domain"
    if not local or len(local) > 64 or not LOCAL_OK.match(local):
        return None, None, "the part before @ has spaces, two dots in a row, or odd characters"
    labels = domain.split(".")
    if len(labels) < 2 or not all(LABEL_OK.match(l) for l in labels) or labels[-1].isdigit() or len(labels[-1]) < 2:
        return None, None, "the part after @ is not a valid domain"
    return f"{local}@{domain}", domain, None


@functools.lru_cache(maxsize=10000)
def mx_lookup(domain, timeout=5.0, retries=2):
    """Return ('mx', hosts) / ('a', []) / ('none', []) / ('nxdomain', []) / ('error', msg)."""
    import dns.resolver
    import dns.exception
    res = dns.resolver.Resolver()
    res.timeout, res.lifetime = timeout, timeout * 2
    for attempt in range(retries + 1):
        try:
            ans = res.resolve(domain, "MX")
            hosts = [str(r.exchange).rstrip(".") for r in sorted(ans, key=lambda r: r.preference)]
            hosts = [h for h in hosts if h]
            return ("mx", hosts[:5]) if hosts else ("nullmx", [])
        except dns.resolver.NXDOMAIN:
            return ("nxdomain", [])
        except (dns.resolver.NoAnswer, dns.resolver.NoNameservers):
            for t in ("A", "AAAA"):
                try:
                    res.resolve(domain, t)
                    return ("a", [])
                except Exception:
                    continue
            return ("none", [])
        except dns.exception.Timeout:
            if attempt < retries:
                time.sleep(0.5 * (attempt + 1))
                continue
            return ("error", "DNS timed out")
    return ("error", "DNS failed")


DOH = ("https://cloudflare-dns.com/dns-query", "https://dns.google/resolve")


def _doh(name, rtype, timeout):
    import urllib.parse, urllib.request
    last = None
    for base in DOH:
        for attempt in range(2):
            try:
                q = base + "?" + urllib.parse.urlencode({"name": name, "type": rtype})
                req = urllib.request.Request(q, headers={"Accept": "application/dns-json", "User-Agent": f"email-check-lite/{__version__}"})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    j = json.loads(r.read(1_000_000).decode())
                want = {"MX": 15, "A": 1, "AAAA": 28}[rtype]
                return j.get("Status"), [x["data"] for x in j.get("Answer", []) if x.get("type") == want]
            except Exception as e:
                last = e
                time.sleep(0.5 * (attempt + 1))
    raise OSError(f"DNS over HTTPS failed: {last}")


@functools.lru_cache(maxsize=10000)
def doh_lookup(domain, timeout=5.0):
    """Same answers as mx_lookup, but asks Cloudflare (then Google) over HTTPS."""
    try:
        st, ans = _doh(domain, "MX", timeout)
        if st == 3:
            return ("nxdomain", [])
        hosts = []
        for a in sorted(ans, key=lambda x: int(x.split()[0]) if x.split()[0].isdigit() else 99):
            h = a.split()[-1].rstrip(".")
            if h:
                hosts.append(h)
        if hosts:
            return ("mx", hosts[:5])
        if ans:
            return ("nullmx", [])
        for t in ("A", "AAAA"):
            if _doh(domain, t, timeout)[1]:
                return ("a", [])
        return ("none", [])
    except OSError as e:
        return ("error", str(e)[:120])


def suggest(domain):
    if domain in COMMON:
        return None
    m = difflib.get_close_matches(domain, COMMON, n=1, cutoff=0.84)
    return m[0] if m else None


def check(raw, use_dns=True, lookup=mx_lookup):
    rec = {"input": raw, "email": None, "status": "invalid", "reason": None, "mx": [],
           "disposable": False, "role": False, "did_you_mean": None}
    email, domain, why = shape(raw)
    if why:
        rec["reason"] = why
        return rec
    local = email.split("@")[0].lower().split("+")[0]
    rec.update(email=email, disposable=domain in DISPOSABLE, role=local in ROLE)
    s = suggest(domain)
    if s:
        rec["did_you_mean"] = f"{email.split('@')[0]}@{s}"
    if not use_dns:
        rec["status"], rec["reason"] = ("risky", "throwaway inbox") if rec["disposable"] else ("unknown", "shape is fine; DNS check turned off")
        return rec
    kind, extra = lookup(domain)
    if kind == "mx":
        rec["mx"] = extra
    if kind == "nxdomain":
        rec["reason"] = "the domain does not exist"
    elif kind == "nullmx":
        rec["reason"] = "the domain says it takes no email"
    elif kind == "none":
        rec["reason"] = "the domain has no mail server"
    elif kind == "error":
        rec["status"], rec["reason"] = "unknown", extra
    elif rec["disposable"]:
        rec["status"], rec["reason"] = "risky", "throwaway inbox"
    elif rec["did_you_mean"]:
        rec["status"], rec["reason"] = "risky", "the domain looks like a typo"
    elif kind == "a":
        rec["status"], rec["reason"] = "risky", "no MX record, only a website address"
    elif rec["role"]:
        rec["status"], rec["reason"] = "risky", "shared inbox, not a person"
    else:
        rec["status"], rec["reason"] = "valid", "shape is fine and the domain takes email"
    return rec


def main(argv=None):
    p = argparse.ArgumentParser(prog="email-check-lite", description="Check email addresses: shape, mail server, throwaway, shared inbox, typos.")
    p.add_argument("emails", nargs="*", help="email addresses")
    p.add_argument("--file", help="text file with one email per line")
    p.add_argument("--no-dns", action="store_true", help="skip the mail server check (fully offline)")
    p.add_argument("--doh", action="store_true", help="ask Cloudflare or Google DNS over HTTPS instead of your own DNS (sends the domain names to them)")
    p.add_argument("--timeout", type=float, default=5.0, help="seconds per DNS try (default 5)")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING, format="%(message)s")
    if a.timeout <= 0:
        p.error("--timeout must be above 0")
    items = list(a.emails)
    if a.file:
        if not os.path.isfile(a.file):
            print(f"error: file not found: {a.file}", file=sys.stderr)
            return 2
        with open(a.file, encoding="utf-8-sig", errors="replace") as f:
            for i, line in enumerate(f):
                if i >= MAX_LINES:
                    print(f"note: stopped at {MAX_LINES} lines", file=sys.stderr)
                    break
                if line.strip():
                    items.append(line.strip())
    if not items:
        p.error("give some emails or --file")
    seen, results = set(), []
    lookup = (lambda d: doh_lookup(d, a.timeout)) if a.doh else (lambda d: mx_lookup(d, a.timeout))
    for raw in items:
        key = raw.strip().lower()
        if key in seen:  # the same address twice is only checked once
            continue
        seen.add(key)
        results.append(check(raw, not a.no_dns, lookup))
    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            hint = f"  (did you mean {r['did_you_mean']}?)" if r["did_you_mean"] else ""
            print(f"{r['status'].upper():<8} {str(r['input']):<32} {r['reason']}{hint}")
        counts = {s: sum(r["status"] == s for r in results) for s in ("valid", "risky", "invalid", "unknown")}
        print(", ".join(f"{v} {k}" for k, v in counts.items()))
    return 0 if all(r["status"] == "valid" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
