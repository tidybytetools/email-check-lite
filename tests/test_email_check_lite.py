import contextlib, io, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import email_check_lite as e

FAKE = {"example.com": ("mx", ["mx.example.com"]), "gmial.com": ("mx", ["mx.gmial.com"]), "mailinator.com": ("mx", ["mx"]),
        "nope.invalid": ("nxdomain", []), "web-only.com": ("a", []), "slow.com": ("error", "DNS timed out"), "nomail.com": ("nullmx", [])}
look = lambda d: FAKE.get(d, ("none", []))


class T(unittest.TestCase):
    def test_shape(self):
        self.assertEqual(e.shape(" <Ana@Example.COM> ")[0], "Ana@example.com")
        for bad in ("", "a@@b.com", "a b@c.com", "a..b@c.com", "a@b", "a@-b.com", "a@b.1", "x" * 65 + "@b.com"):
            self.assertIsNotNone(e.shape(bad)[2], bad)
        self.assertEqual(e.shape("mailto:a@b.co")[0], "a@b.co")
        self.assertEqual(e.shape("a@bücher.de")[1], "xn--bcher-kva.de")

    def test_statuses(self):
        s = lambda x: e.check(x, True, look)["status"]
        self.assertEqual(s("ana@example.com"), "valid")
        self.assertEqual(s("info@example.com"), "risky")
        self.assertEqual(s("x@mailinator.com"), "risky")
        self.assertEqual(s("x@nope.invalid"), "invalid")
        self.assertEqual(s("x@nomail.com"), "invalid")
        self.assertEqual(s("x@web-only.com"), "risky")
        self.assertEqual(s("x@slow.com"), "unknown")
        self.assertEqual(s("x@unknown-zone.org"), "invalid")

    def test_typo(self):
        r = e.check("bob@gmial.com", True, look)
        self.assertEqual(r["did_you_mean"], "bob@gmail.com"); self.assertEqual(r["status"], "risky")

    def test_no_dns(self):
        self.assertEqual(e.check("a@b.com", False)["status"], "unknown")

    def test_cli_dedupe_and_exit(self):
        d = tempfile.mkdtemp(); f = os.path.join(d, "l.txt")
        open(f, "w").write("a@b.com\nA@B.com\nbad\n")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = e.main(["--file", f, "--no-dns", "--json"])
        self.assertEqual(rc, 1)
        self.assertEqual(len(json.loads(buf.getvalue())), 2)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(e.main(["--file", "/no/file"]), 2)

    def test_doh_parsing(self):
        answers = {("x.com", "MX"): (0, ["10 mx1.x.com.", "5 mx0.x.com."]), ("gone.com", "MX"): (3, []),
                   ("web.com", "MX"): (0, []), ("web.com", "A"): (0, ["1.2.3.4"]), ("null.com", "MX"): (0, ["0 ."])}
        old = e._doh
        e._doh = lambda n, t, timeout: answers.get((n, t), (0, []))
        try:
            e.doh_lookup.cache_clear()
            self.assertEqual(e.doh_lookup("x.com"), ("mx", ["mx0.x.com", "mx1.x.com"]))
            self.assertEqual(e.doh_lookup("gone.com")[0], "nxdomain")
            self.assertEqual(e.doh_lookup("web.com")[0], "a")
            self.assertEqual(e.doh_lookup("null.com")[0], "nullmx")
            def boom(*a): raise OSError("down")
            e._doh = boom; e.doh_lookup.cache_clear()
            self.assertEqual(e.doh_lookup("y.com")[0], "error")
        finally:
            e._doh = old


if __name__ == "__main__":
    unittest.main()
