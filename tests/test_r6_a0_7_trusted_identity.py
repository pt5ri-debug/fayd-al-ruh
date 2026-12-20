"""R6-A0.7: private authority is an explicit dependency, never minted by a wrapper.

These tests exercise the real composition objects (CharacterMouth, the character
manager, AgentSystem, the seeding helpers, MemorySession, and the CLIs) with temp
roots. They assert the fail-closed path for Natasha and the unchanged path for a
shareable owner.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.learning_isolation import LearningAccessError
from core.memory_api import open_session
from core.trusted_identity import (
    TrustedAuthority,
    TrustedIdentityError,
    TrustedIssuer,
    issue_trusted_actor,
    require_private_authority,
    revoke_trusted_actor,
    verify_trusted_actor,
)
from core.trusted_identity_bootstrap import (
    bootstrap_trusted_service,
    trusted_test_actor,
    trusted_test_issuer,
)


class _Answer:
    text = "ok"
    used_web = False
    learned = False
    citations: tuple[str, ...] = ()


class _Engine:
    system_prompt = "base prompt"
    system_instruction = ""

    def ask(self, question: str, **kwargs: object) -> _Answer:
        return _Answer()


class _Mouth:
    def __init__(self) -> None:
        self.engine = _Engine()

    def ask(self, question: str, **kwargs: object) -> _Answer:
        return self.engine.ask(question, **kwargs)


# --------------------------------------------------------------- authority


def test_no_public_issuer_factory_remains() -> None:
    import core.trusted_identity as identity

    assert not hasattr(identity, "trusted_issuer")


def test_private_owner_requires_the_explicit_issuer() -> None:
    with pytest.raises(TrustedIdentityError):
        issue_trusted_actor("natasha")


def test_a_caller_created_authority_cannot_forge_a_private_capability() -> None:
    forged = TrustedIssuer(TrustedAuthority()).issue("natasha")
    assert verify_trusted_actor(forged) is False
    with pytest.raises(TrustedIdentityError):
        require_private_authority("natasha", forged)


def test_trusted_test_actor_is_valid_and_revocable() -> None:
    actor = trusted_test_actor("natasha")
    assert verify_trusted_actor(actor) is True
    require_private_authority("natasha", actor)
    revoke_trusted_actor(actor)
    assert verify_trusted_actor(actor) is False
    with pytest.raises(TrustedIdentityError):
        require_private_authority("natasha", actor)


def test_expired_capability_is_refused() -> None:
    expired = issue_trusted_actor(
        "natasha", issuer=trusted_test_issuer(), ttl=-1.0
    )
    assert verify_trusted_actor(expired) is False


def test_capability_for_another_private_owner_is_refused() -> None:
    hakeem = trusted_test_actor("hakeem")
    with pytest.raises(TrustedIdentityError):
        require_private_authority("natasha", hakeem)


def test_local_api_context_may_not_issue_natasha() -> None:
    context = bootstrap_trusted_service("local-api", allowed_private_actors=())
    assert context.issue("vision").actor == "vision"
    with pytest.raises(TrustedIdentityError):
        context.issue("natasha")


def test_unknown_bootstrap_service_is_refused() -> None:
    with pytest.raises(TrustedIdentityError):
        bootstrap_trusted_service("some-ordinary-app")


# ------------------------------------------------------------- wrappers


def test_character_mouth_does_not_mint_natasha_memory(tmp_path: Path) -> None:
    from ai.characters import CharacterMouth

    mouth = CharacterMouth("natasha", _Mouth(), root=tmp_path)
    assert mouth.learning is None
    with pytest.raises(TrustedIdentityError):
        mouth.remember_fact("a private fact")
    assert list(tmp_path.rglob("*")) == []


def test_character_mouth_still_answers_without_private_memory(tmp_path: Path) -> None:
    from ai.characters import CharacterMouth

    mouth = CharacterMouth("natasha", _Mouth(), root=tmp_path)
    answer = mouth.ask("hello")
    assert answer.text == "ok"


def test_shareable_character_still_works_without_an_authority(tmp_path: Path) -> None:
    from ai.characters import CharacterMouth

    mouth = CharacterMouth("ultron", _Mouth(), root=tmp_path)
    assert mouth.remember_fact("a shareable fact") is True
    assert mouth.facts() == ("a shareable fact",)


def test_manager_does_not_mint_and_natasha_fails_closed(tmp_path: Path) -> None:
    from gui.character_manager import CharacterManagerService

    service = CharacterManagerService(data_root=tmp_path)
    rows = {row.key: row for row in service.summaries()}
    assert rows["natasha"].records == 0
    assert service.remember_fact("ultron", "a fact") is True
    assert service.stats("natasha").total == 0
    assert service.facts("natasha") == ()
    with pytest.raises(TrustedIdentityError):
        service.remember_fact("natasha", "a private fact")
    with pytest.raises(TrustedIdentityError):
        service.seed("natasha")


def test_agent_system_does_not_mint_and_natasha_fails_closed(tmp_path: Path) -> None:
    from core.agents.system import AgentSystem

    system = AgentSystem(data_root=tmp_path)
    assert system.memory_access("jarvis").can_read("jarvis")
    with pytest.raises(TrustedIdentityError):
        system.memory_access("natasha")
    with pytest.raises(TrustedIdentityError):
        system.learning_scope("natasha")


def test_agent_learning_scope_needs_an_explicit_authority(tmp_path: Path) -> None:
    from core.agents.learning_scope import AgentLearningScope

    with pytest.raises(TrustedIdentityError):
        AgentLearningScope("natasha", data_root=tmp_path)
    scope = AgentLearningScope(
        "natasha", data_root=tmp_path, authority=trusted_test_actor("natasha")
    )
    assert scope.may_learn_from("natasha")


def test_seeding_skips_natasha_without_an_authority(tmp_path: Path) -> None:
    from core.character_seeding import seed_all, seed_character

    with pytest.raises(TrustedIdentityError):
        seed_character("natasha", limit=1, root=tmp_path)
    report = seed_all(limit=1, root=tmp_path)
    assert "natasha" not in {outcome.key for outcome in report.outcomes}
    assert "jarvis" in {outcome.key for outcome in report.outcomes}


def test_local_api_cannot_start_as_a_private_owner(tmp_path: Path) -> None:
    from api.config import ApiConfig
    from api.server import LocalApiServer

    server = LocalApiServer(ApiConfig(port=0, data_root=tmp_path, actor="natasha"))
    with pytest.raises(TrustedIdentityError):
        server.start()
    assert server.session is None


# -------------------------------------------------------------- sessions


def test_closed_session_revokes_its_private_capability(tmp_path: Path) -> None:
    actor = trusted_test_actor("natasha")
    session = open_session("natasha", data_root=tmp_path, authority=actor)
    session.close()
    assert verify_trusted_actor(actor) is False
    with pytest.raises(LearningAccessError):
        open_session("natasha", data_root=tmp_path, authority=actor)


# ------------------------------------------------------------------ CLI


def test_characters_cli_refuses_natasha_without_minting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAYD_DATA_DIR", str(tmp_path / "data"))
    from cli.characters import main

    assert main(["remember", "natasha", "a private fact"]) == 3
    assert main(["forget-facts", "natasha", "--confirm"]) == 3


def test_kb_cli_refuses_natasha_without_minting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FAYD_DATA_DIR", str(tmp_path / "data"))
    from cli.kb_manager import main

    code = main(["status", "natasha"])
    captured = capsys.readouterr()
    assert code == 4
    assert "trusted" in (captured.out + captured.err).lower()
    assert str(tmp_path) not in (captured.out + captured.err)
