
from django.contrib import admin
from .models import (
    Coop,
    EventVote,
    Voter,
    GameSession,
    PoolEvent,
    RoundVote,
    TriviaRank,
    FavoriteEvent,
    TriviaSession,
    TriviaPick,
)

admin.site.register([
    Coop,
    EventVote,
    Voter,
    GameSession,
    PoolEvent,
    RoundVote,
    TriviaRank,
    FavoriteEvent,
    TriviaSession,
    TriviaPick,
])
