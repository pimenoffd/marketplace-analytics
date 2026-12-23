# Запуск закрытого демо

## Подготовка сервера

Для запуска через [compose.demo.yaml](../compose.demo.yaml) нужны готовые образы API и веб-интерфейса под архитектуру сервера. Их теги задаются через `API_IMAGE` и `WEB_IMAGE`. Укажите домен без схемы и порта в `DEMO_HOST`, сгенерируйте отдельные `DJANGO_SECRET_KEY` и `POSTGRES_PASSWORD` и храните серверный `.env` с правами `0600`.

## Запуск

Выполните команду из каталога с Compose-файлом и [nginx/demo.conf](../nginx/demo.conf).

```sh
docker compose -f compose.demo.yaml up -d --wait
```

## HTTPS и доступ

По умолчанию демо слушает `127.0.0.1:8080`. Порт можно изменить через `WEB_PORT`. Внешний прокси должен завершать HTTPS и передавать имя домена. Страница входа использует сессии Django. Nginx проверяет сессию перед выдачей интерфейса и закрывает Django Admin. API и его документация требуют сессию, а запись ещё и CSRF-токен и HTTPS-origin домена демо.

Доступ выдаётся через заранее созданные учётные записи Django. Чтобы создать обычного пользователя, откройте `docker compose -f compose.demo.yaml exec api python manage.py shell` и вызовите `get_user_model().objects.create_user(username="owner", password=getpass())` после импортов `from django.contrib.auth import get_user_model` и `from getpass import getpass`. Публичной регистрации нет.

## OpenRouter (необязательно)

Для платного OpenRouter используйте отдельный ключ с лимитом расходов. После изменения ключа пересоздайте API командой `docker compose -f compose.demo.yaml up -d --wait api`.

## Проверка перед внедрением

Перед внедрением настройте TLS, постоянный секрет Django, защищённые cookies и мониторинг ошибок. Проверьте серверные настройки через `python manage.py check --deploy`. Локальный HTTP-профиль не предназначен для внешнего доступа.
