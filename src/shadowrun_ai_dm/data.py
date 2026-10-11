from __future__ import annotations

from uuid import uuid4

from .gear import ARES_PREDATOR_IV, ARMOR_CLOTHING, ARMOR_JACKET, COLT_AMERICA_L36
from .models import Ammunition, Character, GameState, InventoryItem


def build_default_state() -> GameState:
    player = Character(
        name="Kestrel",
        role="Street Samurai",
        attributes={
            "Body": 4,
            "Agility": 5,
            "Reaction": 5,
            "Strength": 3,
            "Charisma": 2,
            "Intuition": 4,
            "Logic": 3,
            "Willpower": 3,
        },
        skills={
            "Pistols": 4,
            "Infiltration": 3,
            "Perception": 3,
            "Negotiation": 1,
            "Dodge": 3,
            "First Aid": 2,
        },
        armor=ARMOR_JACKET,
        weapons=[ARES_PREDATOR_IV],
        ammunition={ARES_PREDATOR_IV.id: Ammunition(15, [15, 15])},
        inventory=[
            InventoryItem("runner-clothes", "Runner clothes", "clothing", "outfit"),
            InventoryItem("medkit-3", "Medkit", "medkit", rating=3, supplies=3),
        ],
        worn_item_ids={"runner-clothes"},
        nuyen=500,
        edge=2,
        notes=["Prebuilt runner for the first prototype."],
    )

    ganger = Character(
        name="Redline Lookout",
        role="Ganger",
        attributes={
            "Body": 3,
            "Agility": 3,
            "Reaction": 3,
            "Strength": 3,
            "Charisma": 2,
            "Intuition": 3,
            "Logic": 2,
            "Willpower": 2,
        },
        skills={
            "Pistols": 3,
            "Perception": 2,
            "Dodge": 2,
            "Negotiation": 1,
        },
        armor=ARMOR_CLOTHING,
        weapons=[COLT_AMERICA_L36],
        ammunition={COLT_AMERICA_L36.id: Ammunition(11, [11])},
        inventory=[InventoryItem("clinic-keycard", "Clinic keycard", "story")],
        nuyen=40,
        edge=1,
        notes=["Nervous, loyal to the local gang, not eager to die."],
    )

    return GameState(
        session_id=str(uuid4()),
        scene_title="The Neon Loading Dock",
        location="A rain-slick service alley behind a closed biotech clinic.",
        objective="Recover a stolen commlink from the Redline gang before their buyer arrives.",
        player=player,
        npcs=[ganger],
        clocks={"buyer_arrives": 2},
        medical_conditions="bad",
    )
