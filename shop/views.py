from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef
from django.db.models.deletion import ProtectedError
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import generics, status, viewsets
from rest_framework.exceptions import APIException
from rest_framework.permissions import SAFE_METHODS, AllowAny
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import Breed, Category, Order, Pet
from .permissions import CatalogPermission
from .serializers import (
    BreedSerializer,
    CategorySerializer,
    OrderSerializer,
    PetSerializer,
    RegistrationSerializer,
)


@extend_schema_view(post=extend_schema(tags=["Аккаунт и токены"], summary="Зарегистрировать покупателя"))
class RegistrationView(generics.CreateAPIView):
    """Создаёт учётную запись покупателя."""

    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = RegistrationSerializer


@extend_schema_view(post=extend_schema(tags=["Аккаунт и токены"], summary="Получить JWT"))
class LoginView(TokenObtainPairView):
    pass


@extend_schema_view(post=extend_schema(tags=["Аккаунт и токены"], summary="Обновить access-токен"))
class AccessTokenRefreshView(TokenRefreshView):
    pass


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"


@extend_schema_view(
    destroy=extend_schema(responses={
        204: None,
        409: OpenApiResponse(description="У записи есть связанные объекты."),
    }),
)
class CatalogViewSet(viewsets.ModelViewSet):
    permission_classes = [CatalogPermission]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [AllowAny()]
        return super().get_permissions()

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as error:
            raise Conflict("У записи есть связанные объекты.") from error


@extend_schema(tags=["Категории"])
class CategoryViewSet(CatalogViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


@extend_schema(tags=["Породы"])
class BreedViewSet(CatalogViewSet):
    queryset = Breed.objects.all()
    serializer_class = BreedSerializer


@extend_schema(tags=["Питомцы"])
class PetViewSet(CatalogViewSet):
    queryset = Pet.objects.annotate(available=~Exists(Order.objects.filter(pet_id=OuterRef("pk"))))
    serializer_class = PetSerializer

    def perform_create(self, serializer):
        pet = serializer.save()
        pet.available = True


@extend_schema(tags=["Заказы"])
class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.all()
    serializer_class = OrderSerializer

    def get_queryset(self):
        if self.request.user.is_staff:
            return self.queryset.all()
        return self.queryset.filter(customer=self.request.user)

    @extend_schema(responses={
        201: OrderSerializer,
        409: OpenApiResponse(description="На питомца уже оформлен заказ."),
    })
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        pet = serializer.validated_data["pet"]
        try:
            with transaction.atomic():
                serializer.save(customer=self.request.user, price=pet.price)
        except IntegrityError as error:
            if Order.objects.filter(pet=pet).exists():
                raise Conflict("На питомца уже оформлен заказ.") from error
            raise
