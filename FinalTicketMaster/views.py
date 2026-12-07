from datetime import datetime, timedelta
import io
import random
import string
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, JsonResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from reportlab.pdfgen import canvas
from django.db import transaction
import requests
from .models import (
    Coop,
    FavoriteEvent,
    GameSession,
    PoolEvent,
    RoundVote,
    TriviaPick,
    TriviaRank,
    TriviaSession,
)
from django.contrib.auth import login
from .forms import RegistrationForm, LoginForm
from django.contrib.auth.models import User
#https://stackoverflow.com/questions/2257441/random-string-generation-with-upper-case-letters-and-digits
WORDS = [
    "HELLO", "SALUTE", "BRAVO", "MAGENTA", "EMBER", "FLAME", "MAGICAL", "WORDS", "PROGRAMMING",
    "SOFTWARE", "GOLDEN", "KEYWORD", "ILLUSION", "runner", "greeter", "jolly", "raiders", "sky", "fields", "airplane",
    "central", "network", "computers", "security", "internet", "freedom", "union", "matrix"
]
COUNTDOWN_SECONDS = 10
VOTING_ROUND_SECONDS = 150
TRIVIA_ROUND_SECONDS = 60

def get_or_create_coop(request):
    if not request.user.is_authenticated or not request.user.email:
        return None
    coop, _ = Coop.objects.get_or_create(
        user=request.user,
        defaults={
            "email": request.user.email,
            "first_name": request.user.first_name or "",
            "last_name": request.user.last_name or "",
            "special_group_id": "",
            "special_group_passphrase": "",
        },
    )
    return coop
def sync_tos_on_login(request):
    if not request.user.email:
        return False
    return Coop.objects.filter(
        email__iexact=request.user.email,
        tos_privacy_accepted=True
    ).exists()
@login_required
@require_POST
def accept_tos(request):
    coop = get_or_create_coop(request)
    if not coop:
        return JsonResponse({"error": "Account email required."}, status=400)

    coop.tos_privacy_accepted = True
    coop.tos_privacy_accepted_at = timezone.now()
    coop.save(update_fields=["tos_privacy_accepted", "tos_privacy_accepted_at"])
    return JsonResponse({"ok": True})

def check_state(session):
    now = timezone.now()
    changed = False
    while session.phase_ends_at and now >= session.phase_ends_at:
          if session.phase == "countdown":
              session.phase = "active"
              duration = (
                  TRIVIA_ROUND_SECONDS if session.mode == "trivia" else VOTING_ROUND_SECONDS
              )
              session.phase_ends_at = now + timedelta(seconds=duration)
              changed = True
          elif session.phase == "active":
              if session.current_round < session.total_rounds:
                  session.current_round += 1
                  session.phase = "countdown"
                  session.phase_ends_at = now + timedelta(seconds=COUNTDOWN_SECONDS)
              else:
                  session.phase = "finished"
                  session.phase_ends_at = None
              changed = True
    if changed:
        session.save()
@require_GET
def room_state(request, group_id):
    if not request.user.is_authenticated or not request.user.email:
        return JsonResponse({"error": "Authentication required."}, status=401)

    coop = Coop.objects.filter(email__iexact=request.user.email).first()
    if not coop or coop.joined_group_id != group_id:
        return JsonResponse({"error": "Not a member of this group."}, status=403)

    try:
        session = GameSession.objects.select_related(
            "host", "active_trivia_pack_owner"
        ).get(group_id=group_id)
    except GameSession.DoesNotExist:
        return JsonResponse({"error": "Active game session not found."}, status=404)

    check_state(session)
    now = timezone.now()
    seconds_left = 0
    if session.phase_ends_at:
        seconds_left = max(0, int((session.phase_ends_at - now).total_seconds()))

    members = group_members(group_id)
    active_events = list(
        PoolEvent.objects.filter(session=session, is_expired=False)
        .select_related("favorite_event", "submitted_by")
        .values(
            "id",
            "favorite_event__name",
            "favorite_event__url",
            "submitted_by__first_name",
        )
    )
    round_votes = list(
        RoundVote.objects.filter(session=session, round_number=session.current_round)
        .values("pool_event_id", "vote_yes")
    )

    trivia_matchup = []
    trivia_owner = None
    if session.mode == "trivia" and session.active_trivia_pack_owner:
        trivia_owner = session.active_trivia_pack_owner.first_name
        ranks = list(
            TriviaRank.objects.filter(
                session=session, user=session.active_trivia_pack_owner
            )
            .select_related("favorite_event")
            .order_by("rank")[:2]
        )
        for r in ranks:
            trivia_matchup.append({
                "id": r.favorite_event.id,
                "name": r.favorite_event.name,
                "rank": r.rank,
            })

    return JsonResponse({
        "group_id": group_id,
        "mode": session.mode,
        "phase": session.phase,
        "current_round": session.current_round,
        "total_rounds": session.total_rounds,
        "seconds_left": seconds_left,
        "members": members,
        "top_three": members[:3],
        "active_events": active_events,
        "round_votes": round_votes,
        "trivia_owner": trivia_owner,
        "trivia_matchup": trivia_matchup,
    })
def build_id():
    set_main = string.ascii_letters + string.digits
    set_a = ''.join(random.choices(set_main, k=4))
    set_b = ''.join(random.choices(set_main, k=4))
    return f"{set_a}-{set_b}"

def build_passphrase():
    return '-'.join(random.choices(WORDS, k=4))

def get_coop(request):
    if not request.user.is_authenticated or not request.user.email:
       return None
    coop = Coop.objects.filter(email__iexact=request.user.email).first()
    return coop
def group_members(group_id):
    return list(
        Coop.objects.filter(joined_group_id=group_id)
        .order_by("-score", "first_name")
        .values("id", "first_name", "last_name", "email", "score")
    )
@require_POST
def start_trivia_turn(request, group_id):
    coop = get_coop(request)
    if not coop or coop.special_group_id != group_id:
        return JsonResponse({"error": "Only the group host can start trivia."}, status=403)

    if Coop.objects.filter(joined_group_id=group_id).count() > 6:
        return JsonResponse({"error": "Group cannot exceed 6 members."}, status=400)

    pack_owner_id = request.POST.get("pack_owner_id")
    raw_ids = request.POST.getlist("event_ids[]")

    pack_owner = Coop.objects.filter(id=pack_owner_id, joined_group_id=group_id).first()
    if not pack_owner:
        return JsonResponse({"error": "Selected pack user is not in this group."}, status=400)

    owner_favorites = FavoriteEvent.objects.filter(user=pack_owner)
    if owner_favorites.count() < 10:
        return JsonResponse(
            {"error": "Selected user needs at least 10 favorite events for trivia."},
            status=400,
        )
    raw_event_ids = request.POST.getlist("event_ids[]")
    selected_event_ids = []

    for raw_event_id in raw_event_ids:
        try:
            event_id = int(raw_event_id)
        except Exception:
            continue
        if event_id not in selected_event_ids and owner_favorites.filter(id=event_id).exists():
            selected_event_ids.append(event_id)
    if len(selected_event_ids) > 10:
        selected_event_ids = selected_event_ids[:10]

    if len(selected_event_ids) < 2:
        return JsonResponse({"error": "Select at least 2 events from the pack."}, status=400)

    session, _ = TriviaSession.objects.update_or_create(
        group_id=group_id,
        defaults={
            "host": coop,
            "pack_owner": pack_owner,
            "phase": "active",
            "ends_at": timezone.now() + timedelta(seconds=TRIVIA_ROUND_SECONDS),
            "event_ids": selected_event_ids,
            "round_index": 0,
            "event_a_id": selected_event_ids[0],
            "event_b_id": selected_event_ids[1],
        },
    )
    TriviaPick.objects.filter(session=session).delete()

    return JsonResponse({
        "ok": True,
        "round_index": 0,
        "total_events": len(selected_event_ids),
    })
@require_POST
def submit_trivia_pick(request, group_id):
    coop = get_coop(request)
    if not coop or coop.joined_group_id != group_id:
        return JsonResponse({"error": "Not in this group."}, status=403)

    session = TriviaSession.objects.filter(group_id=group_id).first()
    if not session or session.phase != "active":
        return JsonResponse({"error": "Trivia round is not active."}, status=400)

    if session.ends_at and timezone.now() >= session.ends_at:
        session.phase = "finished"
        session.save(update_fields=["phase"])
        return JsonResponse({"error": "Time is up for this matchup."}, status=400)

    chosen_id = request.POST.get("event_id")
    if str(chosen_id) not in {str(session.event_a_id), str(session.event_b_id)}:
        return JsonResponse({"error": "Invalid event choice."}, status=400)

    if TriviaPick.objects.filter(session=session, player=coop).exists():
        return JsonResponse({"error": "You already voted on this matchup."}, status=400)

    TriviaPick.objects.create(
        session=session,
        player=coop,
        chosen_event_id=chosen_id,
    )
    #My core logic for how the user gets points.
    is_correct = False
    game_session = GameSession.objects.filter(group_id=group_id).first()
    if game_session and session.pack_owner:
        rank_a_row = TriviaRank.objects.filter(
            session=game_session,
            user=session.pack_owner,
            favorite_event_id=session.event_a_id,
        ).first()
        rank_b_row = TriviaRank.objects.filter(
            session=game_session,
            user=session.pack_owner,
            favorite_event_id=session.event_b_id,
        ).first()
        #The user picks, and it is check. Set to else 999 as a trick from C
        rank_a = rank_a_row.rank if rank_a_row else 999
        rank_b = rank_b_row.rank if rank_b_row else 999
        if rank_a < rank_b and str(chosen_id) == str(session.event_a_id):
            is_correct = True
        elif rank_b < rank_a and str(chosen_id) == str(session.event_b_id):
            is_correct = True
    if is_correct:
        coop.score += 10
        coop.save(update_fields=["score"])

    return JsonResponse({"ok": True, "correct": is_correct, "score": coop.score})
@require_GET
def trivia_state(request, group_id):
    coop = get_coop(request)
    if not coop or coop.joined_group_id != group_id:
        return JsonResponse({"error": "Not in this group."}, status=403)

    session = TriviaSession.objects.select_related("pack_owner", "event_a", "event_b").filter(
        group_id=group_id
    ).first()
    if not session:
        return JsonResponse({"phase": "lobby", "seconds_left": 0, "top_three": group_members(group_id)[:3]})
    seconds_left = 0
    if session.ends_at:
        now = timezone.now()
        seconds_left = max(0, int((session.ends_at - now).total_seconds()))
        if seconds_left == 0 and session.phase == "active":
            next_index = session.round_index + 2
            event_ids = session.event_ids or []
            if next_index + 1 < len(event_ids):
                session.round_index = next_index
                session.event_a_id = event_ids[next_index]
                session.event_b_id = event_ids[next_index + 1]
                session.ends_at = now + timedelta(seconds=TRIVIA_ROUND_SECONDS)
                session.save(update_fields=["round_index", "event_a", "event_b", "ends_at"])
                TriviaPick.objects.filter(session=session).delete()
                seconds_left = TRIVIA_ROUND_SECONDS
            else:
                session.phase = "finished"
                session.save(update_fields=["phase"])
    members = group_members(group_id)
    options = []
    if session.event_a and session.event_b:
        options = [
            {"id": session.event_a.id, "name": session.event_a.name},
            {"id": session.event_b.id, "name": session.event_b.name},
        ]
    event_ids = session.event_ids or []
    total_rounds = len(event_ids) // 2
    current_round = 0
    if session.phase == "active" and total_rounds > 0:
        current_round = (session.round_index // 2) + 1
    elif session.phase == "finished" and total_rounds > 0:
        current_round = total_rounds
    return JsonResponse({
        "phase": session.phase,
        "seconds_left": seconds_left,
        "pack_owner_name": session.pack_owner.first_name if session.pack_owner else None,
        "options": options,
        "top_three": members[:3],
        "members": members,
        "current_round": current_round,
        "total_rounds": total_rounds
    })

@login_required
@require_POST
@transaction.atomic
def generate_group_id(request):
    first_name = request.user.first_name
    last_name = request.user.last_name
    email = request.user.email

    if not email:
        return JsonResponse({'error': 'An email is required.'}, status=400)

    coop = Coop.objects.filter(email__iexact=email).first()
    sync_tos_on_login(request)
    if coop and (coop.special_group_id or coop.joined_group_id):
        group_id = coop.special_group_id or coop.joined_group_id

        return JsonResponse({
            'special': 'exists',
            'group_id': group_id,
            'passphrase': coop.special_group_passphrase,
        })

    passphrase = build_passphrase()
    group_id = ''

    while True:
        id_temp = build_id()
        if (not Coop.objects.filter(special_group_id=id_temp).exists()
                and not Coop.objects.filter(joined_group_id=id_temp).exists()
                and not GameSession.objects.filter(group_id=id_temp).exists()
                and not TriviaSession.objects.filter(group_id=id_temp).exists()):
            group_id = id_temp
            break

    try:
        if coop:
            coop.special_group_id = group_id
            coop.joined_group_id = group_id
            coop.special_group_passphrase = passphrase
            coop.save()
        else:
            coop = Coop.objects.create(
                joined_group_id=group_id,
                special_group_id=group_id,
                special_group_passphrase=passphrase,
                first_name=first_name,
                last_name=last_name,
                email=email,
            )
        sync_tos_on_login(request)
        GameSession.objects.create(
            group_id=group_id,
            host=coop
        )

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)

    return JsonResponse({
        'group_id': coop.special_group_id,
        'passphrase': coop.special_group_passphrase,
    })

#To prevent people trying to get passphrase
#https://docs.djangoproject.com/en/6.1/topics/http/decorators/

@login_required
@require_POST
def get_data(request):
    group_id = request.POST.get('id', '').strip()
    passphrase = request.POST.get('passphrase', '')
    host_coop = Coop.objects.filter(special_group_id=group_id).first()
    if host_coop and passphrase == host_coop.special_group_passphrase:
        member_count = Coop.objects.filter(joined_group_id=group_id).count()
        joining_user = get_or_create_coop(request)
        sync_tos_on_login(request)
        if not joining_user:
            return JsonResponse({'error': 'User profile not found.'}, status=400)
        if joining_user.joined_group_id != group_id and member_count >= 6:
            return JsonResponse({'error': 'Group is full (maximum 6 users).'}, status=400)
        joining_user.joined_group_id = group_id
        joining_user.save(update_fields=['joined_group_id'])
        return JsonResponse({
            'success': True,
            'message': 'You have successfully joined!'
        })
    return JsonResponse({'error': 'Group ID or Passphrase is incorrect'})

def main(request):
    get_or_create_coop(request)
    return render(request, 'search.html')
def home_page(request):
    registration_form = RegistrationForm()
    login_form = LoginForm(request)
    if request.method == 'POST':
        if 'register_submit' in request.POST:
            registration_form = RegistrationForm(request.POST)
            if registration_form.is_valid():
                user = registration_form.save()
                login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                coop = get_or_create_coop(request)
                if coop:
                    coop.tos_privacy_accepted = True
                    coop.tos_privacy_accepted_at = timezone.now()
                    coop.save()
                return redirect('home')
        elif 'login_submit' in request.POST:
            email = request.POST.get('username')
            user = User.objects.filter(email__iexact=email).first()
            if user:
                login_form = LoginForm(request, data={
                    'username': user.username,
                    'password': request.POST.get('password')
                })
                if login_form.is_valid():
                    login(request, login_form.get_user())
                    coop = get_or_create_coop(request)
                    if coop:
                        coop.tos_privacy_accepted = True
                        coop.tos_privacy_accepted_at = timezone.now()
                        coop.save()
                    return redirect('home')
    has_accepted_tos = False
    if request.user.is_authenticated and request.user.email:
        coop = Coop.objects.filter(email__iexact=request.user.email).first()
        has_accepted_tos = bool(coop and coop.tos_privacy_accepted)
    return render(request, "home.html", {
        "has_accepted_tos": has_accepted_tos,
        "registration_form": registration_form,
        "login_form": login_form
    })
@login_required
def create_group_page(request):
    coop = get_or_create_coop(request)
    if not coop or not coop.tos_privacy_accepted:
        return redirect("home")
    return render(request, "createNewGroup.html")
@login_required
def join_group_page(request):
    coop = get_or_create_coop(request)
    if not coop or not coop.tos_privacy_accepted:
        return redirect("home")
    return render(request, "joinNewGroup.html")

@login_required
@transaction.atomic #https://www.geeksforgeeks.org/python/transaction-atomic-with-django/
#Needed because it could cause severe issues if the users are deleted while the host stays in, and vice versa
def exit_group(request):
    user = Coop.objects.get(email=request.user.email)
    group_id = user.joined_group_id or user.special_group_id
    if not group_id:
        context = {"error": "You are not in a group!"}
    else:
        game_session = GameSession.objects.filter(
            group_id=group_id,
            host=user
        ).first()
        trivia_session = TriviaSession.objects.filter(
            group_id=group_id,
            host=user
        ).first()
        if game_session or trivia_session:
            Coop.objects.filter(joined_group_id=group_id).update(
                joined_group_id=None
            )
            user.special_group_id = ""
            user.special_group_passphrase = ""
            user.joined_group_id = None
            user.save()
            GameSession.objects.filter(group_id=group_id).delete()
            TriviaSession.objects.filter(group_id=group_id).delete()
            context = {"success": "You have successfully left the group. Since you were the host, the group has been disbanded and all members have been removed."}
        else:
            user.special_group_id = ""
            user.special_group_passphrase = ""
            user.joined_group_id = None
            user.save()
            context = {"success": "You have successfully left the group"}
    return render(request,"exitGroup.html", context)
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
            saved_rank = None
            if request.user.is_authenticated:
                coop_user = Coop.objects.filter(email=request.user.email).first()
                if coop_user:
                    sync_tos_on_login(request)
                    existing = FavoriteEvent.objects.filter(
                        user=coop_user,
                        url=event["url"]
                    ).first()
                    if existing:
                        favorited_before = "Remove From Favorites"
                        game_session = GameSession.objects.filter(
                            group_id=coop_user.joined_group_id
                        ).first()
                        if game_session:
                            saved_rank = TriviaRank.objects.filter(
                                session=game_session,
                                user=coop_user,
                                favorite_event=existing
                            ).values_list("rank", flat=True).first()
                    else:
                        favorited_before = "Add to Favorites"
                else:
                    get_or_create_coop(request)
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
                "favorited_before": favorited_before,
                "saved_rank": saved_rank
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
        raw_rank = request.POST.get("raw_rank", "").strip()
        rank_val = None
        if raw_rank:
            rank_val = int(raw_rank)
            if rank_val < 1 or rank_val > 10:
                return JsonResponse(
                    {"error": "Rank must be between 1 and 10."},
                    status=400
                )
        existing = FavoriteEvent.objects.filter(
            user=coop_user,
            url=url
        ).first()
        if existing:
            TriviaRank.objects.filter(
                user=coop_user,
                favorite_event=existing
            ).delete()
            existing.delete()
            return JsonResponse({"result": "removed"})
        fav_event = FavoriteEvent.objects.create(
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
        if rank_val is not None and coop_user.joined_group_id:
            game_session = GameSession.objects.filter(
                group_id=coop_user.joined_group_id
            ).first()
            if game_session:
                TriviaRank.objects.filter(
                    session=game_session,
                    user=coop_user,
                    favorite_event=fav_event
                ).delete()
                #Destructive, but necessary to avoid same rankings.
                TriviaRank.objects.filter(
                    session=game_session,
                    user=coop_user,
                    rank=rank_val
                ).delete()
                TriviaRank.objects.create(
                    session=game_session,
                    user=coop_user,
                    favorite_event=fav_event,
                    rank=rank_val
                )
        return JsonResponse({"result": "favorited"})
    except Exception as e:
        return JsonResponse({"result": str(e)})
##https://docs.djangoproject.com/en/6.1/ref/models/querysets/
@login_required
def get_favorite_events(request):
    error = None
    events_arr = []
    email = request.user.email
    if not email:
        return JsonResponse({'error': 'An email is required.'}, status=400)
    #Different here to avoid to rewrite logic. https://stackoverflow.com/questions/1941212/how-to-use-get-or-create-in-django
    get_or_create_coop(request)
    sync_tos_on_login(request)
    try:
        coop_user = Coop.objects.get(email=request.user.email)
        favorites = FavoriteEvent.objects.filter(user=coop_user).order_by("-saved_at")
        game_session = GameSession.objects.filter(
            group_id=coop_user.joined_group_id
        ).first()
        for fav in favorites:
            saved_rank = None
            if game_session:
                trivia_rank = TriviaRank.objects.filter(
                    session=game_session,
                    user=coop_user,
                    favorite_event=fav
                ).first()
                if trivia_rank:
                    saved_rank = trivia_rank.rank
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
                "saved_rank": saved_rank,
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
@login_required
def trivia_page(request):
    coop = get_coop(request)
    if not coop or not coop.joined_group_id:
        return render(request, "trivia.html", {
            "error": "You must create or join a group before entering Trivia Mode.",
        })
    group_id = coop.joined_group_id
    members = list(
        Coop.objects.filter(joined_group_id=group_id)
        .values("id", "first_name", "email", "score", "special_group_id")
    )
    host_name = ""
    for m in members:
        if m["special_group_id"] == group_id:
            host_name = m["first_name"]
            break
    member_emails = []
    for m in members:
        member_emails.append(m["email"])
    raw_favorites = list(
        FavoriteEvent.objects.filter(user__email__in=member_emails)
        .values("id", "name", "user_id")
    )
    favorite_ids = []
    for fav in raw_favorites:
        favorite_ids.append(fav["id"])
    rankings = {}
    game_session = GameSession.objects.filter(group_id=group_id).first()
    if game_session and favorite_ids:
       ranking_arr = TriviaRank.objects.filter(
           session=game_session,
           favorite_event_id__in = favorite_ids
       ).values("favorite_event_id", "rank") #https://docs.djangoproject.com/en/6.1/topics/db/queries/
       for rank in ranking_arr:
           rankings[rank["favorite_event_id"]] = rank["rank"]
    favorites = []
    for fav in raw_favorites:
        saved_rank = rankings.get(fav["id"])
        if saved_rank is not None:
            favorites.append({
                "id": fav["id"],
                "name": fav["name"],
                "user_id": fav["user_id"],
                "rank": rankings.get(fav["id"]),
            })
    is_host = (coop.special_group_id == group_id)
    can_start_trivia = is_host and len(members) <= 6 and len(favorites) >= 2
    return render(request, "trivia.html", {
        "group_id": group_id,
        "is_host": is_host,
        "members": members,
        "favorites": favorites,
        "can_start_trivia": can_start_trivia,
        "error": None,
        "host_name": host_name
    })
@login_required
@require_POST
@transaction.atomic
def delete_account(request):
    coop = get_coop(request)
    if coop:
        group_id = coop.joined_group_id or coop.special_group_id
        if group_id:
            if GameSession.objects.filter(group_id=group_id, host=coop).exists():
                GameSession.objects.filter(group_id=group_id).delete()
            if TriviaSession.objects.filter(group_id=group_id, host=coop).exists():
                TriviaSession.objects.filter(group_id=group_id).delete()
            coop.joined_group_id = None
            coop.special_group_id = ""
            coop.special_group_passphrase = ""
            coop.save()
        user = request.user
        user.delete()
    else:
        request.user.delete()
    return redirect("home")