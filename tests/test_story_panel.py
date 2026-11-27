from dashboard import story_panel as sp


def test_parse_characters():
    out = sp.parse_characters("Ali | sailor | brave\n\n Sara\n | bad")
    assert out == [{"name": "Ali", "role": "sailor", "description": "brave"},
                   {"name": "Sara", "role": "", "description": ""}]


def test_parse_locations_and_label():
    assert sp.parse_locations("Harbor | busy port\nCave") == [{"name": "Harbor", "description": "busy port"},
                                                              {"name": "Cave", "description": ""}]
    assert sp.part_label([1, 2, 3]) == "Chapters 1-3" and sp.part_label([4]) == "Chapter 4"