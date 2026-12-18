from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import Breed, Category, Pet


PASSWORD = "test-password-5c0c435b"


class ShopAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.customer = users.create_user(username="customer", password=PASSWORD)
        cls.other_customer = users.create_user(username="other", password=PASSWORD)
        cls.staff = users.create_user(username="staff", password=PASSWORD, is_staff=True)
        cls.category = Category.objects.create(name="Кошки")
        cls.breed = Breed.objects.create(category=cls.category, name="Мейн-кун")
        cls.pet = Pet.objects.create(breed=cls.breed, name="Луна", price="45000.00")

    def authenticate(self, user):
        response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": user.username, "password": PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        return response.data

    def test_jwt_and_pagination_on_every_collection(self):
        catalog = {"category": self.category, "breed": self.breed, "pet": self.pet}
        Category.objects.create(name="Собаки")
        for resource, instance in catalog.items():
            with self.subTest(resource=resource):
                collection = reverse(f"{resource}-list")
                detail = reverse(f"{resource}-detail", args=[instance.pk])
                response = self.client.get(collection, {"page_size": 1})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(set(response.data), {"count", "next", "previous", "results"})
                self.assertEqual(len(response.data["results"]), 1)
                self.assertEqual(self.client.get(detail).data["id"], instance.pk)
                self.assertEqual(self.client.post(collection, {}, format="json").status_code, 401)
                self.assertEqual(self.client.delete(detail).status_code, 401)

        response = self.client.get(reverse("category-list"), {"page_size": 1, "page": 2})
        self.assertEqual(response.data["count"], 2)
        self.assertIsNotNone(response.data["previous"])
        self.assertEqual(response.data["results"][0]["name"], "Собаки")

        orders = reverse("order-list")
        self.assertEqual(self.client.get(orders).status_code, 401)
        self.assertEqual(self.client.post(orders, {}, format="json").status_code, 401)

        tokens = self.authenticate(self.customer)
        response = self.client.post(
            reverse("token_refresh"), {"refresh": tokens["refresh"]}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        response = self.client.get(orders, {"page_size": 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.data), {"count", "next", "previous", "results"})

    def test_catalog_crud_requires_staff_for_writes(self):
        self.authenticate(self.customer)
        response = self.client.post(reverse("category-list"), {"name": "Птицы"}, format="json")
        self.assertEqual(response.status_code, 403)

        self.authenticate(self.staff)
        created = []
        for resource, fields in [
            ("category", {"name": "Птицы"}),
            ("breed", {"name": "Корелла"}),
            ("pet", {"name": "Кеша", "price": "12000.00"}),
        ]:
            if resource == "breed":
                fields["category"] = created[-1][1]
            elif resource == "pet":
                fields["breed"] = created[-1][1]
            response = self.client.post(reverse(f"{resource}-list"), fields, format="json")
            self.assertEqual(response.status_code, 201)
            created.append((resource, response.data["id"]))
            detail = reverse(f"{resource}-detail", args=[response.data["id"]])
            self.assertEqual(self.client.get(detail).status_code, 200)
            response = self.client.patch(detail, {"name": fields["name"] + " 2"}, format="json")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["name"], fields["name"] + " 2")
            response = self.client.put(detail, fields, format="json")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["name"], fields["name"])

        self.assertEqual(
            self.client.delete(reverse("category-detail", args=[created[0][1]])).status_code, 409
        )
        for resource, identifier in reversed(created):
            self.assertEqual(
                self.client.delete(reverse(f"{resource}-detail", args=[identifier])).status_code, 204
            )

    def test_order_ownership_availability_and_price(self):
        self.authenticate(self.customer)
        orders = reverse("order-list")
        pet_detail = reverse("pet-detail", args=[self.pet.pk])
        payload = {"pet": self.pet.pk, "contact_phone": "+79000000000", "price": "1.00"}
        response = self.client.post(orders, payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["customer"], self.customer.pk)
        self.assertEqual(response.data["price"], "45000.00")
        detail = reverse("order-detail", args=[response.data["id"]])
        self.assertFalse(self.client.get(pet_detail).data["available"])
        self.assertEqual(self.client.get(detail).status_code, 200)
        response = self.client.patch(detail, {"comment": "Самовывоз"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["comment"], "Самовывоз")

        self.authenticate(self.other_customer)
        self.assertEqual(self.client.get(orders).data["count"], 0)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.patch(detail, {"comment": "Другой"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(detail).status_code, 404)
        self.assertEqual(self.client.post(orders, payload, format="json").status_code, 409)

        self.authenticate(self.staff)
        self.assertEqual(self.client.get(orders).data["count"], 1)
        self.assertEqual(self.client.delete(pet_detail).status_code, 409)

        self.authenticate(self.customer)
        self.assertEqual(self.client.delete(detail).status_code, 204)
        self.assertTrue(self.client.get(pet_detail).data["available"])

    def test_openapi_declares_public_reads_and_protected_actions(self):
        response = self.client.get(reverse("schema"), {"format": "json"})
        self.assertEqual(response.status_code, 200)
        schema = response.json()
        self.assertEqual(schema["components"]["securitySchemes"]["jwtAuth"]["scheme"], "bearer")
        for resource in ["categories", "breeds", "pets", "orders"]:
            with self.subTest(resource=resource):
                path = schema["paths"][f"/api/v1/{resource}/"]
                detail = schema["paths"][f"/api/v1/{resource}/{{id}}/"]
                read_security = [{"jwtAuth": []}] if resource == "orders" else [{"jwtAuth": []}, {}]
                self.assertCountEqual(path["get"]["security"], read_security)
                self.assertCountEqual(detail["get"]["security"], read_security)
                self.assertEqual(path["post"]["security"], [{"jwtAuth": []}])
                self.assertEqual(detail["delete"]["security"], [{"jwtAuth": []}])
                self.assertEqual({param["name"] for param in path["get"]["parameters"]}, {"page", "page_size"})
        register = schema["paths"]["/api/register/"]["post"]
        self.assertIn("201", register["responses"])
        self.assertEqual(register["security"], [{}])
        self.assertTrue(schema["components"]["schemas"]["Registration"]["properties"]["password"]["writeOnly"])

        groups = {
            "Аккаунт и токены": ["/api/register/", "/api/token/", "/api/token/refresh/"],
            "Категории": ["/api/v1/categories/", "/api/v1/categories/{id}/"],
            "Породы": ["/api/v1/breeds/", "/api/v1/breeds/{id}/"],
            "Питомцы": ["/api/v1/pets/", "/api/v1/pets/{id}/"],
            "Заказы": ["/api/v1/orders/", "/api/v1/orders/{id}/"],
        }
        self.assertEqual([tag["name"] for tag in schema["tags"]], list(groups))
        for group, paths in groups.items():
            for path in paths:
                for operation in schema["paths"][path].values():
                    self.assertEqual(operation["tags"], [group])

        self.assertContains(self.client.get(reverse("swagger")), '"docExpansion": "none"')

    def test_swagger_replaces_storefront_pages(self):
        self.assertRedirects(self.client.get(reverse("home")), reverse("swagger"))
        for path in ["/register/", "/register/complete/", f"/pets/{self.pet.pk}/"]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_api_registration_creates_customer_who_can_get_jwt(self):
        registration = reverse("register")
        data = {"username": "new-customer", "password": PASSWORD, "is_staff": True}
        weak_password = self.client.post(registration, {**data, "password": "123"}, format="json")
        self.assertEqual(weak_password.status_code, 400)
        self.assertIn("password", weak_password.data)
        self.assertFalse(get_user_model().objects.filter(username="new-customer").exists())

        response = self.client.post(registration, data, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("password", response.data)

        user = get_user_model().objects.get(username="new-customer")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(user.is_staff)
        duplicate = self.client.post(registration, {**data, "username": "NEW-CUSTOMER"}, format="json")
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("username", duplicate.data)
        self.assertEqual(get_user_model().objects.filter(username__iexact="new-customer").count(), 1)

        tokens = self.client.post(
            reverse("token_obtain_pair"),
            {"username": user.username, "password": PASSWORD},
            format="json",
        )
        self.assertEqual(tokens.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens.data['access']}")
        self.assertEqual(self.client.get(reverse("order-list")).status_code, 200)
        self.assertEqual(self.client.post(reverse("pet-list"), {}, format="json").status_code, 403)
