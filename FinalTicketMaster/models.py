from django.db import models
from django.contrib.auth.models import User
# Create your models here.
class Coop(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE) #Prevents two users with same details from register
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    special_group_id = models.CharField(max_length=9)
    special_group_passphrase = models.TextField()
    joined_group_id = models.CharField(max_length=9, blank=True, null=True)
    score = models.IntegerField(default=0)
    tos_privacy_accepted = models.BooleanField(default=False)
    tos_privacy_accepted_at = models.DateTimeField(null=True, blank=True)
    #https://docs.djangoproject.com/en/6.1/topics/db/examples/many_to_one/
class EventVote(models.Model):
    event_title = models.CharField(max_length=200)
class Voter(models.Model):
    special_user = models.ForeignKey(Coop, on_delete=models.CASCADE)
    event = models.ForeignKey(EventVote, on_delete=models.CASCADE)
    #unique=true not good here, because it would people from voting again, when I just needed
    #to clamp down how many times they could vote for one event.
    yes_or_no = models.BooleanField()
    selected_at = models.DateTimeField(auto_now_add=True)
    #https://www.reddit.com/r/django/comments/ug09xf/difference_between_unique_constraint_and/
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['special_user', 'event'],
                name='unique_special_user'
            )
        ]
class GameSession(models.Model):
    MODE_CHOICES = [
        ("voting", "Voting"),
        ("trivia", "Trivia"),
    ]
    PHASE_CHOICES = [
        ("lobby", "Lobby"),
        ("countdown", "10s Countdown"),
        ("active", "Active Round"),
        ("finished", "Finished"),
    ]

    group_id = models.CharField(max_length=9, unique=True)
    host = models.ForeignKey(Coop, on_delete=models.CASCADE, related_name="hosted_sessions")
    mode = models.CharField(max_length=10, choices=MODE_CHOICES, default="voting")
    phase = models.CharField(max_length=15, choices=PHASE_CHOICES, default="lobby")
    total_rounds = models.PositiveSmallIntegerField(default=1)  # max 10
    current_round = models.PositiveSmallIntegerField(default=0)
    phase_ends_at = models.DateTimeField(null=True, blank=True)
    active_trivia_pack_owner = models.ForeignKey(
        Coop,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="active_trivia_packs",
    )
class PoolEvent(models.Model):
    session = models.ForeignKey(GameSession, on_delete=models.CASCADE, related_name="pool_events")
    submitted_by = models.ForeignKey(Coop, on_delete=models.CASCADE, related_name="submitted_events")
    favorite_event = models.ForeignKey("FavoriteEvent", on_delete=models.CASCADE)
    is_expired = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "favorite_event"],
                name="unique_pool_event_per_session",
            )
        ]
class RoundVote(models.Model):
    session = models.ForeignKey(GameSession, on_delete=models.CASCADE)
    round_number = models.PositiveSmallIntegerField()
    voter = models.ForeignKey(Coop, on_delete=models.CASCADE)
    pool_event = models.ForeignKey(PoolEvent, on_delete=models.CASCADE)
    vote_yes = models.BooleanField()
    voted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "round_number", "voter", "pool_event"],
                name="unique_vote_per_round_user_event",
            )
        ]

class TriviaRank(models.Model):
    session = models.ForeignKey(GameSession, on_delete=models.CASCADE)
    user = models.ForeignKey(Coop, on_delete=models.CASCADE, related_name="trivia_ranks")
    favorite_event = models.ForeignKey("FavoriteEvent", on_delete=models.CASCADE)
    rank = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "user", "favorite_event"],
                name="unique_trivia_event_per_user_session",
            ),
            models.UniqueConstraint(
                fields=["session", "user", "rank"],
                name="unique_trivia_rank_per_user_session",
            ),
        ]

class FavoriteEvent(models.Model):
    user = models.ForeignKey(
        Coop,
        to_field="email",
        on_delete=models.CASCADE,
        related_name="favorite_events",
    )
    name = models.CharField(max_length=255)
    url = models.URLField(max_length=500)
    image = models.URLField(max_length=500, blank=True, null=True)
    date = models.CharField(max_length=50, blank=True)
    date_time = models.CharField(max_length=50, blank=True)
    venue_name = models.CharField(max_length=255, blank=True)
    address_line = models.CharField(max_length=255, blank=True)
    venue_city = models.CharField(max_length=100, blank=True)
    venue_state = models.CharField(max_length=100, blank=True)
    saved_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "url"],
                name="unique_favorite_event_per_user",
            )
        ]
    def __str__(self):
        return f"{self.name} ({self.user.email})"
class TriviaSession(models.Model):
    PHASE_CHOICES = [
        ("lobby", "Lobby"),
        ("active", "Active"),
        ("finished", "Finished"),
    ]

    group_id = models.CharField(max_length=9, unique=True)
    host = models.ForeignKey(Coop, on_delete=models.CASCADE, related_name="hosted_trivia_sessions")
    pack_owner = models.ForeignKey(
        Coop,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="trivia_packs",
    )
    phase = models.CharField(max_length=15, choices=PHASE_CHOICES, default="lobby")
    ends_at = models.DateTimeField(null=True, blank=True)
    event_a = models.ForeignKey(
        "FavoriteEvent",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="trivia_event_a",
    )
    event_b = models.ForeignKey(
        "FavoriteEvent",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="trivia_event_b",
    )
    event_ids = models.JSONField(default=list, blank=True) #I needed to store multiple event ids to swap for event_a and event_b.
    round_index = models.PositiveSmallIntegerField(default=0)


class TriviaPick(models.Model):
    session = models.ForeignKey(TriviaSession, on_delete=models.CASCADE, related_name="picks")
    player = models.ForeignKey(Coop, on_delete=models.CASCADE, related_name="trivia_picks")
    chosen_event = models.ForeignKey("FavoriteEvent", on_delete=models.CASCADE)
    picked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "player"],
                name="unique_trivia_pick_per_player_session",
            )
        ]