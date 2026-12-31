from decimal import Decimal

import pytest

from dissentra.providers import ProviderError, Providers


def configure(root):
    root.mkdir()
    (root / "models.toml").write_text("""[models]
adaption_1 = "glm-5.2"
adaption_2 = "deepseek-v4.1-flash-1017"
nim_2 = "nvidia/nemotron-3-ultra-550b-a55b"
""", encoding="utf-8")


def test_numbered_credentials_and_metered_admission_are_independent(tmp_path, monkeypatch):
    root = tmp_path / "app"
    configure(root)
    monkeypatch.setenv("ADAPTION_1_API_KEY", "mock-glm-account")
    monkeypatch.setenv("ADAPTION_2_API_KEY", "mock-deepseek-account")
    monkeypatch.setenv("ADAPTION_API_KEY", "mock-shared-account")
    monkeypatch.setenv("NIM_2_API_KEY", "mock-nim-numbered-account")
    monkeypatch.setenv("NVIDIA_API_KEY", "mock-nim-shared-account")
    monkeypatch.delenv("DISSENTRA_ENABLE_METERED", raising=False)
    providers = Providers(root)
    assert providers.routes["adaption_1"].credential == "mock-glm-account"
    assert providers.routes["adaption_2"].credential == "mock-deepseek-account"
    assert providers.admit("nim_2", False).credential == "mock-nim-numbered-account"
    assert providers.estimated_cost(providers.routes["nim_2"], 1000, 1000) == Decimal(0)
    with pytest.raises(ProviderError) as outcome:
        providers.admit("adaption_2", True)
    assert outcome.value.code == "cost_policy"
    exposed = str(providers.list()) + str(outcome.value.to_dict())
    assert all(secret not in exposed for secret in (
        "mock-glm-account", "mock-deepseek-account", "mock-shared-account",
        "mock-nim-numbered-account", "mock-nim-shared-account",
    ))


def test_shared_adaption_key_requires_separate_opt_in(tmp_path, monkeypatch):
    root = tmp_path / "app"
    configure(root)
    monkeypatch.delenv("ADAPTION_2_API_KEY", raising=False)
    monkeypatch.setenv("ADAPTION_API_KEY", "mock-shared-account")
    monkeypatch.delenv("DISSENTRA_ADAPTION_SHARED", raising=False)
    assert Providers(root).routes["adaption_2"].credential is None
    monkeypatch.setenv("DISSENTRA_ADAPTION_SHARED", "true")
    assert Providers(root).routes["adaption_2"].credential == "mock-shared-account"
