from app.services.long_visuals import CreditEntry, credits_text


def _e(i, provider, lic, author):
    return CreditEntry(clip_id=i, provider=provider, license=lic, author=author, page_url="u", scenes=[i])


def test_credits_pixabay_only_unchanged():
    t = credits_text([_e(1, "Pixabay", "Pixabay License", "Sam")])
    assert t.startswith("Stock footage: Pixabay (https://pixabay.com), Pixabay License.")
    assert "Sam" in t
    assert "Pexels" not in t


def test_credits_both_providers():
    t = credits_text([_e(1, "Pixabay", "Pixabay License", "Sam"), _e(2, "Pexels", "Pexels License", "Ali")])
    assert "Pixabay (https://pixabay.com), Pixabay License" in t
    assert "Pexels (https://www.pexels.com), Pexels License" in t
    assert "Ali" in t and "Sam" in t


def test_credits_empty():
    assert credits_text([]) == ""
