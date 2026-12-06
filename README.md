# Hospital Finder (Nepal)

Find hospitals near you in Nepal **by specialty or by symptoms**, see them on a map sorted by distance, and get directions. Save favourite hospitals and keep a list of planned visits with a free account.

**Live demo:** https://hospital-recommendation-app-4lee.onrender.com *(free server: the first visit after a quiet period takes about a minute to wake up)*
Demo account: username `demo`, password `TryTheDemo2026`, or click **Log in as demo user** on the login page.

Built with Django, PostgreSQL, Folium/Leaflet maps and OpenStreetMap data.

| Search by symptom | Search by specialty |
|---|---|
| ![Search by symptom](docs/screenshot-search.png) | ![Search by specialty](docs/screenshot-specialty.png) |

| Nearest results | Home |
|---|---|
| ![Results list and map](docs/screenshot-results.png) | ![Every hospital on a map of Nepal](docs/screenshot-home.png) |

## Features

- **One-tap search from the home page.** Tap "Chest pain", "Broken bone", "Fever" and more, or see every hospital on a live map first.
- **Search by symptom.** Type symptoms such as "chest pain, palpitations"; the app suggests the matching specialty (here Cardiology) and lists specialists first. This is keyword matching, not a diagnosis, and the app says so.
- **Search by specialty.** Pick a department, government or private hospitals, and a distance.
- **Nearest first.** Every result shows its distance; favourites and matching specialists are listed first.
- **Interactive map.** Numbered pins match the list: hover a hospital to find it on the map, click a pin to find it in the list. Your search radius is drawn as a circle. **Directions** opens a route (OpenRouteService when a key is set, otherwise Google Maps).
- **Use my location or type a place.** Place names are looked up with OpenStreetMap Nominatim, preferring Nepal.
- **Accounts.** Favourites (shown first in every search) and a visit schedule. Searching needs no account.

## What changed in this version (Dec 2026)

The original was a team minor project (see Credits). This version makes it deployable and easier to use:

| Area | Before | Now |
| --- | --- | --- |
| Symptom search | Called OpenAI's retired `davinci` model, so every search crashed | Free, instant keyword matcher with 12 specialties |
| Access | Every page required an account | Search is public; accounts only for favourites and visits |
| Results | Unsorted names behind a "Show map" pop-up | Sorted by distance, with type, specialties, phone; interactive map linked to the list |
| Home page | Stock photo and four buttons | Live map of all hospitals and one-tap symptom search |
| Errors | An unknown place or a blocked location crashed the page | Clear messages that say what to do |
| Logout | "Logout" links went to the login page without logging out | Real logout |
| Data | Empty database on a fresh install | Every hospital in Nepal from OpenStreetMap, refreshed weekly by a GitHub Action |
| Speed | 84 MB background images, two Bootstrap versions, a retired CDN | 184 KB images, one Bootstrap version on jsDelivr |
| Security | Secret key in code, `ALLOWED_HOSTS = ['*']`, CORS open to all | Keys from environment variables, restricted hosts, secure cookies |

## Run it locally

```bash
git clone https://github.com/munakandel/hospital-recommendation-app-django.git
cd hospital-recommendation-app-django
python -m venv venv && source venv/bin/activate
pip install -r requirement.txt
# a local PostgreSQL database named Hosp_rec_db (or set DATABASE_URL)
python manage.py migrate
python manage.py seed_hospitals          # loads hosp_rec_app/fixtures/hospitals.json
python manage.py runserver
```

Optional environment variables: `ORS_API_KEY` (OpenRouteService directions), `DEMO_USERNAME` / `DEMO_PASSWORD` (demo account, created by `python manage.py create_demo_user`).

## Hospital data

`hosp_rec_app/fixtures/hospitals.json` holds every hospital in Nepal mapped on OpenStreetMap (name, location, government or private, phone, and specialties where mappers recorded them). The **Update hospital data** GitHub Action (`.github/workflows/update-hospitals.yml`) refreshes it every Monday with `scripts/fetch_osm_hospitals.py`, and every deploy syncs the database from it. Hospitals without listed specialties are treated as general hospitals. Missing or wrong data can be fixed on [openstreetmap.org](https://www.openstreetmap.org), which also improves maps for everyone.

## Deploy (free): Render + Neon

1. Create a free PostgreSQL database on [Neon](https://neon.com) and copy its connection string.
2. On [Render](https://render.com): **New → Blueprint**, pick this repo. Render reads `render.yaml` and asks for `DATABASE_URL` (paste the Neon string) and `ORS_API_KEY` (optional).
3. The build runs `build.sh`: install, collect static files, migrate, load hospitals, create the demo user.

## Credits

- Original team minor project: [nabin25/hospital-recommendation-app-django](https://github.com/nabin25/hospital-recommendation-app-django) (Nabin Paudyal and team).
- Deployment, fixes and redesign in this version: Muna Kandel.
- Hospital locations © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
