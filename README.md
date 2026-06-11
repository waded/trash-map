# Boise-area Trash Pickup Day Map

An interactive point-cloud map of residential **trash pickup days** across the
Boise metro (Boise, Garden City, Meridian), built from Republic Services'
public schedule API. Each dot is one address, colored by its weekday.

**Live map:** see the GitHub Pages link in the repo's About section.

## How it works

Two unauthenticated Republic Services endpoints, one address at a time:

1. `GET /api/v1/addresses` → canonical address + `addressHash`
2. `GET /api/v1/publicPickup?siteAddressHash=…` → containers with weekday flags

Addresses come from the free [OpenAddresses](https://openaddresses.io) Ada
County, ID dataset (street address + lat/lon, pre-geocoded — no geocoding
service needed). We random-sample rather than querying all ~236k addresses.

### Notes from the data
- Recycle is collected on the **same day as trash, every 2 weeks** (0 exceptions
  observed), so dot color = trash day; the popup shows recycle cadence.
- ~half of sampled addresses have no residential service on record (vacant,
  commercial, or not Republic-serviced) and are skipped.
- The `addressHash` is `uppercase(MD5(addressLine1 + city + stateCode +
  postalCode + postalCodeSuffix))` using the API's canonical field values.

## Reproduce

```bash
# 1. Download Ada County addresses (one time)
curl -sL https://results.openaddresses.io/latest/run/us/id/ada.zip -o /tmp/ada.zip
unzip -p /tmp/ada.zip us/id/ada.csv > data/ada_addresses.csv

# 2. Fetch a sample (cached to data/cache, safe to re-run)
python3 fetch.py --sample 3000 --seed 7 --delay 0.2 \
    --cities "BOISE,GARDEN CITY,MERIDIAN"

# 3. Build the map
python3 build_map.py        # writes index.html
```

No dependencies beyond Python 3 stdlib. The map is a self-contained
`index.html` (data inlined; Leaflet + tiles via CDN) — host it anywhere static.
