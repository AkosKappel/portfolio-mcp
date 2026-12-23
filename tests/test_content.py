from portfolio_mcp.content import Section, search_sections

SECTIONS = [
    Section("Frontend", "u1", "Daily use: React, TypeScript. Comfortable: Vue"),
    Section("Backend", "u2", "Comfortable: C#, Node.js, Python. Python scripts in Python"),
    Section("Mobile", "u3", "React Native apps, built with React"),
]


def titles(query: str, limit: int = 5) -> list[str]:
    return [section.title for section in search_sections(SECTIONS, query, limit)]


def test_more_matched_terms_rank_first() -> None:
    assert titles("react native") == ["Mobile", "Frontend"]


def test_whole_words_only() -> None:
    assert titles("type") == []
    assert titles("script") == []
    assert titles("node") == ["Backend"]


def test_terms_with_symbols() -> None:
    assert titles("C#") == ["Backend"]
    assert titles("node.js") == ["Backend"]
    assert titles("Vue.") == ["Frontend"]


def test_dotnet_is_not_net() -> None:
    sections = [Section("Thesis", "u1", "U-Net and net worth"), Section("API", "u2", "ASP.NET")]
    assert [s.title for s in search_sections(sections, ".NET", 5)] == ["API"]


def test_case_insensitive_and_limited() -> None:
    assert titles("PYTHON") == ["Backend"]
    assert titles("react", limit=1) == ["Mobile"]


def test_no_terms() -> None:
    assert titles("  ") == []
