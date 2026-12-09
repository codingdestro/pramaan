from datetime import UTC, datetime

from pramaan.domain.models import RawItem
from pramaan.trust import admit, promote, trust_rank

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


def an_item(tier="user_supplied", text="auditor found fraud", item_id="i-1"):
    return RawItem.from_text(item_id=item_id, tier=tier, source="test", text=text, fetched_at=NOW)


def test_admits_a_filing():
    admission = admit(an_item(tier="exchange_filing"))

    assert admission.decision == "admit"
    assert "primary_source" in admission.controls


def test_quarantines_social_text():
    admission = admit(an_item(tier="social"))

    assert admission.decision == "quarantine"
    assert "cannot support" in admission.reasons[0]


def test_quarantines_a_material_news_claim_without_primary():
    admission = admit(an_item(tier="regulated_news", text="Auditor found fraud"))

    assert admission.decision == "quarantine"
    assert "primary" in admission.reasons[0]


def test_admits_non_material_news():
    admission = admit(an_item(tier="regulated_news", text="Company launches a product"))

    assert admission.decision == "admit"
    assert "corroboration_required" in admission.controls


def test_quarantines_a_material_company_release():
    admission = admit(an_item(tier="company_release", text="Auditor found fraud"))

    assert admission.decision == "quarantine"
    assert "primary" in admission.reasons[0]


def test_promotes_a_user_item_when_a_primary_source_matches():
    primary = an_item(tier="exchange_filing", text="Revenue grew 12 percent", item_id="filing")
    user = an_item(tier="user_supplied", text="Revenue grew 12 percent", item_id="user")

    admission = admit(user, primary_items=(primary,))

    assert admission.decision == "admit"
    assert "promoted_primary_source" in admission.controls


def test_does_not_promote_without_a_match():
    primary = an_item(tier="exchange_filing", text="Revenue grew 12 percent")
    user = an_item(tier="user_supplied", text="Auditor found fraud")

    admission = admit(user, primary_items=(primary,))

    assert admission.decision == "quarantine"


def test_promote_is_a_no_op_for_a_primary_item():
    item = an_item(tier="exchange_filing")

    assert promote(item) is item


def test_trust_rank_orders_tiers():
    assert (
        trust_rank("exchange_filing")
        > trust_rank("company_release")
        > trust_rank("regulated_news")
        > trust_rank("social")
        > trust_rank("user_supplied")
    )
