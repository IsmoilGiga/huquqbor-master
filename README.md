# HuquqBor

Yuridik yordam platformasi: Django + DRF backend, React (Vite) frontend.

## Tuzilma

```
huquqbor/
├── app/            # yagona Django ilovasi
│   ├── models/     # ma'lumotlar modellari (bo'limlar bo'yicha)
│   ├── views/      # API view'lar
│   ├── services/   # biznes logika, AI, to'lovlar, bot
│   ├── management/commands/   # run, seed_demo, run_bot, run_scheduler
│   ├── migrations/
│   ├── fonts/      # PDF uchun shriftlar
│   ├── admin.py  apps.py  urls.py  tests.py
├── root/           # loyiha sozlamalari: settings, urls, wsgi, asgi
├── templates/      # frontend: React manba kodi (src/) + tayyor sayt (dist/ — Django o'zi beradi)
├── manage.py
├── requirements.txt
└── run.bat
```

## Ishga tushirish

**PyCharm:** loyihani oching → yuqorida "Install requirements" chiqsa bosing →
o'ng yuqoridagi ro'yxatdan **HuquqBor** ni tanlab ▶ Run bosing.
Kutubxonalar o'rnatilmagan bo'lsa ham `manage.py` ularni o'zi o'rnatadi.

**Terminal / ikki marta bosish:** `run.bat`

Sayt: http://127.0.0.1:8000 · API hujjati: http://127.0.0.1:8000/api/docs/

Birinchi ishga tushishda avtomatik: `.env` yaratiladi, baza (`db.sqlite3`) tuziladi, demo ma'lumotlar yuklanadi.

## Boshqa buyruqlar (PyCharm Run ro'yxatida ham bor)

| Nima | Buyruq |
|---|---|
| Telegram bot | `python manage.py run_bot` |
| Rejalashtiruvchi | `python manage.py run_scheduler` |
| Testlar | PyCharm'da **Tests** (yoki `pytest app/tests.py --ds=root.settings`) |
| Bazani noldan | `db.sqlite3` ni o'chirib, qayta ishga tushiring |

## Demo kirish (SMS kodi ekranda ko'rinadi)

| Rol | Telefon |
|---|---|
| Mijoz | +998 90 000 00 01 |
| Yurist | +998 90 100 00 03 |
| Biznes | +998 90 000 00 03 |
| Admin | +998 90 500 00 01 |

## Frontendni o'zgartirsangiz

```
cd templates
npm install
npm run build     # natija templates/dist/ ga tushadi
```

## Gemini

[Подключение Gemini к юридическому навигатору](GEMINI-RU.md)
