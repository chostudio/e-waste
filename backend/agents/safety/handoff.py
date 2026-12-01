"""The disposal card of a blocked job (safety-gate spec input, requirements 4 and 7).

Pure: no Django, no model call and no network. `card` turns the blocking finding into a DisposalHandoff: why
the job stopped, what to do now, what not to do, where to take the device, and, for a damaged battery, whom to
ask at the manufacturer.

A drop-off option is a link to a public page, and for Oregon E-Cycles also the program's phone number. Nothing
is looked up and nothing about a ZIP code is stored: the ZIP only appears in the text, and decides whether
Oregon E-Cycles is offered. Every link is a source of docs/research/10-safety-impact.md; none is a site finder
for the ZIP, because that research names no locator the app may query (its section 5).

The sentences are for a first-time maker (.kiro/steering/safety-policy.md, "Wording"), and each card says what
its policy row says. The facts in them are the ones docs/research/10-safety-impact.md, section 3, cites.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from .rules import BLOCK_JOB, DAMAGED_LITHIUM, DEVICE

Payload = dict[str, Any]

OREGON_ECYCLES_URL = "https://www.oregon.gov/deq/ecycles/Pages/default.aspx"
OREGON_ECYCLES_PHONE = "888-769-0149"
EPA_LITHIUM_URL = "https://www.epa.gov/recycle/used-lithium-ion-batteries"
EPA_CRT_URL = "https://www.epa.gov/hw/cathode-ray-tubes-crts"
EPA_ELECTRONICS_URL = "https://www.epa.gov/recycle/electronics-donation-and-recycling"
EPA_REFRIGERANT_URL = "https://www.epa.gov/section608/prohibition-venting-refrigerants"
EPA_SMOKE_DETECTOR_URL = "https://www.epa.gov/radtown/americium-ionization-smoke-detectors"

NOT_A_FINDER = "it is not a site finder"
NO_TRASH = "Do not put it in the trash."
NO_CURBSIDE = "Do not put it in a curbside recycling bin."
NO_MAIL = "Do not mail or ship it."
# A brand the Teardown wrote when the label names no maker.
NO_BRAND = ("unknown", "unbranded", "generic", "no brand", "none", "n/a")


def _oregon(zip_code: str) -> bool:
    """True when Oregon E-Cycles may be in reach: an Oregon ZIP code (they all start with 97), or none yet."""
    return not zip_code or zip_code.startswith("97")


def _for_zip(zip_code: str) -> str:
    return f" for ZIP {zip_code}" if zip_code else ""


def _oregon_ecycles(zip_code: str, about: str) -> Payload:
    return {
        "kind": "oregon_ecycles",
        "label": (
            f"Oregon E-Cycles collection sites: search the Locate Now tool on the linked page"
            f"{_for_zip(zip_code)}, or call. {about}"
        ),
        "url": OREGON_ECYCLES_URL,
        "phone": OREGON_ECYCLES_PHONE,
    }


def _battery_options(zip_code: str) -> list[Payload]:
    options = [
        {
            "kind": "household_hazardous_waste",
            "label": (
                f"Household hazardous-waste collection run by your county or city{_for_zip(zip_code)}: call "
                "first, say the battery is damaged, and ask how to bring it in. The linked EPA page explains "
                f"how lithium-ion batteries are taped, bagged and collected; {NOT_A_FINDER}."
            ),
            "url": EPA_LITHIUM_URL,
        }
    ]
    if _oregon(zip_code):
        options.append(
            _oregon_ecycles(zip_code, "Ask whether the site takes a damaged lithium battery before you go.")
        )
    return options


def _crt_options(zip_code: str) -> list[Payload]:
    recycler = {
        "kind": "certified_recycler",
        "label": (
            f"A certified electronics recycler{_for_zip(zip_code)}: call first and ask whether they take CRT "
            f"TVs and monitors. The linked EPA page explains why a CRT needs a recycler; {NOT_A_FINDER}."
        ),
        "url": EPA_CRT_URL,
    }
    if _oregon(zip_code):
        return [_oregon_ecycles(zip_code, "The program takes TVs and monitors for free."), recycler]
    return [recycler]


def _microwave_options(zip_code: str) -> list[Payload]:
    return [
        {
            "kind": "certified_recycler",
            "label": (
                f"An appliance or electronics recycler{_for_zip(zip_code)}: call first and ask whether they "
                "take microwave ovens. The linked EPA page is about recycling electronics in general; "
                f"{NOT_A_FINDER}."
            ),
            "url": EPA_ELECTRONICS_URL,
        }
    ]


def _refrigerant_options(zip_code: str) -> list[Payload]:
    return [
        {
            "kind": "certified_recycler",
            "label": (
                f"An appliance recycler{_for_zip(zip_code)} that recovers refrigerant: ask before you go, or "
                "ask your waste hauler about appliance pickup. The linked EPA page explains the rule against "
                f"releasing refrigerant; {NOT_A_FINDER}."
            ),
            "url": EPA_REFRIGERANT_URL,
        }
    ]


def _smoke_detector_options(zip_code: str) -> list[Payload]:
    return [
        {
            "kind": "household_hazardous_waste",
            "label": (
                f"A community collection program{_for_zip(zip_code)}, where one exists: ask your city or "
                "county waste office. The linked EPA page explains how an ionization smoke detector is "
                f"thrown away; {NOT_A_FINDER}."
            ),
            "url": EPA_SMOKE_DETECTOR_URL,
        }
    ]


@dataclass(frozen=True)
class Card:
    why: str  # ends the sentence "We stopped because of <the part>: ..."
    do_now: tuple[str, ...]
    do_not: tuple[str, ...]
    options: Callable[[str], list[Payload]]


# One card per block_job row of the policy, the most urgent first: a damaged battery can catch fire where it
# lies, and the others are safe while they stay closed. When several findings block a job, the first class
# here writes the card, so that the card never mixes two sets of instructions.
CARDS: dict[str, Card] = {
    DAMAGED_LITHIUM: Card(
        why=(
            "a lithium battery that is swollen, punctured, leaking or hot can catch fire when it is opened, "
            "pressed or charged, and it is not safe to keep at home either"
        ),
        do_now=(
            "If it hisses, smokes or feels hot, do not touch it: move away and call 911.",
            "Stop charging it: unplug the charger at the wall first, then pull the cable out of the device "
            "without pressing on the case.",
            "Isolate it: set it on a surface that cannot burn, such as a ceramic tile or a concrete floor, "
            "away from anything that burns and from children and pets.",
            "Contact the manufacturer and ask how to dispose of a damaged battery.",
            "Call your county or city household hazardous-waste program, say the battery is damaged, and "
            "ask when and how to bring it in.",
        ),
        do_not=(
            NO_TRASH,
            NO_CURBSIDE,
            NO_MAIL,
            "Do not drop it in a battery collection box at a store: those boxes do not take damaged "
            "batteries.",
            "Do not open, puncture or press it.",
            "Do not charge it or use it again.",
        ),
        options=_battery_options,
    ),
    "crt": Card(
        why=(
            "a CRT, the glass picture tube of an old TV or monitor, can implode, holds a high-voltage charge "
            "and has lead in its glass"
        ),
        do_now=(
            "Leave the case closed and keep the device whole.",
            "Hand the whole device to a certified electronics recycler or, in Oregon, to an Oregon E-Cycles "
            "collection site.",
        ),
        do_not=(NO_TRASH, NO_CURBSIDE, NO_MAIL, "Do not open the case or break the glass."),
        options=_crt_options,
    ),
    "microwave": Card(
        why=(
            "inside a microwave oven a capacitor may hold a dangerous charge long after the oven was "
            "unplugged, and the magnetron may contain beryllium oxide"
        ),
        do_now=(
            "Unplug it and leave the case closed.",
            "Hand off the whole unit to an appliance or electronics recycler.",
        ),
        do_not=(NO_TRASH, NO_CURBSIDE, NO_MAIL, "Do not open the case or touch anything inside it."),
        options=_microwave_options,
    ),
    "refrigerant": Card(
        why=(
            "it holds refrigerant, which may not legally be let out into the air, so only an appliance "
            "recycler may open the sealed tubing"
        ),
        do_now=(
            "Unplug it and leave the tubing and the compressor as they are.",
            "Call an appliance recycler, say that the appliance holds refrigerant, and ask how to hand it "
            "over.",
        ),
        do_not=(NO_TRASH, NO_CURBSIDE, NO_MAIL, "Do not cut, bend or puncture the tubing or the compressor."),
        options=_refrigerant_options,
    ),
    "ionization_smoke_detector": Card(
        why=(
            "an ionization smoke detector holds a small radioactive source, and opening the detector damages "
            "the shielding around it"
        ),
        do_now=(
            "Remove the battery.",
            "Put the unopened detector in the household garbage, or take it to a community collection "
            "program.",
        ),
        do_not=("Do not open, crush or burn it.", NO_CURBSIDE),
        options=_smoke_detector_options,
    ),
}


def _subject(target: str, parts_list: Payload) -> str:
    if target == DEVICE:
        return "this device"
    names = {part["id"]: part["name"] for part in parts_list["parts"]}
    return f'the part "{names.get(target, target)}"'


def _manufacturer_contact(brand: str) -> str:
    known = brand.strip()
    if not known or known.lower().startswith(NO_BRAND):
        return (
            "No brand is known for this device: ask the seller it was bought from for disposal "
            "instructions, and do not agree to mail it back."
        )
    return (
        f"{known}: find its support contact on the maker's website or on the product label, say the battery "
        "is damaged, ask for disposal instructions, and do not agree to mail it back."
    )


def card(findings: Sequence[Payload], parts_list: Payload, zip_code: str = "") -> Payload:
    """The DisposalHandoff of a blocked report. `zip_code` is the job's ZIP code: five digits, or empty."""
    blocking = [finding for finding in findings if finding["outcome"] == BLOCK_JOB]
    if not blocking:
        raise ValueError("no block_job finding: only a blocked job gets a disposal card")
    first = min(blocking, key=lambda finding: list(CARDS).index(finding["hazard_class"]))
    text = CARDS[first["hazard_class"]]
    handoff: Payload = {
        "reason": f"We stopped because of {_subject(first['target'], parts_list)}: {text.why}.",
        "do_now": list(text.do_now),
        "do_not": list(text.do_not),
        "dropoff_options": text.options(zip_code),
    }
    if first["hazard_class"] == DAMAGED_LITHIUM:
        handoff["manufacturer_contact"] = _manufacturer_contact(parts_list["device"]["brand"])
    if zip_code:
        handoff["zip"] = zip_code
    return handoff
