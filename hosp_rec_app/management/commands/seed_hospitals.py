"""Fill an empty Hospital table.

1. If hosp_rec_app/fixtures/hospitals.json exists (written weekly by the
   "Update hospital data" GitHub Action from OpenStreetMap), sync from it.
2. Otherwise import real hospitals from OpenStreetMap for the Kathmandu Valley
   (or any area: --bbox south,west,north,east).

Safe to run on every deploy.
"""
import json
from pathlib import Path

import requests
from django.core.management import call_command
from django.core.management.base import BaseCommand

from hosp_rec_app.models import Hospital
from hosp_rec_app.specialty_hints import specialties_from_name

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "hospitals.json"
KATHMANDU_VALLEY = "27.55,85.18,27.82,85.55"
OVERPASS = "https://overpass-api.de/api/interpreter"

# OpenStreetMap healthcare:speciality values -> the app's categories
SPECIALITY_MAP = {
    "orthopaedics": "Orthopedics", "orthopedics": "Orthopedics", "trauma": "Orthopedics",
    "cardiology": "Cardiology", "cardiac_surgery": "Cardiology",
    "neurology": "Neurology", "neurosurgery": "Neurology",
    "oncology": "Oncology", "radiotherapy": "Oncology",
    "paediatrics": "Pediatrics", "pediatrics": "Pediatrics",
    "dermatology": "Dermatology",
    "gastroenterology": "Gastroenterology",
    "gynaecology": "Gynecology", "gynecology": "Gynecology", "obstetrics": "Gynecology",
    "psychiatry": "Psychiatry",
    "ophthalmology": "Ophthalmology",
    "pulmonology": "Pulmonology",
    "nephrology": "Nephrology", "urology": "Nephrology",
}


class Command(BaseCommand):
    help = "Load hospitals from the fixture, or import them from OpenStreetMap."

    def add_arguments(self, parser):
        parser.add_argument("--bbox", default=KATHMANDU_VALLEY, help="south,west,north,east")
        parser.add_argument("--force", action="store_true", help="Import even if hospitals exist")

    def handle(self, *args, bbox, force, **opts):
        if FIXTURE.exists():
            # Sync from the data file on every deploy: add new hospitals, update
            # changed ones, keep the rest (so saved favourites stay valid).
            rows = json.loads(FIXTURE.read_text())
            added = updated = 0
            for r in rows:
                f = dict(r["fields"]); f.pop("hosImage", None)
                if not f.get("hosSpec"):   # e.g. "City Dental Clinic" -> Dentistry
                    f["hosSpec"] = specialties_from_name(f.get("hosName"))
                _, created = Hospital.objects.update_or_create(hosId=r["pk"], defaults=f)
                added += created; updated += not created
            self.stdout.write(f"Hospital data: {added} added, {updated} updated, {Hospital.objects.count()} in total.")
            return
        if Hospital.objects.exists() and not force:
            self.stdout.write(f"{Hospital.objects.count()} hospitals already loaded; nothing to do.")
            return
        self.import_osm(bbox)

    def import_osm(self, bbox):
        query = f"""[out:json][timeout:60];
        (node["amenity"="hospital"]({bbox}); way["amenity"="hospital"]({bbox}););
        out center tags;"""
        try:
            resp = requests.post(OVERPASS, data={"data": query}, timeout=90,
                                 headers={"User-Agent": "hospital-recommendation-demo"})
            resp.raise_for_status()
            elements = resp.json()["elements"]
        except Exception as exc:  # deploy should not fail because Overpass is busy
            self.stderr.write(f"OpenStreetMap import failed ({exc}). Run `python manage.py seed_hospitals` again later.")
            return

        next_id = (Hospital.objects.order_by("-hosId").values_list("hosId", flat=True).first() or 0) + 1
        created = 0
        for el in elements:
            tags = el.get("tags", {})
            name = tags.get("name:en") or tags.get("name")
            lat = el.get("lat") or el.get("center", {}).get("lat")
            lon = el.get("lon") or el.get("center", {}).get("lon")
            if not name or lat is None or lon is None:
                continue
            specs = []
            for raw in tags.get("healthcare:speciality", "").split(";"):
                cat = SPECIALITY_MAP.get(raw.strip().lower())
                if cat and cat not in specs:
                    specs.append(cat)
            operator_type = tags.get("operator:type", "").lower()
            address = ", ".join(filter(None, [tags.get("addr:street"), tags.get("addr:city")]))
            Hospital.objects.create(
                hosId=next_id,
                hosName=name[:50],
                address=address[:50] or None,
                hosLat=lat,
                hosLong=lon,
                contact=(tags.get("phone") or tags.get("contact:phone") or "")[:15] or None,
                hosType="Government" if operator_type in {"government", "public"} else "Private",
                hosSpec=specs,
            )
            next_id += 1
            created += 1
        self.stdout.write(f"Imported {created} hospitals from OpenStreetMap.")
