"""Ratings test (Dec 31, 2026). Fake data only. Proves: only Confirmed ratings count, the average is right,
no rater email/name/key reaches listings.json, and a failed ratings read keeps the last published ratings.
Run: python3 tests/test_ratings.py"""
import importlib.util, json, os, sys, tempfile, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("sync", os.path.join(ROOT, "scripts", "sync_listings.py"))
sync = importlib.util.module_from_spec(spec); spec.loader.exec_module(sync)

def rec(i):
    return {"id": f"recFAKE0000000{i:03d}"[:17], "fields": {"First Name": "Fake", "Last Name": f"P{i}", "Status": "Active",
            "Primary Organization": "AEAONMS", "Listing Tier": "Member Listing (free)", "Payment Status": "Charter (free)"}}
RF = sync.RATINGS_FIELDS
def row(lid, stars, status, extra=None):
    f = {RF["listing"]: lid, RF["stars"]: stars, RF["status"]: {"name": status}}
    f.update(extra or {})
    return {"id": "recR", "fields": f}
SECRET = {"fld0AkC9eQWWEU2lo": "rater.secret@example.com", "flddYak5I5zz617lF": "Secret Rater", "fldGoIlP2cTMmFEf6": "KEYKEY"}
A, B = rec(1)["id"], rec(2)["id"]
pages = [row(A, 5, "Confirmed", SECRET), row(A, 4, "Confirmed", SECRET), row(A, 1, "Awaiting confirmation", SECRET),
         row(A, 1, "Removed", SECRET), row(B, 3, "Awaiting confirmation", SECRET), row(B, 9, "Confirmed"), row(B, 5, "Confirmed", SECRET)]
asked = []
def fake_api(url):
    asked.append(url)
    return {"records": pages}
sync.api = fake_api
got = sync.fetch_ratings()
ok = got == {A: (4.5, 2), B: (5.0, 1)}
print("averages (confirmed only, 1-5 only):", got, ok)
print("requests ask only Listing ID, Stars, Status:", all(not any(x in u for x in SECRET) for u in asked))
ok &= all(not any(x in u for x in SECRET) for u in asked)

tmp = tempfile.mkdtemp()
sync.OUT = os.path.join(tmp, "listings.json"); sync.IMG = os.path.join(tmp, "img"); sync.SAMPLES = "/nonexistent"
sync.fetch_active = lambda: [rec(1), rec(2), rec(3)]
sync.fetch_ratings = lambda: got
sync.main()
out = open(sync.OUT).read(); data = json.load(open(sync.OUT))
by = {l["id"]: l for l in data["listings"]}
leak = [v for v in SECRET.values() if v in out]
print("rater data in output:", leak or "none"); ok &= not leak
print("listing A:", by[A].get("rating"), by[A].get("ratingCount"), "| unrated listing has no rating:", "rating" not in by[rec(3)["id"]])
ok &= by[A]["rating"] == 4.5 and by[A]["ratingCount"] == 2 and "rating" not in by[rec(3)["id"]]

# Ratings read fails: keep what was published before.
sync.fetch_ratings = lambda: None
sync.main()
by = {l["id"]: l for l in json.load(open(sync.OUT))["listings"]}
print("failed read keeps previous rating:", by[A].get("rating")); ok &= by[A].get("rating") == 4.5

# Guard: malformed rating stops the publish.
try:
    sync.check_listings([{"id": "recX", "tier": "Member", "rating": 7, "ratingCount": 1}]); guard = False
except SystemExit as e:
    guard = "PRIVACY STOP" in str(e)
print("guard stops malformed rating:", guard); ok &= guard
shutil.rmtree(tmp)
sys.exit(0 if ok else 1)
