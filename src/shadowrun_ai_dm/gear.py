from __future__ import annotations

from .models import Armor, Weapon

ARES_PREDATOR_IV = Weapon(
    id="ares-predator-iv",
    name="Ares Predator IV",
    skill="Pistols",
    damage_value=5,
    damage_track="physical",
    armor_penetration=-1,
    modes=("SA",),
    ammo_capacity=15,
)

COLT_AMERICA_L36 = Weapon(
    id="colt-america-l36",
    name="Colt America L36",
    skill="Pistols",
    damage_value=4,
    damage_track="physical",
    armor_penetration=0,
    modes=("SA",),
    ammo_capacity=11,
)

ARMOR_CLOTHING = Armor(
    id="armor-clothing",
    name="Armor Clothing",
    ballistic=4,
    impact=0,
)

ARMOR_JACKET = Armor(
    id="armor-jacket",
    name="Armor Jacket",
    ballistic=8,
    impact=6,
)

LINED_COAT = Armor(
    id="lined-coat",
    name="Lined Coat",
    ballistic=6,
    impact=4,
)
