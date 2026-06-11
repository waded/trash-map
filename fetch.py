#!/usr/bin/env python3
"""Sample Ada County addresses and look up Republic Services pickup days.

Two-step Republic API flow per address:
  1) /api/v1/addresses  -> canonical address + addressHash
  2) /api/v1/publicPickup?siteAddressHash=HASH -> containers w/ weekday flags

Results are cached to data/cache/<hash>.json so reruns are free, and the
distilled per-address records are written to data/results.jsonl.

Usage:
  python3 fetch.py --sample 12           # random sample of 12
  python3 fetch.py --sample 300 --seed 7 # larger run, fixed seed
"""
import argparse, csv, hashlib, json, os, random, sys, time
import urllib.parse, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(HERE, "data", "ada_addresses.csv")
CACHE_DIR = os.path.join(HERE, "data", "cache")
RESULTS = os.path.join(HERE, "data", "results.jsonl")

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36")
HEADERS = {
    "accept": "application/json, text/plain, */*",
    "user-agent": UA,
    "referer": "https://www.republicservices.com/schedule",
}
ADDR_URL = "https://www.republicservices.com/api/v1/addresses"
PICKUP_URL = "https://www.republicservices.com/api/v1/publicPickup"

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
# containerType -> stream we care about
STREAM = {"CA": "trash", "RC": "recycle", "OR": "organics"}


def get_json(url, params=None):
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def lookup_address(line1, city, postcode):
    """Return canonical address record (with addressHash) or None."""
    params = {
        "addressLine1": line1, "addressLine2": "", "city": city,
        "stateCode": "ID", "postalCode": postcode or "83702",  # value ignored by API
        "mailability": "false", "allowPOBox": "false",
        "allowRRHighwayContract": "false", "keepMultimatch": "N",
        "includeFullZipCode": "false",
    }
    d = get_json(ADDR_URL, params).get("data") or []
    return d[0] if d else None


def fetch_pickup(addr_hash):
    """Return publicPickup payload, or {"_noservice": True} if the API 404s
    (valid hash but no residential service on record). Cached either way."""
    path = os.path.join(CACHE_DIR, addr_hash + ".json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    try:
        data = get_json(PICKUP_URL, {"siteAddressHash": addr_hash})
    except urllib.error.HTTPError as e:
        if e.code == 404:
            data = {"_noservice": True}
        else:
            raise
    with open(path, "w") as f:
        json.dump(data, f)
    return data


def distill(pickup):
    """Reduce publicPickup payload to {trash:{day,weeks}, recycle:..., organics:...}."""
    out = {}
    for c in (pickup.get("data") or {}).get("residential", []):
        stream = STREAM.get(c.get("containerType"))
        if not stream:
            continue
        days = [d.capitalize() for d in DAYS if c.get(d + "Pickups", 0)]
        rec = {
            "day": days[0] if days else None,
            "all_days": days,
            "every_n_weeks": c.get("numberOfPickupsPeriodLength", 1),
            "next": (c.get("nextServiceDays") or [None])[0],
            "product": c.get("productDescription"),
        }
        # keep first container of each stream (residences have one each)
        out.setdefault(stream, rec)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=12)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--delay", type=float, default=0.4, help="seconds between addresses")
    ap.add_argument("--cities", default="", help="comma-separated CITY filter (case-insensitive)")
    ap.add_argument("--append", action="store_true", help="append to results.jsonl instead of overwriting")
    args = ap.parse_args()

    os.makedirs(CACHE_DIR, exist_ok=True)

    with open(CSV_PATH) as f:
        rows = list(csv.DictReader(f))
    # only real street addresses with coords
    rows = [r for r in rows if r["NUMBER"] and r["STREET"] and r["LON"] and r["LAT"]]
    if args.cities:
        keep = {c.strip().upper() for c in args.cities.split(",")}
        rows = [r for r in rows if r["CITY"].strip().upper() in keep]
        print(f"city filter {sorted(keep)} -> {len(rows)} candidate addresses")
    rng = random.Random(args.seed)
    sample = rng.sample(rows, min(args.sample, len(rows)))

    written = 0
    with open(RESULTS, "a" if args.append else "w") as out:
        for i, r in enumerate(sample, 1):
            line1 = f'{r["NUMBER"]} {" ".join(r["STREET"].split())}'.strip()
            city = r["CITY"].title()
            tag = f'[{i}/{len(sample)}] {line1}, {city}'
            try:
                addr = lookup_address(line1, city, r.get("POSTCODE", ""))
                if not addr:
                    print(tag, "-> no match", file=sys.stderr); continue
                ahash = addr["addressHash"]
                pickup = fetch_pickup(ahash)
                streams = distill(pickup)
                rec = {
                    "query": {"line1": line1, "city": city},
                    "display": addr.get("display"),
                    "lat": addr.get("latitude"), "lon": addr.get("longitude"),
                    "hash": ahash,
                    "streams": streams,
                }
                out.write(json.dumps(rec) + "\n"); out.flush()
                written += 1
                t = streams.get("trash", {}).get("day")
                rc = streams.get("recycle", {})
                print(f'{tag} -> trash={t} recycle={rc.get("day")}'
                      f'{" (every %dw)"%rc.get("every_n_weeks") if rc.get("every_n_weeks",1)>1 else ""}')
            except Exception as e:
                print(tag, "-> ERROR", e, file=sys.stderr)
            time.sleep(args.delay)
    print(f"\nWrote {written}/{len(sample)} records to {RESULTS}")


if __name__ == "__main__":
    main()
