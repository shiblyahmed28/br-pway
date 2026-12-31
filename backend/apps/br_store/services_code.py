# ruff: noqa: E501
"""br_store: the code that lets a stock out go (docs/WORKFLOW.md, 13.3, 13.4 and 13.6). Direct stock outs, stock outs
against a requisition and transfers all ask here, so there is one rule: whose code is needed, who the In-Charge is now, how long a right code
stands, and that a wrong one counts as an attempt.

What was asked is kept with the paper in one JSON: the challenge of each role, `person` (the In-Charge it went to),
`verified`, `verified_by` and `verified_at`."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from django.utils import timezone

from apps.br_comms import otp as otp_service
from apps.br_comms.notify.services import emit
from apps.br_org import holders
from apps.br_org.models import Employee, Office
from apps.br_org.rules import setting
from core.accounts.models import User
from core.common.exceptions import UnprocessableError, ValidationFailed

WHOSE_RULE = "br.otp.direct_out_recipient"
ISSUER, IN_CHARGE, RECEIVER = "issuer", "incharge", "receiver"  # whose code


@dataclass
class CodePaper:
    """One stock out that waits for its code."""

    purpose: str  # DIRECT_OUT, REQ_COLLECT or TRANSFER_OUT: which switch counts and what the message calls it
    key: str  # of this very stock out, for the limits on sending
    ref: tuple[str, str]
    office: Office
    receiver: Employee | None  # None: office use, or somebody outside the register
    words: dict[str, str]  # who_bn, who_en, items_bn, items_en
    asked: dict[str, Any]  # what was asked before
    keep: Callable[[dict[str, Any]], None]  # writes `asked` down, outside the caller's transaction
    in_charge_only: bool = False  # a transfer: the setting of this store about whose code does not count


def _invalid(field: str, en: str, bn: str, code: str) -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def enabled(purpose: str) -> bool:
    return otp_service.enabled(purpose)


def asks_receiver(office: Office) -> bool:
    """Does the receiver of this store need a number or an address a code can reach?"""
    return str(setting(WHOSE_RULE, office)) in (RECEIVER, "both")


def roles(office: Office, receiver: Employee | None) -> list[str]:
    """Whose code is needed, by the setting of this store: the In-Charge (the rule), who enters it, the receiver, or the
    In-Charge and the receiver. A receiver with no person (office use) falls back to the In-Charge."""
    mode = str(setting(WHOSE_RULE, office))
    named = receiver is not None
    if mode == RECEIVER:
        return [RECEIVER] if named else [IN_CHARGE]
    if mode == "both":
        return [IN_CHARGE, RECEIVER] if named else [IN_CHARGE]
    return [ISSUER] if mode == ISSUER else [IN_CHARGE]


def _needed(paper: CodePaper) -> list[str]:
    return [IN_CHARGE] if paper.in_charge_only else roles(paper.office, paper.receiver)


def in_charge(office: Office) -> list[User]:
    """Who answers for the stock outs of this store now: the SSAE, or the person acting for them."""
    return holders.holders(office, holders.IN_CHARGE)


def _their_code(actor: User, office: Office) -> User:
    """The In-Charge who gets the code; the one at work when a store has two."""
    people = in_charge(office)
    if not people:
        raise UnprocessableError(
            "This store has no SSAE now, so nobody can confirm the stock out. Ask the Admin to name an acting person.",
            message_bn="এই স্টোরে এখন কোনো এসএসএই নেই, তাই স্টক আউট নিশ্চিত করার কেউ নেই। অ্যাডমিনকে ভারপ্রাপ্ত কাউকে দায়িত্ব দিতে বলুন।",
            code="no_in_charge",
        )
    return next((x for x in people if x.pk == actor.pk), people[0])


def who_confirmed(asked: dict[str, Any]) -> tuple[User, datetime] | None:
    """The In-Charge whose code was right, and when; None when no code of theirs was asked."""
    if IN_CHARGE not in asked.get("verified", []):
        return None
    person = User.objects.filter(pk=asked["person"]).first()
    return (person, datetime.fromisoformat(asked["verified_at"])) if person else None


def send(actor: User, paper: CodePaper, *, ip: str | None = None) -> dict[str, Any]:
    """Send the code(s). `{otp_required: False}` when the code is switched off. The In-Charge also hears of it in the
    app, unless they are the one at the page."""
    if not enabled(paper.purpose):
        return {"otp_required": False}
    service = otp_service.OtpService()
    about = {lang: f"{paper.words[f'who_{lang}']}, {paper.words[f'items_{lang}']}" for lang in ("bn", "en")}
    sent: dict[str, Any] = {}
    asked: dict[str, Any] = {}
    for role in _needed(paper):
        common: dict[str, Any] = {
            "ref": paper.ref, "ip": ip, "identity_key": f"{paper.key}:{role}", "about": about,
        }  # fmt: skip
        if role == RECEIVER:
            assert paper.receiver is not None
            result = service.send(paper.purpose, employee=paper.receiver, **common)
        else:
            user = actor if role == ISSUER else _their_code(actor, paper.office)
            result = service.send(paper.purpose, user=user, **common)
            if role == IN_CHARGE:
                asked["person"] = str(user.pk)
                if user.pk != actor.pk:
                    emit(
                        "br.direct_out.code_sent", office=paper.office, actor=actor, ref=paper.ref,
                        context={"subject_user_id": str(user.pk), **paper.words},
                    )  # fmt: skip
        asked[role] = result.challenge_id
        sent[role] = {
            "challenge_id": result.challenge_id,
            "channel": result.channel,
            "masked_target": result.masked_target,
        }
    paper.keep(asked)  # a new code for each person: nobody is verified yet
    return {"otp_required": True, "challenges": sent}


def still_verified(actor: User, asked: dict[str, Any]) -> set[str]:
    """The codes that were right a moment ago: they stand as long as a code lives, so a wrong second code or a short
    item does not make the first person ask again."""
    at = asked.get("verified_at")
    limit = timezone.now() - timedelta(seconds=otp_service.TTL_SECONDS)
    if not at or datetime.fromisoformat(at) < limit:
        return set()
    done = set(asked.get("verified", []))
    if asked.get("verified_by", {}).get(ISSUER) != str(actor.pk):
        done.discard(ISSUER)  # a code verified by another keeper does not stand for this one
    return done


def check(actor: User, paper: CodePaper, codes: dict[str, dict[str, str]]) -> None:
    """Each needed code is right, for this document, and for its person. The keeper may type the code the In-Charge says
    on the phone. Not inside a transaction: a wrong code must still count as an attempt (the service locks the person
    after a few in a row). Every needed code must be present before any is checked: a missing one burns nothing."""
    if not enabled(paper.purpose):
        return
    service = otp_service.OtpService()
    needed = _needed(paper)
    if IN_CHARGE in needed and paper.asked.get("person"):
        now = {str(x.pk) for x in in_charge(paper.office)}
        if paper.asked["person"] not in now:
            raise _invalid(
                f"otp.{IN_CHARGE}",
                "Somebody else is the SSAE of this store now. Ask for a new code.",
                "এই স্টোরের এসএসএই-এর দায়িত্বে এখন অন্য কেউ আছেন। নতুন কোড চান।",
                "otp_required",
            )
    done = still_verified(actor, paper.asked)
    for role in needed:
        asked, given = paper.asked.get(role), codes.get(role) or {}
        if role not in done and (not asked or given.get("challenge_id") != asked or not given.get("code")):
            raise _invalid(
                f"otp.{role}",
                "Ask for the code first, then enter it.",
                "আগে কোড চেয়ে নিন, তারপর লিখুন।",
                "otp_required",
            )
    for role in needed:
        if role in done:
            continue
        result = service.verify(
            paper.asked[role], codes[role]["code"], user=actor if role == ISSUER else None, purpose=paper.purpose
        )
        if not result.ok:
            expired = result.reason == "expired"
            raise _invalid(
                f"otp.{role}",
                "The code has expired." if expired else "The code is wrong.",
                "কোডের মেয়াদ শেষ।" if expired else "কোডটি ভুল।",
                "otp_expired" if expired else "otp_invalid",
            )
        done.add(role)
        by = {**paper.asked.get("verified_by", {}), **({ISSUER: str(actor.pk)} if role == ISSUER else {})}
        paper.asked = {
            **paper.asked, "verified": sorted(done), "verified_by": by, "verified_at": timezone.now().isoformat(),
        }  # fmt: skip
        paper.keep(paper.asked)
