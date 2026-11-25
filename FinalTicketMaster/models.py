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
    event_title = models.CharField(max_length=200)
