# Giftsenda MVP — "Умный подарок на основе соцсетей"

Вводишь ник → система парсит профиль в Instagram/TikTok → Claude анализирует интересы → получаешь персонализированные подарки.

## Стек
| Слой | Технология |
|------|-----------|
| Backend | Python + FastAPI |
| Парсинг Instagram | Apify Actor `apify/instagram-scraper` |
| Парсинг TikTok | Apify Actor `clockworks/free-tiktok-scraper` |
| LLM-анализ | Anthropic Claude (`claude-sonnet-4-20250514`) |
| Frontend | Vanilla HTML/JS (один файл, без сборки) |

---

## Быстрый старт

### 1. Установка
```bash
cd backend
pip install -r requirements.txt
```

### 2. Ключи
```bash
cp .env.example .env
# открой .env и вставь оба ключа
```

**Где взять:**

| Ключ | Ссылка | Стоимость |
|------|--------|-----------|
| `APIFY_TOKEN` | https://console.apify.com/account/integrations | $5 бесплатно при регистрации (~500+ анализов) |
| `ANTHROPIC_API_KEY` | https://console.anthropic.com/api-keys | ~$0.003 за один анализ |

> ⚡ **Без ключей** → сервер работает в **mock-режиме** с тестовыми данными. Удобно для разработки UI.

### 3. Запуск
```bash
cd backend
uvicorn main:app --reload --port 8000
```

Открой: **http://localhost:8000**

---

## Как это работает (технически)

```
Пользователь вводит @username
        ↓
FastAPI /api/analyze
        ↓
    [Apify Actor]
    Instagram: apify/instagram-scraper
    TikTok:    clockworks/free-tiktok-scraper
    → bio, посты, хэштеги, лайки
        ↓
    [Claude API]
    Промпт: "Определи интересы, выбери категории подарков"
    → interests[], gift_categories[], insight, confidence
        ↓
    [Gift Catalog]
    Маппинг: категория → конкретные подарки с ценами
        ↓
JSON-ответ → Frontend → карточки подарков
```

---

## API

### POST `/api/analyze`
```json
{
  "platform": "instagram",  // или "tiktok"
  "username": "someuser",
  "context": "подарок подруге на НГ, бюджет 3000₽"  // необязательно
}
```

**Ответ:**
```json
{
  "profile": {
    "username": "someuser",
    "bio": "...",
    "followers": 4200,
    "posts": [...]
  },
  "interests": ["Путешествия", "Кофе", "Спорт"],
  "persona_summary": "Активный городской житель...",
  "insight": "Судя по контенту, этот человек ценит...",
  "confidence": 0.87,
  "gift_categories": ["travel", "food_coffee", "fitness"],
  "gifts": [
    {
      "name": "Тревел-набор для путешествий",
      "price": "1 500 – 4 000 ₽",
      "emoji": "✈️",
      "why": "Для тех, кто постоянно в дороге"
    }
  ],
  "mode": "live"
}
```

### GET `/api/health`
Проверка статуса + режима работы.

---

## Каталог подарков

Редактируй `GIFTS` в `backend/main.py`. Доступные категории:
`fitness`, `travel`, `food_coffee`, `beauty`, `self_care`, `tech`, `creativity`, `reading`, `pets`, `music`, `home`, `general`

Добавляй реальные товары из каталога Giftsenda:
```python
"travel": [
    {
        "name": "Название товара",
        "price": "1 500 – 4 000 ₽",
        "emoji": "✈️",
        "why": "Почему это хороший подарок",
        "url": "https://giftsenda.ru/products/123"  # можно добавить
    },
]
```

---

## Roadmap

- [x] MVP: Apify парсинг + Claude анализ + каталог
- [ ] Кэш Redis (не парсить одного юзера чаще раза в час)
- [ ] Бюджетный фильтр (парсить `context` и фильтровать по цене)
- [ ] Реальные URL товаров из каталога Giftsenda
- [ ] Сохранение подборок (поделиться ссылкой)
- [ ] Webhook для интеграции с CRM
- [ ] Поддержка VK (VK API открытый)

---

## Известные ограничения

| Ограничение | Решение |
|-------------|---------|
| Instagram требует публичный профиль | Указать в UI |
| Apify ~30 сек на парсинг | Лоадер с прогрессом + кэш |
| Приватные профили недоступны | Fallback на mock или ошибка |
| TikTok иногда блокирует | Retry в Apify (автоматически) |
