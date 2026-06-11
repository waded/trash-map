#!/usr/bin/env python3
"""Turn data/results.jsonl into a self-contained Leaflet map: index.html.

Each address with a trash day becomes a colored dot (one color per weekday).
Popup shows trash day and recycle day/cadence. No build step, no server
needed beyond opening the file (it fetches nothing — data is inlined).
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "data", "results.jsonl")
OUT = os.path.join(HERE, "index.html")

DAY_COLORS = {
    "Monday": "#e6194B", "Tuesday": "#f58231", "Wednesday": "#ffe119",
    "Thursday": "#3cb44b", "Friday": "#4363d8", "Saturday": "#911eb4",
    "Sunday": "#808080",
}


def load():
    pts = []
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            trash = (r.get("streams") or {}).get("trash") or {}
            day = trash.get("day")
            if not day or r.get("lat") is None:
                continue
            rc = (r.get("streams") or {}).get("recycle") or {}
            pts.append({
                "lat": r["lat"], "lon": r["lon"],
                "addr": r.get("display", ""),
                "trash": day,
                "recycle": rc.get("day"),
                "recycle_weeks": rc.get("every_n_weeks", 1),
            })
    return pts


def main():
    pts = load()
    days_present = [d for d in DAY_COLORS if any(p["trash"] == d for p in pts)]
    if pts:
        clat = sum(p["lat"] for p in pts) / len(pts)
        clon = sum(p["lon"] for p in pts) / len(pts)
    else:
        clat, clon = 43.61, -116.25
    html = HTML.replace("__POINTS__", json.dumps(pts)) \
               .replace("__COLORS__", json.dumps(DAY_COLORS)) \
               .replace("__DAYS__", json.dumps(days_present)) \
               .replace("__CLAT__", repr(clat)).replace("__CLON__", repr(clon))
    with open(OUT, "w") as f:
        f.write(html)
    print(f"Wrote {OUT} with {len(pts)} mapped addresses across {len(days_present)} day(s).")


HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Boise Area Trash Pickup Day</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  html,body{margin:0;height:100%}
  #map{height:100%}
  .legend{background:#fff;padding:8px 10px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);font:13px/1.4 system-ui,sans-serif}
  .legend h4{margin:0 0 6px;font-size:13px}
  .legend .row{display:flex;align-items:center;margin:2px 0;cursor:pointer;user-select:none}
  .legend .row.off{opacity:.35}
  .legend .sw{width:14px;height:14px;border-radius:50%;margin-right:7px;border:1px solid #555}
  .count{color:#666;margin-left:6px;font-size:11px}
  .pop b{font-size:13px}
</style>
</head>
<body>
<div id="map"></div>
<script>
const PTS=__POINTS__, COLORS=__COLORS__, DAYS=__DAYS__;
const map=L.map('map').setView([__CLAT__,__CLON__],12);
L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png',
  {attribution:'&copy; OpenStreetMap &copy; CARTO',maxZoom:20}).addTo(map);

const layers={}, counts={};
DAYS.forEach(d=>{layers[d]=L.layerGroup().addTo(map);counts[d]=0;});
const bounds=[];
PTS.forEach(p=>{
  const c=COLORS[p.trash]||'#000';
  let rc=p.recycle? (p.recycle + (p.recycle_weeks>1? ` (every ${p.recycle_weeks} wks)`:'')) : '—';
  const m=L.circleMarker([p.lat,p.lon],{radius:5,color:'#333',weight:.6,
     fillColor:c,fillOpacity:.9}).bindPopup(
     `<div class="pop"><b>${p.addr}</b><br>Trash: <b>${p.trash}</b><br>Recycle: ${rc}</div>`);
  (layers[p.trash]||map).addLayer? layers[p.trash].addLayer(m): m.addTo(map);
  counts[p.trash]=(counts[p.trash]||0)+1;
  bounds.push([p.lat,p.lon]);
});
if(bounds.length) map.fitBounds(bounds,{padding:[30,30]});

const legend=L.control({position:'topright'});
legend.onAdd=function(){
  const div=L.DomUtil.create('div','legend');
  let h='<h4>Trash pickup day</h4>';
  DAYS.forEach(d=>{
    h+=`<div class="row" data-day="${d}"><span class="sw" style="background:${COLORS[d]}"></span>${d}<span class="count">${counts[d]||0}</span></div>`;
  });
  div.innerHTML=h;
  L.DomEvent.disableClickPropagation(div);
  div.querySelectorAll('.row').forEach(row=>{
    row.onclick=()=>{
      const d=row.dataset.day;
      if(map.hasLayer(layers[d])){map.removeLayer(layers[d]);row.classList.add('off');}
      else{map.addLayer(layers[d]);row.classList.remove('off');}
    };
  });
  return div;
};
legend.addTo(map);
</script>
</body>
</html>"""

if __name__ == "__main__":
    main()
