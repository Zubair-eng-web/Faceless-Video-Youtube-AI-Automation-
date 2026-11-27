def test_panel_module_importable():
    from dashboard import voice_library_panel as vp
    assert callable(vp.voice_library_panel)
    assert set(vp.SAMPLES) == {"English", "Urdu", "Hindi", "Spanish", "French", "Arabic"}


def test_voice_page_has_narration_and_library_tabs():
    from dashboard import voice_page
    assert callable(voice_page._page_narration)
    assert callable(voice_page.page_voiceover)