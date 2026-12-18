import pytest

from scripts.native_acceptance import select_tool_name


@pytest.mark.parametrize("name", ["native_call", "gridcraft_core__native_call"])
def test_live_tool_selection_uses_one_advertised_name(name):
    assert select_tool_name(["load_skill", name], "native_call") == name


@pytest.mark.parametrize(
    "names", [[], ["other"], ["native_call", "gridcraft_core__native_call"], ["native_call", "native_call"]]
)
def test_live_tool_selection_refuses_missing_or_ambiguous_name(names):
    with pytest.raises(ValueError, match="one uniquely"):
        select_tool_name(names, "native_call")


def test_local_tool_name_does_not_match_an_unseparated_suffix():
    with pytest.raises(ValueError):
        select_tool_name(["some_native_call"], "native_call")
