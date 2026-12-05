"""Download every hospital in Nepal from OpenStreetMap into a Django fixture.

Runs in GitHub Actions (.github/workflows/update-hospitals.yml); writes
hosp_rec_app/fixtures/hospitals.json, which `manage.py seed_hospitals` loads.
No Django needed. Usage: python scripts/fetch_osm_hospitals.py"""
import json, re, sys, time
from pathlib import Path
import requests

ENDPOINTS = ["https://overpass-api.de/api/interpreter",
             "https://overpass.kumi.systems/api/interpreter",
             "https://overpass.private.coffee/api/interpreter"]
QUERY = """[out:json][timeout:180];
area["ISO3166-1"="NP"][admin_level=2]->.np;
(node["amenity"="hospital"](area.np); way["amenity"="hospital"](area.np); relation["amenity"="hospital"](area.np););
out center tags;"""
SPECIALITY = {
    "orthopaedics": "Orthopedics", "orthopedics": "Orthopedics", "trauma": "Orthopedics",
    "cardiology": "Cardiology", "cardiac_surgery": "Cardiology", "neurology": "Neurology",
    "neurosurgery": "Neurology", "oncology": "Oncology", "radiotherapy": "Oncology",
    "paediatrics": "Pediatrics", "pediatrics": "Pediatrics", "dermatology": "Dermatology",
    "dermatovenereology": "Dermatology", "gastroenterology": "Gastroenterology",
    "gynaecology": "Gynecology", "gynecology": "Gynecology", "obstetrics": "Gynecology",
    "psychiatry": "Psychiatry", "ophthalmology": "Ophthalmology", "pulmonology": "Pulmonology",
    "nephrology": "Nephrology", "urology": "Nephrology",
}
# Many specialist clinics are mapped as "hospital" with no specialty tag, so the
# name is used too (English, romanized Nepali, Devanagari).
NAME_HINTS = [
    (r"dental|dentist|teeth|\bdanta|दन्त|दाँत", "Dentistry"),
    (r"\beye\b|netra|nayan|ophthalm|vision|नेत्र|आँखा", "Ophthalmology"),
    (r"maternity|prasuti|birthing|women'?s|gyn(a)?ec|fertility|ivf|प्रसूति", "Gynecology"),
    (r"child|kanti|pa?ediatric|\bbal\b|बाल", "Pediatrics"),
    (r"heart|cardi|\bmutu|मुटु", "Cardiology"),
    (r"cancer|oncolog|tumou?r|क्यान्सर", "Oncology"),
    (r"kidney|nephro|dialysis|urolog|mirgaula|मृगौला", "Nephrology"),
    (r"mental|psychiatr|manasik|मानसिक", "Psychiatry"),
    (r"ortho|bone|spine|trauma|fracture|haad", "Orthopedics"),
    (r"\bskin\b|derma", "Dermatology"),
    (r"neuro|brain", "Neurology"),
    (r"\bent\b|ear,? nose|e\.n\.t", "ENT"),
    (r"chest|lung|pulmon|tb\b|tuberculosis", "Pulmonology"),
    (r"gastro|liver|digest", "Gastroenterology"),
]

OUT = Path(__file__).resolve().parents[1] / "hosp_rec_app" / "fixtures" / "hospitals.json"


def fetch():
    for url in ENDPOINTS:
        for attempt in range(2):
            try:
                r = requests.post(url, data={"data": QUERY}, timeout=240,
                                  headers={"User-Agent": "hospital-finder (github.com/munakandel/hospital-recommendation-app-django)"})
                r.raise_for_status()
                return r.json()["elements"]
            except Exception as exc:
                print(f"{url} attempt {attempt + 1} failed: {exc}", file=sys.stderr)
                time.sleep(10)
    sys.exit("All Overpass servers failed; keeping the existing data.")


def main():
    rows, seen = [], set()
    for el in fetch():
        t = el.get("tags", {})
        name = (t.get("name:en") or t.get("name") or "").strip()
        lat = el.get("lat") or el.get("center", {}).get("lat")
        lon = el.get("lon") or el.get("center", {}).get("lon")
        if not name or lat is None or lon is None:
            continue
        # stable id that fits the model's integer field: OSM type + id
        pk = ({"node": 0, "way": 1, "relation": 2}[el["type"]] * 700_000_000 + el["id"]) % 2_000_000_000
        if pk in seen:
            continue
        seen.add(pk)
        specs = []
        for raw in t.get("healthcare:speciality", "").replace(",", ";").split(";"):
            s = SPECIALITY.get(raw.strip().lower())
            if s and s not in specs:
                specs.append(s)
        if not specs:
            for pattern, cat in NAME_HINTS:
                if re.search(pattern, (name + " " + (t.get("name") or "")).lower()) and cat not in specs:
                    specs.append(cat)
        op = (t.get("operator:type") or "").lower()
        addr = ", ".join(x for x in [t.get("addr:street"), t.get("addr:city") or t.get("addr:district")] if x)
        phone = (t.get("phone") or t.get("contact:phone") or "").split(";")[0].strip()
        rows.append({"model": "hosp_rec_app.hospital", "pk": pk, "fields": {
            "hosName": name[:50], "address": addr[:50] or None, "hosImage": "",
            "hosLat": round(float(lat), 6), "hosLong": round(float(lon), 6),
            "contact": phone[:15] or None,
            "hosType": "Government" if op in {"government", "public"} else "Private",
            "hosSpec": specs}})
    rows.sort(key=lambda r: r["pk"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    print(f"{len(rows)} hospitals written to {OUT}")


if __name__ == "__main__":
    main()
