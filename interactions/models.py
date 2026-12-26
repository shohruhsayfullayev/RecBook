from django.conf import settings
from django.db import models


class Feedback(models.Model):
    SHELVES = [
        ("want", "Want to Read"),
        ("reading", "Currently Reading"),
        ("read", "Already Read"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    book = models.ForeignKey("books.Book", on_delete=models.CASCADE)
    shelf = models.CharField(max_length=10, choices=SHELVES, blank=True)
    favorite = models.BooleanField(default=False)
    opinion = models.SmallIntegerField(default=0)
    rating = models.SmallIntegerField(null=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "book"], name="one_feedback"),
            models.CheckConstraint(
                condition=models.Q(rating__range=(1, 5)), name="stars_range"
            ),
            models.CheckConstraint(
                condition=models.Q(opinion__in=[-1, 0, 1]), name="valid_opinion"
            ),
            models.CheckConstraint(
                condition=models.Q(shelf__in=["", "want", "reading", "read"]),
                name="valid_shelf",
            ),
        ]
