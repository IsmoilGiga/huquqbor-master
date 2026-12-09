"""F-6.2: advokatlar reestri adapteri ("Yuridik yordam" tizimi / e-advokat.uz). API kelishuvi (OQ-06) bo'lmaguncha
sandbox: demo reestr ro'yxati; real tekshiruvni moderator qo'lda tasdiqlaydi (AS-07)."""
from __future__ import annotations

import re

DEMO_REGISTRY = {
    # litsenziya raqami → holat (demo)
    "ADV-0001": "active", "ADV-0002": "active", "ADV-0003": "active", "ADV-0004": "active", "ADV-0005": "active",
    "ADV-0006": "active", "ADV-0007": "suspended", "ADV-0099": "suspended",
}


def lookup(license_no: str, full_name: str = "") -> dict:
    lic = (license_no or "").strip().upper()
    if lic in DEMO_REGISTRY:
        return {"source": "demo-registry", "result": DEMO_REGISTRY[lic], "license_no": lic}
    if re.fullmatch(r"[A-Z]{2,4}-?\d{3,6}", lic):
        return {"source": "manual", "result": "pending", "license_no": lic,
                "note": "Reestr API ulanmagan (OQ-06) — moderator e-advokat.uz da qo'lda tekshiradi"}
    return {"source": "manual", "result": "not_found", "license_no": lic}
