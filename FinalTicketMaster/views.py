from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from .models import Coop, FavoriteEvent
import random
import string
import requests
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required #https://docs.djangoproject.com/en/6.1/topics/auth/default/
from datetime import datetime
from django.conf import settings
import io
from django.http import FileResponse
from reportlab.pdfgen import canvas
#https://stackoverflow.com/questions/2257441/random-string-generation-with-upper-case-letters-and-digits
WORDS = [
    "HELLO", "SALUTE", "BRAVO", "MAGENTA", "EMBER", "FLAME", "MAGICAL", "WORDS", "PROGRAMMING",
    "SOFTWARE", "GOLDEN", "KEYWORD", "ILLUSION", "runner", "greeter", "jolly", "raiders", "sky", "fields", "airplane",
    "central", "network", "computers", "security", "internet", "freedom", "union", "matrix"
]

def build_id():
    set_main = string.ascii_letters + string.digits
    set_a = ''.join(random.choices(set_main, k=4))
    set_b = ''.join(random.choices(set_main, k=4))
    return f"{set_a}-{set_b}"

def build_passphrase():
    return '-'.join(random.choices(WORDS, k=4))

@login_required
@require_POST
def generate_group_id(request):
    first_name = request.user.first_name
    last_name = request.user.last_name
    email = request.user.email

    passphrase = build_passphrase()
    group_id = ''

    if not email:
        return JsonResponse({'error': 'Google email is required.'}, status=400)

    if Coop.objects.filter(email__iexact=email).exists():
        coop = Coop.objects.filter(email__iexact=email).first()
        return JsonResponse({'special': 'exists',
        'group_id': coop.special_group_id,
        'passphrase': coop.special_group_passphrase,
        })

    while True:
        id_temp = build_id()
        if not Coop.objects.filter(special_group_id=id_temp).exists() and not Coop.objects.filter(joined_group_id=id_temp).exists():
            group_id = id_temp
            break

    try:
        coop = Coop.objects.create(
            joined_group_id=group_id,
            special_group_id=group_id,
            special_group_passphrase=passphrase,
            first_name=first_name,
            last_name=last_name,
            email=email,
        )
    except Exception as e:
        return JsonResponse({'error': 'That email already exists. Please leave the active group first.'}, status=400)

    return JsonResponse({
        'group_id': coop.special_group_id,
        'passphrase': coop.special_group_passphrase,
    })

@require_POST #To prevent people trying to get passphrase
#https://docs.djangoproject.com/en/6.1/topics/http/decorators/
@login_required
def get_data(request):
    if request.method == 'POST':
       group_id = request.POST.get('id', '').strip()
       coop = get_object_or_404(Coop, joined_group_id=group_id)
       passphrase = request.POST.get('passphrase', '')
       if passphrase == coop.special_group_passphrase:
           return JsonResponse({
               'success': True,
               'message': 'You have successfully joined!'
           })
    return JsonResponse({'error': 'Group ID or Passphrase is incorrect'})
def main(request):
    return render(request, 'search.html')
def home_page(request):
    return render(request, "home.html")
@login_required
def create_group_page(request):
    return render(request, "createNewGroup.html")
@login_required
def join_group_page(request):
    return render(request, "joinNewGroup.html")
@login_required
def exit_group(request):
    return render(request,"exitGroup.html")
def call_api(request, city, genre):
    events_arr = []
    error = None
    try:
        base_url = 'https://app.ticketmaster.com/discovery/v2/events.json?'
        params = {
            'apikey': settings.TICKETMASTER_API_KEY, #https://dev.to/earthcomfy/django-how-to-keep-secrets-safe-with-python-dotenv-5811
            'city': city,
            'classificationName': genre,
            'sort': 'date,asc'
        }
        response = requests.get(base_url, params=params)
        data = response.json()
        events_arr = []
        events = data.get("_embedded", {}).get("events", [])
        for event in events:
            favorited_before = None
            images = event['images']
            best_image = images[0]
            max_area = 0
            for temp in images:
                width = temp['width']
                if width is None:
                    width = 0
                height = temp['height']
                if height is None:
                    height = 0
                temp_area = width * height
                if temp_area > max_area:
                    max_area = temp_area
                    best_image = temp
            event_venue = event["_embedded"]["venues"][0]
            event_date = event["dates"]["start"].get("dateTime")
            if event_date:
                #https://www.justacademy.co/resources/python-tutorial-for-beginners-learn-python-programming/formatting-and-parsing-date-and-time-values
                converter = datetime.fromisoformat(event_date)
                formatted_date = converter.strftime("%a %b %d %Y")
                formatted_time = converter.strftime("%I:%M %p")
            else:
                formatted_date = "No Date Available"
                formatted_time = "No Time Available"
            favorited_before = None
            if request.user.is_authenticated:
                coop_user = Coop.objects.filter(email=request.user.email).first()

                if coop_user:
                    existing = FavoriteEvent.objects.filter(user=coop_user, url=event["url"])

                    if existing.exists():
                        favorited_before = "Remove From Favorites"
                    else:
                        favorited_before = "Add to Favorites"
            events_arr.append({
                "name": event["name"],
                "url": event["url"],
                "image": best_image["url"],
                "date": formatted_date,
                "dateTime": formatted_time,
                "venueName": event_venue["name"],
                "addressLine": event_venue["address"]["line1"],
                "venueCity": event_venue["city"]["name"],
                "venueState": event_venue["state"]["name"],
                "favorited_before": favorited_before
            })
    except Exception as e:
        error = str(e)
    context = {
        "events": events_arr,
        "error": error,
        "event_length": len(events_arr),
        "city": city,
        "genre": genre,
    }
    return render(request, "cards.html", context)
@require_POST
def save_favorite(request):
    try:
        coop_user = Coop.objects.get(email=request.user.email)
        url = request.POST.get("url", "").strip()
        if not url:
            return JsonResponse({"result": "no_url"})
        existing = FavoriteEvent.objects.filter(user=coop_user, url=url)
        if existing.exists():
            existing.delete()
            return JsonResponse({"result": "removed"})
        else:
            FavoriteEvent.objects.create(
                user=coop_user,
                name=request.POST.get("name", ""),
                url=url,
                image=request.POST.get("image", ""),
                date=request.POST.get("date", ""),
                date_time=request.POST.get("date_time", ""),
                venue_name=request.POST.get("venue_name", ""),
                address_line=request.POST.get("address_line", ""),
                venue_city=request.POST.get("venue_city", ""),
                venue_state=request.POST.get("venue_state", ""),
            )
        return JsonResponse({"result": "favorited"})
    except Exception as e:
        return JsonResponse({"result": str(e)})
    #https://docs.djangoproject.com/en/6.1/ref/models/querysets/
@login_required
def get_favorite_events(request):
    error = None
    events_arr = []
    try:
        coop_user = Coop.objects.get(email=request.user.email)
        favorites = FavoriteEvent.objects.filter(user=coop_user).order_by("-saved_at")
        for fav in favorites:
            events_arr.append({
                "name": fav.name,
                "url": fav.url,
                "image": fav.image,
                "date": fav.date,
                "dateTime": fav.date_time,
                "venueName": fav.venue_name,
                "addressLine": fav.address_line,
                "venueCity": fav.venue_city,
                "venueState": fav.venue_state,
                "favorited_before": "Remove From Favorites",
            })
    except Coop.DoesNotExist:
        error = "User profile not found."
    except Exception as e:
        error = str(e)
    context = {
        "events": events_arr,
        "error": error,
        "event_length": len(events_arr),
        "is_favorites_page": True,
    }
    return render(request, "favorites.html", context)