from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from .models import Breed, Category, Order, Pet


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, style={"input_type": "password"})

    class Meta:
        model = get_user_model()
        fields = ["id", "username", "password"]

    def validate_username(self, username):
        user_model = self.Meta.model
        username = user_model.normalize_username(username)
        if user_model.objects.filter(username__iexact=username).exists():
            raise serializers.ValidationError("Это имя пользователя уже занято.")
        return username

    def validate(self, attrs):
        user = self.Meta.model(username=attrs["username"])
        try:
            password_validation.validate_password(attrs["password"], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        return attrs

    def create(self, validated_data):
        users = self.Meta.model.objects
        try:
            with transaction.atomic():
                return users.create_user(**validated_data)
        except IntegrityError as error:
            if users.filter(username=validated_data["username"]).exists():
                raise serializers.ValidationError({"username": "Это имя пользователя уже занято."}) from error
            raise


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "description"]


class BreedSerializer(serializers.ModelSerializer):
    class Meta:
        model = Breed
        fields = ["id", "category", "name"]


class PetSerializer(serializers.ModelSerializer):
    available = serializers.BooleanField(read_only=True)

    class Meta:
        model = Pet
        fields = ["id", "breed", "name", "sex", "birth_date", "description", "price", "available"]

    def validate_birth_date(self, value):
        if value is not None and value > timezone.localdate():
            raise serializers.ValidationError("Дата рождения не может быть в будущем.")
        return value


class OrderSerializer(serializers.ModelSerializer):
    pet = serializers.PrimaryKeyRelatedField(queryset=Pet.objects.all())

    class Meta:
        model = Order
        fields = ["id", "customer", "pet", "price", "contact_phone", "comment", "created_at"]
        read_only_fields = ["customer", "price", "created_at"]

    def validate_pet(self, value):
        if self.instance is not None and value.pk != self.instance.pet_id:
            raise serializers.ValidationError("Питомца в существующем заказе изменить нельзя.")
        return value
