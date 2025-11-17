# Деплой бота на Railway.app (БЕСПЛАТНО)

Railway.app - самый простой способ задеплоить бота бесплатно и навсегда!

## Преимущества:
✅ Полностью бесплатно
✅ Работает 24/7 автоматически
✅ Простой интерфейс
✅ Автоматический деплой из GitHub
✅ Не нужно SSH

## Шаг 1: Регистрация

1. Зайдите на [railway.app](https://railway.app/)
2. Нажмите "Start a New Project"
3. Войдите через GitHub (нужен аккаунт GitHub)

## Шаг 2: Подготовка GitHub репозитория

1. Создайте репозиторий на GitHub
2. Загрузите туда файлы:
   - `bot.py`
   - `requirements.txt`
   - `Procfile`
   - Все изображения (Preview.png, succes.png, error.png, download.jpg)

## Шаг 3: Деплой на Railway

1. В Railway нажмите "New Project"
2. Выберите "Deploy from GitHub repo"
3. Выберите ваш репозиторий
4. Railway автоматически определит Python проект

## Шаг 4: Добавление переменной окружения

1. В проекте Railway откройте вкладку "Variables"
2. Добавьте переменную:
   ```
   BOT_TOKEN=7543353125:AAGfUk46smYTL6cfNFt2iuexEJaVBWNXGDI
   ```
3. Railway автоматически перезапустит бота

## Шаг 5: Готово!

Бот запустится автоматически и будет работать постоянно!

## Обновление бота

Просто загрузите изменения в GitHub - Railway автоматически обновит бота!

---

## Альтернатива: Render.com

Если Railway не подойдет, используйте Render.com:

1. Зайдите на [render.com](https://render.com/)
2. Создайте "Web Service"
3. Подключите GitHub репозиторий
4. Настройки:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python bot.py`
5. Добавьте переменную окружения `BOT_TOKEN`
6. Готово!

