"""The explicit trusted bootstrap for private-owner capabilities.

This module is the **only** place an ordinary composition can obtain an issuer
for a private owner. It is deliberately separate from
:mod:`core.trusted_identity`, so importing the ordinary identity API does not
expose an unrestricted issuer factory.

Security limitation: Python has no strong boundary between modules in one
process. An in-process caller that imports this module can still obtain the
issuer. This is a composition boundary for the current application, **not** a
claim of protection against hostile Python code; the future Windows Natasha
Companion Service / Trusted Memory Broker is the final boundary.

Only the approved composition identities below may bootstrap. Ordinary
application wrappers must not call this module; they receive a capability from a
trusted service through an explicit dependency.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from core.learning_isolation import PRIVATE_OWNERS, owner_for
from core.trusted_identity import (
    _TRUSTED_ISSUER,
    TrustedActor,
    TrustedIdentityError,
    TrustedIssuer,
)

#: The composition identities allowed to bootstrap. A production wrapper that
#: is not one of these must not call :func:`bootstrap_trusted_service`.
APPROVED_BOOTSTRAP_SERVICES: frozenset[str] = frozenset(
    {
        "local-api",
        "evaluation",
        "tests",
    }
)


@dataclass(frozen=True)
class TrustedServiceContext:
    """A narrowly scoped trusted composition context.

    ``allowed_private_actors`` is the set of private owners this service may
    issue for. A service that has no business acting as Natasha passes an empty
    set and fails closed.
    """

    service: str
    issuer: TrustedIssuer
    allowed_private_actors: frozenset[str]

    def issue(
        self,
        actor: str,
        *,
        source: str = "",
        ttl: float | None = None,
    ) -> TrustedActor:
        resolved = owner_for(actor)
        if resolved in PRIVATE_OWNERS and resolved not in self.allowed_private_actors:
            raise TrustedIdentityError(
                f"The {self.service!r} composition boundary may not issue a "
                f"capability for the private owner {resolved!r}."
            )
        return self.issuer.issue(actor, source=source or self.service, ttl=ttl)

    def revoke(self, trusted: TrustedActor | None) -> None:
        self.issuer.revoke(trusted)


def bootstrap_trusted_service(
    service: str,
    *,
    allowed_private_actors: Iterable[str] = PRIVATE_OWNERS,
) -> TrustedServiceContext:
    """Initialize one approved trusted service context.

    This is explicit on purpose: there is no module-level default issuer and no
    convenience function that returns one. The service name is checked against
    :data:`APPROVED_BOOTSTRAP_SERVICES`; an unknown service is refused rather
    than silently treated as trusted.
    """
    name = str(service or "").strip()
    if name not in APPROVED_BOOTSTRAP_SERVICES:
        raise TrustedIdentityError(
            f"{name!r} is not an approved trusted composition identity."
        )
    allowed = frozenset(owner_for(actor) for actor in allowed_private_actors)
    unknown = allowed - PRIVATE_OWNERS
    if unknown:
        raise TrustedIdentityError("A trusted context named an unknown private owner.")
    return TrustedServiceContext(name, _TRUSTED_ISSUER, allowed)


def trusted_test_issuer() -> TrustedIssuer:
    """The issuer for tests only.

    This exists so the test suite can mint a synthetic capability without a
    production wrapper doing so. It is not an application API; production code
    must receive an authority through :func:`bootstrap_trusted_service` or an
    injected dependency.
    """
    return _TRUSTED_ISSUER


def trusted_test_actor(actor: str, *, source: str = "tests") -> TrustedActor:
    """Mint one synthetic actor for a test."""
    return bootstrap_trusted_service("tests").issue(actor, source=source)


__all__ = [
    "APPROVED_BOOTSTRAP_SERVICES",
    "TrustedServiceContext",
    "bootstrap_trusted_service",
    "trusted_test_actor",
    "trusted_test_issuer",
]
