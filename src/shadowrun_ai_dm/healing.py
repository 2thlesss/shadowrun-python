from __future__ import annotations

from random import Random

from .dice import DiceRng, roll_d6_pool
from .models import Character, DamageTrack, GameState

CONDITION_MODIFIERS = {"good": 0, "average": -1, "poor": -2, "bad": -3, "terrible": -4}


def first_aid(
    state: GameState, patient: Character, track: DamageTrack, rng: DiceRng | None = None,
) -> str:
    healer = state.player
    if state.combat is not None:
        raise ValueError("First aid is currently available outside tracked combat only.")
    if healer.is_down:
        raise ValueError("You are down and cannot administer first aid.")
    if track not in {"physical", "stun"}:
        raise ValueError("Choose physical or stun damage.")
    damage = patient.physical_damage if track == "physical" else patient.stun_damage
    if damage == 0:
        raise ValueError(f"{patient.name} has no {track} damage to treat.")
    eligible = [
        wound for wound in patient.wounds
        if wound.track == track and wound.boxes > 0
        and wound.age_seconds is not None and wound.age_seconds <= 12 * 3600
        and not wound.first_aid_attempted and not wound.magically_healed
    ]
    if not eligible:
        raise ValueError("No eligible wounds: first aid needs untreated injuries no more than 12 hours old with a known age.")
    kits = [item for item in healer.inventory if item.category == "medkit" and 1 <= item.rating <= 6 and item.supplies > 0]
    kit = max(kits, key=lambda item: item.rating, default=None)
    skill = healer.skill("First Aid")
    if kit is None and skill <= 0:
        raise ValueError("First aid requires training or a supplied medkit. Check 'inv'.")
    skill_cap = skill if skill > 0 else kit.rating
    medical_dice = skill + kit.rating if skill > 0 and kit else skill_cap
    modifier = CONDITION_MODIFIERS.get(state.medical_conditions, -2)
    if kit is None:
        modifier -= 3
    pool = max(0, healer.attribute("Logic") + medical_dice + healer.wound_modifier + modifier)
    if pool == 0:
        raise ValueError("No first-aid dice remain after wound and treatment-condition penalties.")
    roller = rng or Random()
    result = roll_d6_pool(pool, roller)
    attempted = min(sum(wound.boxes for wound in eligible), skill_cap)
    healed = min(attempted, max(0, result.hits - 2))
    harm = (roller.randint(1, 6) + 1) // 2 if result.critical_glitch else 0
    if kit:
        kit.supplies -= 1
    for wound in eligible:
        wound.first_aid_attempted = True
    remaining = healed
    for wound in eligible:
        removed = min(wound.boxes, remaining)
        wound.boxes -= removed
        remaining -= removed
    if track == "physical":
        patient.physical_damage -= healed
    else:
        patient.stun_damage -= healed
    patient.wounds = [wound for wound in patient.wounds if wound.boxes > 0]
    if harm:
        before = patient.physical_damage if track == "physical" else patient.stun_damage
        patient.apply_damage(harm, track)
        after = patient.physical_damage if track == "physical" else patient.stun_damage
        harm = after - before
        # A treatment complication must not create another free treatment attempt.
        for wound in patient.wounds:
            if wound.track == track:
                wound.first_aid_attempted = True
    patient.recovery_hours = 0
    seconds = 3 * (attempted + harm)
    state.advance_time(seconds)
    supplies = f" {kit.name}: {kit.supplies} treatments left." if kit else " No medkit used."
    return (
        f"First aid on {patient.name}: {pool} dice -> {result.hits} hits ({result.status_text}). "
        f"Healed {healed} {track}; added {harm} damage. Treatment took {seconds} seconds.{supplies}"
    )


def recover(state: GameState, hours: int, rng: DiceRng | None = None) -> str:
    if not 1 <= hours <= 168:
        raise ValueError("Choose 1 to 168 whole hours.")
    if state.combat is not None:
        raise ValueError("You cannot rest or sleep during tracked combat.")
    if state.living_npcs():
        raise ValueError("Active opposition remains. Resolve the encounter before resting.")
    patient = state.player
    if patient.physical_damage >= patient.physical_track:
        raise ValueError("Your Physical monitor is full; outside medical help is needed before resting.")
    roller = rng or Random()
    start = state.elapsed_seconds
    healed = {"physical": 0, "stun": 0}
    harm = {"physical": 0, "stun": 0}
    rolls = []
    for _ in range(hours):
        state.advance_time(3600)
        if patient.stun_damage:
            track = "stun"
            patient.recovery_hours = 0
            pool = patient.attribute("Body") + patient.attribute("Willpower")
            interval = 1
        elif patient.physical_damage:
            patient.recovery_hours += 1
            if patient.recovery_hours < 24:
                continue
            patient.recovery_hours = 0
            track = "physical"
            pool = patient.attribute("Body") * 2
            interval = 24
        else:
            patient.recovery_hours = 0
            continue
        result = roll_d6_pool(pool, roller)
        if result.glitch:
            # Complete the rulebook's extra rest interval before applying this result.
            state.advance_time(interval * 3600)
        damage = patient.stun_damage if track == "stun" else patient.physical_damage
        amount = min(damage, result.hits)
        patient.heal(amount, track)
        healed[track] += amount
        extra = (roller.randint(1, 6) + 1) // 2 if result.critical_glitch else 0
        if extra:
            before = patient.stun_damage if track == "stun" else patient.physical_damage
            patient.apply_damage(extra, track)
            after = patient.stun_damage if track == "stun" else patient.physical_damage
            harm[track] += after - before
        rolls.append(f"{track}: {pool} dice, {result.hits} hits ({result.status_text})")
        if patient.physical_damage >= patient.physical_track:
            break
    elapsed = (state.elapsed_seconds - start) // 3600
    # Existing clocks are scene beats, not hours. Extended downtime expires them.
    for name in state.clocks:
        state.clocks[name] = 0
    detail = "; ".join(rolls) if rolls else "No recovery test was due."
    return (
        f"Rested {elapsed} {'hour' if elapsed == 1 else 'hours'}. "
        f"Healed {healed['stun']} stun and {healed['physical']} physical. "
        f"Added {harm['stun']} stun and {harm['physical']} physical from complications.\n"
        f"{detail}\nPhysical recovery progress: {patient.recovery_hours}/24 uninterrupted hours."
    )


def recovery_status(state: GameState) -> str:
    character = state.player
    eligible = sum(
        wound.boxes for wound in character.wounds
        if wound.age_seconds is not None and wound.age_seconds <= 43200
        and not wound.first_aid_attempted and not wound.magically_healed
    )
    kits = [item for item in character.inventory if item.category == "medkit"]
    supplies = ", ".join(f"{kit.name} R{kit.rating}: {kit.supplies} treatments" for kit in kits) or "none"
    return (
        f"Game time elapsed: {state.elapsed_seconds // 3600}h "
        f"{state.elapsed_seconds % 3600 // 60}m {state.elapsed_seconds % 60}s.\n"
        f"Physical recovery: {character.recovery_hours}/24 uninterrupted hours; "
        f"first-aid eligible: {eligible} damage boxes. Treatment conditions: {state.medical_conditions}.\n"
        f"Medkits: {supplies}."
    )
