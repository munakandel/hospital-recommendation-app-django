from django.shortcuts import render,redirect,get_object_or_404
from django.db.models import Q
from .models import Hospital,UserResponse,Preference,Schedule
import folium
import geocoder
import requests
from django.contrib.auth.views import PasswordResetConfirmView
from django.contrib.auth.decorators import login_required
from .forms import ScheduleForm, PreferenceForm
from django.contrib import messages
from django.http import HttpResponseBadRequest
import math
import re
import os
from django.shortcuts import render, redirect
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import login, logout
from .forms import CustomUserCreationForm

# Symptom -> specialty matching.
# The original version called OpenAI's "davinci" completion model, which OpenAI has
# retired, so every symptom search crashed. This keyword matcher is free, instant and
# never goes down; each specialty lists the symptoms that point to it.
SYMPTOM_KEYWORDS = {
    'Cardiology': ['chest pain', 'chest tightness', 'palpitation', 'heart', 'shortness of breath on exertion', 'high blood pressure', 'hypertension', 'irregular heartbeat'],
    'Neurology': ['headache', 'migraine', 'seizure', 'numbness', 'tingling', 'dizziness', 'vertigo', 'memory', 'tremor', 'paralysis', 'fainting'],
    'Orthopedics': ['fracture', 'broken', 'joint pain', 'back pain', 'knee', 'shoulder', 'sprain', 'bone', 'neck pain', 'hip'],
    'Gastroenterology': ['stomach', 'abdominal', 'diarrhea', 'diarrhoea', 'constipation', 'vomiting', 'nausea', 'acidity', 'heartburn', 'indigestion', 'bloating', 'jaundice'],
    'Pulmonology': ['cough', 'breathing', 'breathless', 'wheezing', 'asthma', 'phlegm', 'lung'],
    'Dermatology': ['rash', 'itch', 'skin', 'acne', 'eczema', 'hair loss', 'pimple', 'hives'],
    'Ophthalmology': ['eye', 'vision', 'blurred', 'red eye', 'watery eyes'],
    'Nephrology': ['kidney', 'urine', 'urination', 'swelling in legs', 'flank pain'],
    'Gynecology': ['period', 'menstrual', 'pregnan', 'pelvic', 'vaginal'],
    'Pediatrics': ['child', 'baby', 'infant', 'toddler'],
    'Psychiatry': ['anxiety', 'depress', 'stress', 'insomnia', "can't sleep", 'panic', 'mood'],
    'Oncology': ['lump', 'tumor', 'tumour', 'unexplained weight loss', 'cancer'],
    'Dentistry': ['tooth', 'teeth', 'gum', 'dental', 'jaw pain', 'cavity'],
    'ENT': ['ear', 'hearing', 'sore throat', 'throat', 'tonsil', 'sinus', 'nose bleed', 'nosebleed', 'blocked nose'],
}


def get_category(symptoms):
    """Return (specialty, matched_symptoms) for the specialty whose keywords match
    the most symptoms, or (None, []) when nothing matches."""
    text = (symptoms or '').lower()
    best, best_hits = None, []
    for category, words in SYMPTOM_KEYWORDS.items():
        hits = [w for w in words if re.search(r"\b" + re.escape(w), text)]   # word starts only: "ear" not in "heart"
        if len(hits) > len(best_hits):
            best, best_hits = category, hits
    return best, best_hits


class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = 'password_reset_confirm.html'
    success_url = '/login'


def calculate_distance(lat1, lon1, lat2, lon2):
    # Convert degrees to radians
    lat1_rad = math.radians(float(lat1))
    lon1_rad = math.radians(float(lon1))
    lat2_rad = math.radians(float(lat2))
    lon2_rad = math.radians(float(lon2))
    
    # Radius of the Earth in kilometers
    radius = 6371
    
    # Haversine formula
    delta_lat = lat2_rad - lat1_rad
    delta_lon = lon2_rad - lon1_rad
    a = math.sin(delta_lat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    distance = radius * c
    return distance

def index(request):  # public: visitors can browse and search without an account
    hospitals = [{"n": h.hosName, "lat": h.hosLat, "lon": h.hosLong, "t": h.hosType, "s": h.hosSpec or []}
                 for h in Hospital.objects.all()]
    return render(request, "hosp_rec_app/index.html", {
        "hospitals": hospitals, "count": len(hospitals),
        "quick": [("Fever", "fever"), ("Chest pain", "chest pain"), ("Broken bone", "fracture"),
                  ("Skin rash", "rash"), ("Pregnancy", "pregnancy"), ("Child is unwell", "child"),
                  ("Headache", "headache"), ("Stomach pain", "stomach pain")],
    })


def about(request):  # public: visitors can browse and search without an account
    return render(request,'hosp_rec_app/about.html')

def contact(request):  # public: visitors can browse and search without an account
    return render(request,'hosp_rec_app/contact.html')

def search(request):  # public: visitors can browse and search without an account
    return search_page(request, "category")

def search_by_sym(request):  # public: visitors can browse and search without an account
    return search_page(request, "symptom")

@login_required
def response_received(request):
    if request.method == "POST":
        name1 = request.POST.get('name')
        email1 = request.POST.get('email')
        message1 = request.POST.get('message')
        response = UserResponse(
            name = name1,
            email = email1,
            message = message1,
        )
        response.save()
        return render(request,'hosp_rec_app/resp_sub.html')

    return render(request, 'hosp_rec_app/contact.html')

@login_required
def schedule(request):
    if request.method == "POST":
        form = ScheduleForm(request.POST)
        if form.is_valid():
            schedule = form.save(commit=False)
            schedule.user = request.user
            schedule.save()
            return redirect('schedule')
    else:
        item_list = Schedule.objects.filter(user=request.user)
        form = ScheduleForm()
        page = {
            "forms" : form,
            "list" : item_list,
            "title" : "SCHEDULE LIST",
        }
        return render(request,'hosp_rec_app/schedule.html',page)

@login_required
def preference(request):
    if request.method == "POST":
        form = PreferenceForm(request.POST)
        if form.is_valid():
            preference = form.save(commit=False)
            preference.user = request.user
            if not Preference.objects.filter(user=request.user, preferred_hosp=preference.preferred_hosp).exists():
                preference.save()
            messages.success(request, f"Saved {preference.preferred_hosp.hosName} to your favourites.")
        return redirect('preferences')
    else:
        item_list = Preference.objects.filter(user=request.user)
        form = PreferenceForm()
        page = {
            "forms" : form,
            "list" : item_list,
            "title" : "PREFERENCE LIST",
        }
        return render(request,'hosp_rec_app/preference.html',page)
    
### function to remove item , it recive todo item id from url ##
@login_required
def remove(request, pk):
    item = Schedule.objects.get(id=pk)
    item.delete()
    messages.info(request,"Schedule removed !!!")
    return redirect('schedule')

@login_required
def pref_remove(request, pk):
    item = Preference.objects.get(id=pk)
    item.delete()
    messages.info(request,"Preference removed !!!")
    return redirect('preferences')


RADII = [1, 2, 3, 5, 10, 15, 20, 0]          # km; 0 = any distance


def geocode(place):
    """Place name -> (lat, lon) via OpenStreetMap Nominatim, preferring Nepal."""
    try:
        r = requests.get("https://nominatim.openstreetmap.org/search",
                         params={"q": place, "format": "json", "limit": 1, "countrycodes": "np"},
                         headers={"User-Agent": "hospital-finder-demo (munakandel.com.np)"}, timeout=10)
        hits = r.json()
        if not hits:   # not found in Nepal: try anywhere
            r = requests.get("https://nominatim.openstreetmap.org/search",
                             params={"q": place, "format": "json", "limit": 1},
                             headers={"User-Agent": "hospital-finder-demo (munakandel.com.np)"}, timeout=10)
            hits = r.json()
        return (float(hits[0]["lat"]), float(hits[0]["lon"])) if hits else None
    except Exception:
        return None


def search_page(request, mode, error=None):
    return render(request, f"hosp_rec_app/{'search' if mode == 'category' else 'search_by_sym'}.html", {
        "types": Hospital.TYPES, "cats": Hospital.CAT, "radii": RADII, "error": error,
        "form": request.POST or {"symptoms": request.GET.get("q", ""), "category": request.GET.get("cat", "")}})


def run_search(request, mode):
    """Shared by search-by-specialty and search-by-symptom."""
    post = request.POST
    place = None
    # 1. where is the user?
    if post.get("location_type") == "Current_Address":
        try:
            latitude, longitude = float(post.get("latitude")), float(post.get("longitude"))
        except (TypeError, ValueError):
            return search_page(request, mode, "We couldn't get your location. Allow location access in your browser, or type a place instead.")
    else:
        place = (post.get("location") or "").strip()
        if not place:
            return search_page(request, mode, "Type a place (for example Baneshwor, Kathmandu) or use your current location.")
        found = geocode(place)
        if not found:
            return search_page(request, mode, f"We couldn't find \"{place}\". Try a nearby landmark or a larger area name.")
        latitude, longitude = found

    # 2. which specialty?
    context = {"origin": place}
    if mode == "symptom":
        symptoms = (post.get("symptoms") or "").strip()
        if not symptoms:
            return search_page(request, mode, "Describe at least one symptom, for example \"chest pain\" or \"skin rash\".")
        cat, matched = get_category(symptoms)
        context.update(symptoms=symptoms, matched=matched, related_category=cat)
    else:
        cat = post.get("category") or None
        context["related_category"] = cat

    # 3. filter, measure, sort
    hospitals = Hospital.objects.all()
    if post.get("type"):
        hospitals = hospitals.filter(hosType=post.get("type"))
    # A hospital with no specialty, or many, is a general hospital. One with only one
    # or two (e.g. a dental or eye hospital) is a specialist clinic: shown only when
    # its specialty is what was asked for, never for general complaints like fever.
    general = Q(hosSpec=[]) | Q(hosSpec__len__gte=3)
    hospitals = hospitals.filter((Q(hosSpec__contains=[cat]) | general) if cat else general)
    try:
        radius = float(post.get("radius") or 0)
    except ValueError:
        radius = 0
    saved = set()
    if request.user.is_authenticated:
        saved = set(Preference.objects.filter(user=request.user).values_list("preferred_hosp__hosId", flat=True))
    results = []
    for h in hospitals:
        h.distance = calculate_distance(latitude, longitude, h.hosLat, h.hosLong)
        if radius == 0 or h.distance <= radius:
            h.saved = h.hosId in saved
            h.specialist = bool(cat and cat in (h.hosSpec or []))
            results.append(h)
    # saved favourites first, then specialists, then nearest
    results.sort(key=lambda h: (not h.saved, not h.specialist, h.distance))

    # 4. data for the interactive map on the results page
    pins = [{"i": i, "n": h.hosName, "lat": h.hosLat, "lon": h.hosLong, "d": round(h.distance, 1)}
            for i, h in enumerate(results, 1)]
    context.update(pins=pins, hospitals=results, latitude=latitude, longitude=longitude,
                   radius=radius, mode=mode, type=post.get("type") or "")
    return render(request, "hosp_rec_app/map.html", context)


def map_view(request):  # public: visitors can browse and search without an account
    if request.method == "POST":
        return run_search(request, "category")
    return search_page(request, "category")


def sym_map_view(request):  # public
    if request.method == "POST":
        return run_search(request, "symptom")
    return search_page(request, "symptom")


def direction(request):
    if request.method == 'POST':
        id = request.POST.get('id')
        latitude = request.POST.get('latitude')
        longitude = request.POST.get('longitude')
        if not all([id, latitude, longitude]):
            return HttpResponseBadRequest('Missing required parameters')
    else:
        return HttpResponseBadRequest('Invalid request method')

    hospital = get_object_or_404(Hospital, hosId=id)
    start_point = (latitude, longitude)
    end_point = (hospital.hosLat, hospital.hosLong)
    url = 'https://api.openrouteservice.org/v2/directions/driving-car'
    params = {
        'api_key': os.environ.get('ORS_API_KEY', ''),
        'start': f'{start_point[1]},{start_point[0]}',
        'end': f'{end_point[1]},{end_point[0]}',
    }
    if not params['api_key']:
        return redirect(f"https://www.google.com/maps/dir/?api=1&origin={latitude},{longitude}"
                        f"&destination={hospital.hosLat},{hospital.hosLong}")
    response = requests.get(url, params=params, timeout=15).json()
    try:
        coordinates = response['features'][0]['geometry']['coordinates']
    except (IndexError, KeyError):
        return redirect(f"https://www.google.com/maps/dir/?api=1&origin={latitude},{longitude}"
                        f"&destination={hospital.hosLat},{hospital.hosLong}")
    coordinates = [[c[1], c[0]] for c in coordinates]  # Convert coordinates to correct format
    map = folium.Map(location=start_point, zoom_start=14)
    folium.Marker(location=start_point, tooltip="Start").add_to(map)
    folium.Marker(location=end_point, tooltip="End").add_to(map)
    folium.PolyLine(coordinates, color='blue').add_to(map)
    return render(request, 'hosp_rec_app/direction.html', {'map': map._repr_html_()})

def register_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('login')
    else:
        form = CustomUserCreationForm()
    return render(request, 'registration/register.html', {'form': form}) 

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('home')
    else:
        form = AuthenticationForm()
    return render(request, 'registration/login.html', {
        'form': form,
        'demo_username': os.environ.get('DEMO_USERNAME', ''),
        'demo_password': os.environ.get('DEMO_PASSWORD', ''),
    })

@login_required
def logout_view(request):
    logout(request)
    return redirect('login')