# Интернет-магазин домашних животных

Вариант 9. Django 5.2, Django REST Framework, Simple JWT, SQLite и Swagger UI.

Категория содержит породы, порода объединяет питомцев, а заказ связывает конкретного питомца с покупателем. У питомца может быть один заказ. Цена фиксируется при оформлении в рублях, а поле `available` показывает, можно ли оформить заказ. Удаление заказа освобождает питомца.

## Запуск Vue-клиента

1. Запустите Django на порту 8000 по инструкции ниже.
2. Установите Node.js 22.12 или новее. Во втором окне PowerShell из папки проекта выполните:

   ```powershell
   cd frontend
   npm.cmd install
   npm.cmd run dev
   ```

3. Откройте [сайт](http://127.0.0.1:5173/). Каталог можно просматривать сразу. Для заказов войдите или создайте аккаунт через «Зарегистрироваться». Для изменения каталога войдите как сотрудник или суперпользователь.

Весь интерфейс, маршруты, формы и запросы находятся в `frontend/src/App.vue`. `frontend/index.html` запускает Vue. Vite пересылает запросы `/api/...` на Django.

Вход получает пару JWT через `POST /api/token/`. Клиент хранит её в `sessionStorage` и передаёт access-токен при запросах авторизованного пользователя. По ответу `OPTIONS /api/v1/categories/` клиент определяет, доступно ли создание записей каталога. Права на каждую операцию проверяет Django.

## Запуск

Установите Python 3.12 или 3.13. Из папки проекта выполните в PowerShell:

```powershell
python -m venv .venv
& ./.venv/Scripts/python.exe -m pip install -r requirements.txt
$env:DJANGO_DEBUG = "1"
& ./.venv/Scripts/python.exe manage.py migrate
& ./.venv/Scripts/python.exe manage.py createsuperuser
& ./.venv/Scripts/python.exe manage.py runserver
```

Для Linux или macOS используйте `python3 -m venv .venv`, `export DJANGO_DEBUG=1` и `./.venv/bin/python` вместо `./.venv/Scripts/python.exe`.

Суперпользователь может заполнять каталог через Swagger. Чтобы создать учётную запись покупателя, отправьте `username` и `password` на `POST /api/register/`. При успехе сервер вернёт `201` с идентификатором и именем пользователя. С этими данными для входа можно получить JWT на `POST /api/token/`.

## Swagger и JWT

1. Откройте [Swagger UI](http://127.0.0.1:8000/api/docs/).
2. Разверните `POST /api/token/`, нажмите **Try it out**, введите `username` и `password`, затем нажмите **Execute**.
3. Скопируйте значение `access`, нажмите **Authorize**, вставьте токен в поле `jwtAuth` без префикса `Bearer` и подтвердите. Swagger сам добавит заголовок.
4. Выполните `GET /api/v1/orders/`, чтобы проверить запрос с JWT. Для заполнения каталога используйте JWT сотрудника и создайте категорию, породу и питомца по порядку.
5. Когда срок действия `access` истечёт, отправьте `{"refresh": "<refresh-токен>"}` на `POST /api/token/refresh/` и замените токен в Swagger.

Списки и отдельные записи категорий, пород и питомцев можно читать без учётной записи. Для операций записи и всех запросов к заказам отправляйте `Authorization: Bearer <access-токен>`. Для регистрации, получения и обновления токена заголовок не нужен. JSON передаётся с `Content-Type: application/json`. [Схема OpenAPI в JSON](http://127.0.0.1:8000/api/schema/?format=json) доступна для генерации клиента.

## Ресурсы

| Список и создание | Метод по идентификатору | Кто может пользоваться |
| --- | --- | --- |
| `GET, POST /api/v1/categories/` | `GET, PUT, PATCH, DELETE /api/v1/categories/{id}/` | Чтение публичное, запись доступна сотрудникам с JWT |
| `GET, POST /api/v1/breeds/` | `GET, PUT, PATCH, DELETE /api/v1/breeds/{id}/` | Чтение публичное, запись доступна сотрудникам с JWT |
| `GET, POST /api/v1/pets/` | `GET, PUT, PATCH, DELETE /api/v1/pets/{id}/` | Чтение публичное, запись доступна сотрудникам с JWT |
| `GET, POST /api/v1/orders/` | `GET, PUT, PATCH, DELETE /api/v1/orders/{id}/` | Покупатель управляет своими заказами, сотрудник видит и может редактировать все |

Примеры тел запроса для последовательного создания записей. Подставьте идентификаторы из ответов API.

| Ресурс | JSON |
| --- | --- |
| Категория | `{"name":"Кошки"}` |
| Порода | `{"category":1,"name":"Мейн-кун"}` |
| Питомец | `{"breed":1,"name":"Луна","sex":"female","price":"45000.00"}` |
| Заказ | `{"pet":1,"contact_phone":"+79000000000","comment":"Самовывоз"}` |

В заказе можно изменить телефон и комментарий. При `PUT` передайте исходный `pet` и новый `contact_phone`. Повторный заказ того же питомца и удаление записи со связанными объектами возвращают `409 Conflict`.

Все списки возвращают `count`, `next`, `previous` и `results`. Параметры `page` и `page_size` задают страницу и её размер. По умолчанию выдаётся 10 записей, максимум 100. Пример запроса — `GET /api/v1/pets/?page=1&page_size=5`.

В режиме разработки разрешены запросы из браузера с `localhost` и `127.0.0.1` на портах 3000 и 5173. Для другого адреса задайте `DJANGO_CORS_ALLOWED_ORIGINS` со списком источников через запятую. При развёртывании задайте `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` и настройте HTTPS. Для раздачи файлов Swagger при выключенном `DJANGO_DEBUG` соберите их командой `manage.py collectstatic` и настройте раздачу `/static/`.

## Проверки

```powershell
& ./.venv/Scripts/python.exe manage.py test
& ./.venv/Scripts/python.exe manage.py spectacular --file schema.yml --validate --fail-on-warn
```
