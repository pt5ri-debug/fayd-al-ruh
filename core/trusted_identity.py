"""Trusted identity capabilities for owner-scoped memory stores.

A caller-supplied owner string is an identity *claim*, not authentication. This
module makes the private-owner boundary explicit: a writable Natasha store can
only be opened with a :class:`TrustedActor` capability whose actor matches the
store owner.

There is deliberately **no public issuer factory here**. A private-owner
capability can only be minted by the process-local issuer returned by the
trusted bootstrap/composition module
(:mod:`core.trusted_identity_bootstrap`), which ordinary application wrappers do
not call. The capability is a small, immutable value, not a substitute for an
operating-system process boundary against arbitrary hostile Python code. The
future Windows Natasha Companion Service / Trusted Memory Broker is the final
security boundary; this module is the temporary Python composition boundary.
"""

from __future__ import annotations

import hmac
import secrets
import threading
import time
from dataclasses import dataclass, field

from core.learning_isolation import (
    PRIVATE_OWNERS,
    LearningAccessError,
    assert_owner,
    owner_for,
)


class TrustedIdentityError(LearningAccessError):
    """A private-owner operation had no trusted capability."""


@dataclass(frozen=True)
class TrustedActor:
    """An immutable actor capability issued by the trusted authority.

    ``issued_at``/``expires_at``/``nonce`` are carried so an authority can expire
    and revoke a capability. The defaults exist only for a forged/legacy value,
    which :func:`verify_trusted_actor` rejects.
    """

    actor: str
    capability: str = field(repr=False)
    source: str = "local"
    issued_at: float = 0.0
    expires_at: float | None = None
    nonce: str = field(default="", repr=False)

    def __post_init__(self) -> None:
        resolved = owner_for(self.actor)
        assert_owner(resolved)
        object.__setattr__(self, "actor", resolved)
        if not self.capability:
            raise TrustedIdentityError("A trusted actor needs a capability.")


class TrustedAuthority:
    """The one process-local authority that can verify a private capability.

    A caller-created ``TrustedAuthority`` has its own secret, so a capability it
    issues is not accepted by :func:`verify_trusted_actor` (which uses the one
    default authority). It can therefore be used only to test a forged value.
    """

    def __init__(self, *, secret: bytes | None = None) -> None:
        self._secret = secret or secrets.token_bytes(32)
        self._id = secrets.token_hex(8)
        self._revoked: set[str] = set()
        self._lock = threading.RLock()

    def issue(
        self,
        actor: str,
        *,
        source: str = "local",
        ttl: float | None = None,
    ) -> TrustedActor:
        resolved = owner_for(actor)
        assert_owner(resolved)
        now = time.time()
        nonce = secrets.token_hex(16)
        expires_at = now + ttl if ttl is not None else None
        digest = self._digest(resolved, nonce, now, expires_at)
        return TrustedActor(
            actor=resolved,
            capability=digest,
            source=source,
            issued_at=now,
            expires_at=expires_at,
            nonce=nonce,
        )

    def _digest(
        self,
        actor: str,
        nonce: str,
        issued_at: float,
        expires_at: float | None,
    ) -> str:
        payload = (
            f"{self._id}\x00{actor}\x00{nonce}\x00{issued_at:.6f}\x00{expires_at!r}".encode(
                "utf-8"
            )
        )
        return hmac.new(self._secret, payload, "sha256").hexdigest()

    def verify(self, trusted: TrustedActor | None) -> bool:
        if trusted is None:
            return False
        try:
            resolved = owner_for(trusted.actor)
        except (LearningAccessError, AttributeError):
            return False
        try:
            if not trusted.nonce:
                return False
            with self._lock:
                if trusted.nonce in self._revoked:
                    return False
            if trusted.expires_at is not None and time.time() > trusted.expires_at:
                return False
            expected = self._digest(
                resolved, trusted.nonce, trusted.issued_at, trusted.expires_at
            )
            return hmac.compare_digest(expected, trusted.capability)
        except (TypeError, ValueError, AttributeError):
            return False

    def revoke(self, trusted: TrustedActor | None) -> None:
        """Revoke one capability. Revocation is idempotent and process-local."""
        if trusted is None or not trusted.nonce:
            return
        with self._lock:
            self._revoked.add(trusted.nonce)


#: The process-local authority. It is private on purpose; only the trusted
#: bootstrap module returns an issuer bound to it.
_DEFAULT_AUTHORITY = TrustedAuthority()


class TrustedIssuer:
    """The explicit minting handle for a trusted composition boundary.

    Constructing an issuer over a caller-created ``TrustedAuthority`` cannot mint
    a capability that :func:`verify_trusted_actor` accepts. Only the issuer bound
    to the process-local authority is accepted for a private owner.
    """

    __slots__ = ("_authority",)

    def __init__(self, authority: TrustedAuthority) -> None:
        self._authority = authority

    def issue(
        self,
        actor: str,
        *,
        source: str = "local",
        ttl: float | None = None,
    ) -> TrustedActor:
        return self._authority.issue(actor, source=source, ttl=ttl)

    def revoke(self, trusted: TrustedActor | None) -> None:
        self._authority.revoke(trusted)


_TRUSTED_ISSUER = TrustedIssuer(_DEFAULT_AUTHORITY)


def issue_trusted_actor(
    actor: str,
    *,
    source: str = "local",
    issuer: TrustedIssuer | None = None,
    ttl: float | None = None,
) -> TrustedActor:
    """Issue a capability from the process-local authority.

    A private owner (Natasha) requires the process-local issuer returned by the
    trusted bootstrap. Supplying only an owner string is an identity *claim*, not
    authentication, and is refused. A caller-created ``TrustedAuthority`` or
    ``TrustedIssuer`` cannot mint a capability that :func:`verify_trusted_actor`
    accepts, because verification is bound to the process-local authority.
    """
    resolved = owner_for(actor)
    if resolved in PRIVATE_OWNERS and issuer is not _TRUSTED_ISSUER:
        raise TrustedIdentityError(
            "A private-owner capability requires the trusted composition boundary; "
            "an owner string is not authentication."
        )
    if issuer is not None and issuer is not _TRUSTED_ISSUER:
        # A public owner may be issued by a caller-created authority for a local
        # test, but it will never verify. Keep the behavior explicit rather than
        # silently ignoring the supplied issuer.
        return issuer.issue(actor, source=source, ttl=ttl)
    return _DEFAULT_AUTHORITY.issue(actor, source=source, ttl=ttl)


def verify_trusted_actor(trusted: TrustedActor | None) -> bool:
    return _DEFAULT_AUTHORITY.verify(trusted)


def revoke_trusted_actor(trusted: TrustedActor | None) -> None:
    """Revoke a capability minted by the process-local authority."""
    _DEFAULT_AUTHORITY.revoke(trusted)


def require_private_authority(
    owner: str,
    authority: TrustedActor | None,
    *,
    operation: str = "open",
) -> None:
    """Fail closed when a private owner is reached without its capability.

    The public-owner path is intentionally unchanged for compatibility. The
    private owner (Natasha) is the one the policy promises never to expose to the
    main model or another character, so every writable/readable route to it must
    carry a matching, unrevoked, unexpired capability.
    """
    resolved = owner_for(owner)
    if resolved not in PRIVATE_OWNERS:
        return
    if not verify_trusted_actor(authority) or authority is None:
        raise TrustedIdentityError(
            f"{operation} of the private owner {resolved!r} requires an "
            "authenticated trusted actor."
        )
    if authority.actor != resolved:
        raise TrustedIdentityError(
            f"{operation} of {resolved!r} requires that owner's own trusted actor."
        )


__all__ = [
    "TrustedActor",
    "TrustedAuthority",
    "TrustedIdentityError",
    "TrustedIssuer",
    "issue_trusted_actor",
    "require_private_authority",
    "revoke_trusted_actor",
    "verify_trusted_actor",
]
