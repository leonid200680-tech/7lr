from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import SimpleRouter

from shop.views import (
    AccessTokenRefreshView,
    BreedViewSet,
    CategoryViewSet,
    LoginView,
    OrderViewSet,
    PetViewSet,
    RegistrationView,
)


router = SimpleRouter()
router.register("categories", CategoryViewSet)
router.register("breeds", BreedViewSet)
router.register("pets", PetViewSet)
router.register("orders", OrderViewSet)

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="swagger"), name="home"),
    path("api/register/", RegistrationView.as_view(), name="register"),
    path("api/token/", LoginView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", AccessTokenRefreshView.as_view(), name="token_refresh"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger"),
    path("api/v1/", include(router.urls)),
]
