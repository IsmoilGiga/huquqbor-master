from datetime import date, timedelta

import pytest
from django.core.management import call_command

from app.models.legal import ActVersion, Article, LegalAct
from app.services.legal_search import bump_index, search


@pytest.mark.django_db
def test_official_snapshot_is_repeatable_and_searchable():
    demo = LegalAct.objects.create(title="Unrelated demo act", is_demo=True)
    call_command("import_official_sources")
    versions = list(ActVersion.objects.filter(act__act_no__startswith="LEXUZ-EXCERPTS-").values_list("id", "checked_at"))
    rows = Article.objects.filter(act__act_no__startswith="LEXUZ-EXCERPTS-")
    ids = set(rows.values_list("pk", flat=True))
    assert len(versions) == 4 and len(ids) == 12
    call_command("import_official_sources")
    assert set(rows.values_list("pk", flat=True)) == ids
    assert list(ActVersion.objects.filter(act__act_no__startswith="LEXUZ-EXCERPTS-").values_list("id", "checked_at")) == versions
    assert demo.versions.count() == 0
    for lang, question, number in [("ru", "Сроки выплаты заработной платы", "253"),
                                    ("uz", "Qoʻshilish shartnomasi", "360")]:
        hits = search(question, on_date=date(2026, 12, 4), lang=lang, official_only=True)
        assert hits and hits[0].article.article_no == number
        hit = hits[0]
        assert hit.version.source_url.startswith("https://lex.uz/docs/") and "?ONDATE=" in hit.version.source_url
        assert hit.article.path.startswith("lex-anchor:") and not hit.act.is_demo
        assert not hit.version.covers(hit.version.valid_from - timedelta(days=1))
    assert not search("Договор присоединения", lang="ru", on_date=date(1990, 1, 1), official_only=True)
    bump_index()
