"""Independent product-identity regressions; inert locations are never run."""

from pathlib import Path

import pytest

from dcc_mcp_gridcraft import host


@pytest.fixture
def product_locations(monkeypatch, tmp_path):
    paths = {}
    for product in ("gridcraft", "deckcraft", "effectcraft"):
        path = tmp_path / (product + "-cli")
        path.write_bytes(b"inert location fixture, never executed")
        path.chmod(path.stat().st_mode | 0o111)
        paths[product] = path.resolve()
        monkeypatch.setenv(product.upper() + "_CLI", str(path))
    return paths


def test_grid_environment_is_selected_when_all_three_products_are_configured(monkeypatch, product_locations):
    monkeypatch.setattr(host.shutil, "which", lambda _: pytest.fail("explicit Grid configuration must precede PATH"))
    assert host.resolve_cli() == (product_locations["gridcraft"], "environment")


def test_sibling_environments_cannot_configure_grid_when_grid_is_unset(monkeypatch, product_locations):
    monkeypatch.delenv("GRIDCRAFT_CLI")
    monkeypatch.setattr(host.shutil, "which", lambda _: None)
    monkeypatch.setattr(host, "_launcher_directories", lambda: [])
    examined = []
    siblings = {product_locations["deckcraft"], product_locations["effectcraft"]}

    def executable(path):
        path = Path(path)
        examined.append(path)
        if path in siblings:
            return path
        raise FileNotFoundError("no Grid location in this isolated test")

    monkeypatch.setattr(host, "_executable", executable)
    assert host.resolve_cli() == (None, "not found")
    assert not siblings.intersection(examined)


@pytest.mark.parametrize("empty", [False, True])
def test_invalid_explicit_grid_environment_never_uses_sibling_or_path(monkeypatch, product_locations, tmp_path, empty):
    monkeypatch.setenv("GRIDCRAFT_CLI", "" if empty else str(tmp_path / "missing-grid-cli"))
    monkeypatch.setattr(host.shutil, "which", lambda _: pytest.fail("invalid Grid setting must not fall back"))
    error = ValueError if empty else FileNotFoundError
    with pytest.raises(error, match="GRIDCRAFT_CLI" if empty else None):
        host.resolve_cli()


@pytest.mark.parametrize("empty", [False, True])
def test_invalid_constructor_never_falls_back_to_any_configured_product(
    monkeypatch, product_locations, tmp_path, empty
):
    monkeypatch.setattr(host.shutil, "which", lambda _: pytest.fail("invalid constructor must not fall back"))
    error = ValueError if empty else FileNotFoundError
    with pytest.raises(error):
        host.resolve_cli("" if empty else tmp_path / "missing-explicit-cli")
