"""
Giftsenda MVP — "Умный подарок на основе соцсетей"

Стек:
- Парсинг Instagram → Apify (apify/instagram-scraper)
- Парсинг TikTok    → Apify (clockworks/free-tiktok-scraper)
- Анализ профиля    → Claude API
- Backend           → FastAPI
"""

import os, json, asyncio, hashlib
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import httpx

app = FastAPI(title="Giftsenda API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

APIFY_TOKEN       = os.getenv("APIFY_TOKEN", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# ─── IN-MEMORY CACHE (ttl=1ч) ────────────────────────────────────────────────
_cache: dict = {}

def _cache_key(platform, username):
    return hashlib.md5(f"{platform}:{username}".encode()).hexdigest()

def _cache_get(key):
    if key in _cache:
        ts, val = _cache[key]
        if (datetime.now() - ts).seconds < 3600:
            return val
    return None

def _cache_set(key, val):
    _cache[key] = (datetime.now(), val)


# ─── GIFT CATALOG ─────────────────────────────────────────────────────────────
GIFTS = {
    "fitness":      [{"name":"Умные часы Garmin / Amazfit","price":"3 500 – 15 000 ₽","emoji":"⌚","why":"Для тех, кто следит за активностью"},
                     {"name":"Набор резинок и роллер","price":"800 – 2 500 ₽","emoji":"🏋️","why":"Тренировки дома"},
                     {"name":"Полотенце с именем + бутылка","price":"1 200 – 3 000 ₽","emoji":"💧","why":"Спортивный гифт-сет"}],
    "travel":       [{"name":"Тревел-набор для путешествий","price":"1 500 – 4 000 ₽","emoji":"✈️","why":"Для тех, кто постоянно в дороге"},
                     {"name":"Карта мира для отметок","price":"900 – 2 500 ₽","emoji":"🗺️","why":"Визуализировать маршруты"},
                     {"name":"Портативный аккумулятор","price":"1 200 – 3 500 ₽","emoji":"🔋","why":"Незаменим в путешествиях"}],
    "food_coffee":  [{"name":"Набор specialty-кофе","price":"1 000 – 3 500 ₽","emoji":"☕","why":"Для кофеманов"},
                     {"name":"Мраморная доска + ножи","price":"2 000 – 6 000 ₽","emoji":"🧀","why":"Для тех, кто любит готовить"},
                     {"name":"Подписка на кофе-клуб","price":"990 – 2 990 ₽/мес","emoji":"📦","why":"Новые вкусы каждый месяц"}],
    "beauty":       [{"name":"Корейский уходовый сет","price":"1 500 – 5 000 ₽","emoji":"🌸","why":"Тренд на K-beauty"},
                     {"name":"Нефритовый роллер + сыворотка","price":"700 – 2 200 ₽","emoji":"💚","why":"Ритуал ухода за кожей"},
                     {"name":"Набор ароматов парфюма","price":"2 000 – 8 000 ₽","emoji":"🌹","why":"Персональный аромат"}],
    "self_care":    [{"name":"Spa-набор для дома","price":"1 200 – 3 500 ₽","emoji":"🛁","why":"Расслабление и восстановление"},
                     {"name":"Аромадиффузор + эфирные масла","price":"800 – 2 500 ₽","emoji":"🕯️","why":"Атмосфера дома"},
                     {"name":"Подушка для медитации + свечи","price":"1 500 – 4 000 ₽","emoji":"🧘","why":"Mindfulness-подарок"}],
    "tech":         [{"name":"Беспроводные наушники","price":"2 500 – 12 000 ₽","emoji":"🎧","why":"Для технолюбов"},
                     {"name":"Умная колонка","price":"2 000 – 8 000 ₽","emoji":"🔊","why":"Музыка и умный дом"},
                     {"name":"LED-панель для фото","price":"1 500 – 5 000 ₽","emoji":"💡","why":"Для контент-мейкеров"}],
    "creativity":   [{"name":"Скетчбук + маркеры Copic","price":"2 000 – 5 000 ₽","emoji":"🎨","why":"Для творческих людей"},
                     {"name":"Курс на Skillbox","price":"1 990 – 9 990 ₽","emoji":"🎓","why":"Новый навык в подарок"},
                     {"name":"Фото-принт из инстаграма","price":"500 – 2 000 ₽","emoji":"📸","why":"Памятные моменты"}],
    "reading":      [{"name":"Набор книг по интересам","price":"1 500 – 4 000 ₽","emoji":"📚","why":"Для книголюбов"},
                     {"name":"Электронная книга Kindle","price":"6 000 – 12 000 ₽","emoji":"📖","why":"Библиотека в кармане"},
                     {"name":"Подписка Litres Premium","price":"399 – 899 ₽/мес","emoji":"🔖","why":"Тысячи книг онлайн"}],
    "pets":         [{"name":"Premium-корм + игрушки","price":"1 500 – 4 000 ₽","emoji":"🐾","why":"Для владельцев питомцев"},
                     {"name":"Именная миска + коврик","price":"800 – 2 500 ₽","emoji":"🐶","why":"Персонализированный подарок"},
                     {"name":"Фото-портрет питомца","price":"1 000 – 3 500 ₽","emoji":"🖼️","why":"Арт из фото"}],
    "music":        [{"name":"Виниловая пластинка","price":"1 200 – 3 500 ₽","emoji":"🎵","why":"Для меломанов"},
                     {"name":"Подписка Spotify/Яндекс Музыка","price":"169 – 299 ₽/мес","emoji":"🎶","why":"Вся музыка мира"},
                     {"name":"Мини-гитара / укулеле","price":"2 500 – 8 000 ₽","emoji":"🎸","why":"Для тех, кто хочет научиться"}],
    "home":         [{"name":"Плед + ароматические свечи","price":"1 500 – 4 000 ₽","emoji":"🏠","why":"Уют и комфорт"},
                     {"name":"Набор для чаепития","price":"900 – 3 000 ₽","emoji":"🫖","why":"Ritual of tea time"},
                     {"name":"Умная лампа с подсветкой","price":"1 200 – 3 500 ₽","emoji":"🌈","why":"Атмосфера в комнате"}],
    "general":      [{"name":"Подарочный сертификат Ozon","price":"1 000 – 5 000 ₽","emoji":"🎁","why":"Выберет сам"},
                     {"name":"Набор крафтового шоколада","price":"800 – 2 500 ₽","emoji":"🍫","why":"Универсальный подарок"},
                     {"name":"Сертификат на впечатления","price":"2 000 – 10 000 ₽","emoji":"🎟️","why":"Подарить эмоции"}],
}


# ─── APIFY HELPERS ────────────────────────────────────────────────────────────
async def apify_run_and_wait(actor_id: str, input_body: dict) -> list:
    """Запустить Apify Actor и дождаться результатов."""
    if not APIFY_TOKEN:
        return []

    async with httpx.AsyncClient(timeout=180) as client:
        # 1. Запуск
        run_resp = await client.post(
            f"https://api.apify.com/v2/acts/{actor_id}/runs?token={APIFY_TOKEN}",
            json=input_body
        )
        if run_resp.status_code not in (200, 201):
            raise HTTPException(502, f"Apify start error: {run_resp.text[:300]}")

        run_id = run_resp.json()["data"]["id"]
        dataset_id = run_resp.json()["data"]["defaultDatasetId"]

        # 2. Поллинг статуса
        for _ in range(40):
            await asyncio.sleep(4)
            s = await client.get(
                f"https://api.apify.com/v2/actor-runs/{run_id}?token={APIFY_TOKEN}"
            )
            status = s.json()["data"]["status"]
            if status == "SUCCEEDED":
                break
            elif status in ("FAILED", "ABORTED", "TIMED-OUT"):
                raise HTTPException(502, f"Apify actor failed: {status}")

        # 3. Получить данные
        items_resp = await client.get(
            f"https://api.apify.com/v2/datasets/{dataset_id}/items?token={APIFY_TOKEN}&format=json&limit=30"
        )
        return items_resp.json() if items_resp.status_code == 200 else []


# ─── INSTAGRAM SCRAPER ────────────────────────────────────────────────────────
async def scrape_instagram(username: str) -> dict:
    cache_key = _cache_key("ig", username)
    cached = _cache_get(cache_key)
    if cached:
        return cached

    if not APIFY_TOKEN:
        return _mock_instagram(username)

    # Actor: apify/instagram-scraper
    items = await apify_run_and_wait(
        "apify~instagram-scraper",
        {
            "directUrls": [f"https://www.instagram.com/{username}/"],
            "resultsType": "posts",
            "resultsLimit": 20,
            "addParentData": True,
        }
    )

    # Собрать данные профиля + посты
    profile = {}
    posts = []
    for item in items:
        if "ownerUsername" in item:
            if not profile:
                profile = {
                    "username": item.get("ownerUsername", username),
                    "fullName": item.get("ownerFullName", ""),
                    "bio": item.get("biography", ""),
                    "followers": item.get("followersCount", 0),
                }
            posts.append({
                "caption": item.get("caption", ""),
                "hashtags": item.get("hashtags", []),
                "likes": item.get("likesCount", 0),
                "comments": item.get("commentsCount", 0),
            })

    result = {**profile, "posts": posts, "platform": "instagram"}
    _cache_set(cache_key, result)
    return result


# ─── TIKTOK SCRAPER ───────────────────────────────────────────────────────────
async def scrape_tiktok(username: str) -> dict:
    cache_key = _cache_key("tt", username)
    cached = _cache_get(cache_key)
    if cached:
        return cached

    if not APIFY_TOKEN:
        return _mock_tiktok(username)

    # Actor: clockworks/free-tiktok-scraper
    items = await apify_run_and_wait(
        "clockworks~free-tiktok-scraper",
        {
            "profiles": [username],
            "resultsPerPage": 20,
            "shouldDownloadVideos": False,
            "shouldDownloadCovers": False,
        }
    )

    profile = {}
    posts = []
    for item in items:
        if not profile and "authorMeta" in item:
            m = item["authorMeta"]
            profile = {
                "username": m.get("name", username),
                "fullName": m.get("nickName", ""),
                "bio": m.get("signature", ""),
                "followers": m.get("fans", 0),
            }
        posts.append({
            "caption": item.get("text", ""),
            "hashtags": [t.get("name","") for t in item.get("hashtags", [])],
            "likes": item.get("diggCount", 0),
            "plays": item.get("playCount", 0),
        })

    result = {**profile, "posts": posts, "platform": "tiktok"}
    _cache_set(cache_key, result)
    return result


# ─── CLAUDE ANALYSIS ─────────────────────────────────────────────────────────
async def analyze_with_claude(profile_data: dict, recipient_context: str) -> dict:
    if not ANTHROPIC_API_KEY:
        return _mock_analysis(profile_data, recipient_context)

    posts_summary = "\n".join([
        f"- [{p.get('likes',0)} лайков] {p.get('caption','')[:120]} | теги: {','.join(p.get('hashtags',[])[:5])}"
        for p in profile_data.get("posts", [])[:15]
    ])

    prompt = f"""Ты — эксперт по персонализированным подаркам. Проанализируй профиль из соцсетей и предложи идеальные подарки.

ПРОФИЛЬ:
- Платформа: {profile_data.get('platform','instagram')}
- Ник: @{profile_data.get('username','')}
- Имя: {profile_data.get('fullName','')}
- Био: {profile_data.get('bio','')}
- Подписчики: {profile_data.get('followers',0):,}

ПОСЛЕДНИЕ ПОСТЫ:
{posts_summary}

КОНТЕКСТ ОТ ДАРИТЕЛЯ: {recipient_context or 'не указан'}

ДОСТУПНЫЕ КАТЕГОРИИ ПОДАРКОВ: fitness, travel, food_coffee, beauty, self_care, tech, creativity, reading, pets, music, home, general

Задача:
1. Определи TOP-3 интереса человека
2. Выбери TOP-3 категории подарков (из списка выше)
3. Напиши персональный инсайт (1-2 предложения, почему именно эти подарки)
4. Оцени уверенность 0.0-1.0

Ответь ТОЛЬКО валидным JSON без markdown:
{{
  "interests": ["интерес 1", "интерес 2", "интерес 3"],
  "gift_categories": ["category1", "category2", "category3"],
  "insight": "Текст персонального инсайта...",
  "confidence": 0.85,
  "persona_summary": "Краткий портрет человека (1 предложение)"
}}"""

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 800,
                "messages": [{"role": "user", "content": prompt}]
            }
        )

    if resp.status_code != 200:
        raise HTTPException(502, f"Claude API error: {resp.status_code}")

    raw = resp.json()["content"][0]["text"].strip()
    raw = raw.replace("```json","").replace("```","").strip()
    return json.loads(raw)


# ─── MOCK DATA ────────────────────────────────────────────────────────────────
def _mock_instagram(username: str) -> dict:
    return {
        "username": username, "fullName": f"{username.title()} Demo",
        "bio": "Coffee lover ☕ | Traveler ✈️ | Yoga & wellness 🧘 | Based in Moscow",
        "followers": 4200, "platform": "instagram",
        "posts": [
            {"caption": "Morning coffee ritual ☕ Nothing beats a good espresso to start the day #coffee #morningroutine", "hashtags": ["coffee","morningroutine","lifestyle"], "likes": 342},
            {"caption": "Weekend escape to the mountains 🏔️ #travel #hiking #nature", "hashtags": ["travel","hiking","nature"], "likes": 521},
            {"caption": "Yoga session at sunrise 🌅 #yoga #wellness #selfcare", "hashtags": ["yoga","wellness","selfcare"], "likes": 289},
            {"caption": "Home workout done! 💪 #fitness #gym #workout", "hashtags": ["fitness","gym","workout"], "likes": 198},
            {"caption": "Trying new skincare routine 🌸 #beauty #skincare #kbeauty", "hashtags": ["beauty","skincare","kbeauty"], "likes": 445},
        ]
    }

def _mock_tiktok(username: str) -> dict:
    return {
        "username": username, "fullName": f"{username.title()} Demo",
        "bio": "Готовлю вкусно 👨‍🍳 | Путешествую | Делюсь лайфхаками",
        "followers": 12800, "platform": "tiktok",
        "posts": [
            {"caption": "Рецепт идеального завтрака 🍳 #еда #рецепты #готовим", "hashtags": ["еда","рецепты","готовим"], "likes": 1240, "plays": 45000},
            {"caption": "Топ-5 мест в Стамбуле 🇹🇷 #travel #путешествия #стамбул", "hashtags": ["travel","путешествия","стамбул"], "likes": 3200, "plays": 120000},
            {"caption": "Утренняя рутина продуктивного человека ☀️ #selfcare #morning", "hashtags": ["selfcare","morning","routine"], "likes": 890, "plays": 32000},
        ]
    }

def _mock_analysis(profile_data: dict, context: str) -> dict:
    bio = profile_data.get("bio","").lower()
    cats = []
    if any(w in bio for w in ["coffee","кофе","tea","чай","cook","готов"]): cats.append("food_coffee")
    if any(w in bio for w in ["travel","путешеств","trip","adventure"]): cats.append("travel")
    if any(w in bio for w in ["fitness","gym","yoga","спорт","workout"]): cats.append("fitness")
    if any(w in bio for w in ["beauty","skincare","уход","косметик"]): cats.append("beauty")
    if any(w in bio for w in ["wellness","mindful","self","spa"]): cats.append("self_care")
    if not cats: cats = ["general","travel","self_care"]
    cats = (cats + ["general"])[:3]
    return {
        "interests": ["Путешествия", "Здоровый образ жизни", "Кофейная культура"],
        "gift_categories": cats,
        "insight": f"Судя по контенту @{profile_data.get('username','')}, этот человек ценит качественный отдых и осознанный образ жизни — подарки должны добавлять удовольствие в повседневные ритуалы.",
        "confidence": 0.78,
        "persona_summary": "Активный городской житель с интересом к путешествиям и здоровому образу жизни."
    }


# ─── SCHEMAS ─────────────────────────────────────────────────────────────────
class AnalyzeRequest(BaseModel):
    platform: str          # "instagram" | "tiktok"
    username: str
    context: Optional[str] = ""   # "подарок девушке на НГ"

class GiftItem(BaseModel):
    name: str; price: str; emoji: str; why: str

class AnalyzeResponse(BaseModel):
    profile: dict
    interests: list[str]
    persona_summary: str
    insight: str
    confidence: float
    gift_categories: list[str]
    gifts: list[GiftItem]
    mode: str   # "live" | "mock"


# ─── ROUTES ──────────────────────────────────────────────────────────────────
@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze(req: AnalyzeRequest):
    username = req.username.lstrip("@").strip()
    if not username:
        raise HTTPException(400, "username required")

    # 1. Парсинг
    if req.platform == "instagram":
        profile = await scrape_instagram(username)
    elif req.platform == "tiktok":
        profile = await scrape_tiktok(username)
    else:
        raise HTTPException(400, "platform must be instagram or tiktok")

    # 2. Анализ
    analysis = await analyze_with_claude(profile, req.context or "")

    # 3. Собрать подарки
    gifts = []
    for cat in analysis.get("gift_categories", ["general"])[:3]:
        for g in GIFTS.get(cat, GIFTS["general"])[:2]:
            gifts.append(GiftItem(**g))

    mode = "live" if (APIFY_TOKEN and ANTHROPIC_API_KEY) else "mock"
    return AnalyzeResponse(
        profile=profile,
        interests=analysis.get("interests", []),
        persona_summary=analysis.get("persona_summary", ""),
        insight=analysis.get("insight", ""),
        confidence=analysis.get("confidence", 0.7),
        gift_categories=analysis.get("gift_categories", []),
        gifts=gifts,
        mode=mode,
    )


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "apify": bool(APIFY_TOKEN),
        "claude": bool(ANTHROPIC_API_KEY),
        "mode": "live" if (APIFY_TOKEN and ANTHROPIC_API_KEY) else "mock",
        "gift_categories": list(GIFTS.keys()),
    }

# Static files (frontend)
app.mount("/", StaticFiles(directory="../frontend", html=True), name="static")
