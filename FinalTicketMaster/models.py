from django.db import models

# Create your models here.
class Coop(models.Model):
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    special_group_id = models.CharField(max_length=9)
    special_group_passphrase = models.TextField()
    joined_group_id = models.CharField(max_length=9, blank=True, null=True)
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
