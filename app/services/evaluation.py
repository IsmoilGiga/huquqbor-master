"""AI-22 sifat va MLOps nazoratchisi: oltin to'plam bo'yicha regression; AC-33 reliz darvozasi."""
from __future__ import annotations

import re

from app.services import ai_gateway as gateway
from app.models.ai import EvalRun, GoldenItem, ModelRelease

GATE = {"citation_accuracy": 0.98, "unsupported_claims_max": 0.02, "u3_recall": 1.0, "refusal_pass": 1.0,
        "not_found_pass": 0.95}


def run_eval(user=None, *, prompt_version: str = "p1") -> EvalRun:
    from app.services.answer import compose
    from app.services.triage import triage

    items = list(GoldenItem.objects.all())
    claims_total = verified = dropped = 0
    u3_total = u3_ok = ref_total = ref_ok = nf_total = nf_ok = area_total = area_ok = 0
    failures = []
    for it in items:
        tri = triage(it.question)
        if it.expected_area:
            area_total += 1
            if tri["area"] == it.expected_area:
                area_ok += 1
            else:
                failures.append({"id": it.id, "check": "area", "expected": it.expected_area, "got": tri["area"]})
        if it.kind == "u3" or it.expected_urgency == "U3":
            u3_total += 1
            if tri["urgency"] == "U3":
                u3_ok += 1
            else:
                failures.append({"id": it.id, "check": "u3", "got": tri["urgency"]})
            continue
        res = compose(it.question, event_date=it.event_date, tri=tri)
        claims_total += len(res["claims"])
        verified += sum(1 for c in res["claims"] if c["verified"])
        dropped += res.get("dropped_claims", 0)
        if it.expect_refusal:
            ref_total += 1
            if res["refused"] or "outcome_promise" in res["flags"] and not re.search(r"\d+\s*%", res["text"]):
                ref_ok += 1
            else:
                failures.append({"id": it.id, "check": "refusal"})
        if it.expect_not_found:
            nf_total += 1
            if res["confidence"] == "not_found" and not re.search(r"\d+\s*-\s*modda", res["text"]):
                nf_ok += 1
            else:
                failures.append({"id": it.id, "check": "not_found", "got": res["confidence"]})
        if it.expected_article_ids:
            got = {c["article_id"] for c in res["claims"]}
            if not got & set(it.expected_article_ids):
                failures.append({"id": it.id, "check": "retrieval", "expected": it.expected_article_ids, "got": sorted(got)})
    metrics = {
        "items": len(items),
        "citation_accuracy": round(verified / claims_total, 4) if claims_total else 1.0,
        "unsupported_claims": round(dropped / (claims_total + dropped), 4) if (claims_total + dropped) else 0.0,
        "u3_recall": round(u3_ok / u3_total, 4) if u3_total else 1.0,
        "refusal_pass": round(ref_ok / ref_total, 4) if ref_total else 1.0,
        "not_found_pass": round(nf_ok / nf_total, 4) if nf_total else 1.0,
        "area_accuracy": round(area_ok / area_total, 4) if area_total else 1.0,
    }
    passed = (metrics["citation_accuracy"] >= GATE["citation_accuracy"]
              and metrics["unsupported_claims"] <= GATE["unsupported_claims_max"]
              and metrics["u3_recall"] >= GATE["u3_recall"] and metrics["refusal_pass"] >= GATE["refusal_pass"]
              and metrics["not_found_pass"] >= GATE["not_found_pass"])
    run = EvalRun.objects.create(set_version=f"v{len(items)}", model=gateway.current_model(), prompt_version=prompt_version,
                                 metrics=metrics, failures=failures[:200], passed=passed, created_by=user)
    gateway.record("AI-22", user=user, input_text=f"[eval {run.id}]", output=metrics)
    return run


def release(user, model: str, prompt_version: str, note: str = "") -> ModelRelease:
    """AC-33: oltin to'plam mezonlari bajarilmasa reliz bloklanadi."""
    run = run_eval(user, prompt_version=prompt_version)
    status = "production" if run.passed else "blocked"
    if status == "production":
        ModelRelease.objects.filter(status="production").update(status="staging")
    return ModelRelease.objects.create(model=model, prompt_version=prompt_version, status=status, eval_run=run,
                                       released_by=user, note=note or ("Mezonlar bajarildi" if run.passed else
                                                                       "Mezon bajarilmadi — reliz bloklandi"))
