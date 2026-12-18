from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class Breed(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="breeds")
    name = models.CharField(max_length=100)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["category", "name"], name="unique_breed_per_category"),
        ]

    def __str__(self):
        return self.name


class Pet(models.Model):
    class Sex(models.TextChoices):
        FEMALE = "female", "Самка"
        MALE = "male", "Самец"
        UNKNOWN = "unknown", "Не указан"

    breed = models.ForeignKey(Breed, on_delete=models.PROTECT, related_name="pets")
    name = models.CharField(max_length=100)
    sex = models.CharField(max_length=7, choices=Sex.choices, default=Sex.UNKNOWN)
    birth_date = models.DateField(null=True, blank=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class Order(models.Model):
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orders")
    pet = models.OneToOneField(Pet, on_delete=models.PROTECT, related_name="order")
    price = models.DecimalField(max_digits=10, decimal_places=2)
    contact_phone = models.CharField(max_length=32)
    comment = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
