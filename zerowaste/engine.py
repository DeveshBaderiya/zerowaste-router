"""Rule-based material sorting advisor, contamination risk engine, and surplus food rescue router."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any


MATERIAL_CATALOG: dict[str, dict[str, Any]] = {
    "pet_bottle": {
        "keywords": ("pet", "water bottle", "soda bottle", "plastic #1", "clear bottle"),
        "stream": "Dry Recyclables (Blue Bin)",
        "recyclable": True,
        "contamination_risk": "low",
        "prep_steps": "Empty liquid, crush flat, keep cap attached if local MRF accepts PP caps.",
        "co2e_saved_kg_per_kg": 1.85,
    },
    "greasy_pizza_box": {
        "keywords": ("greasy pizza", "oil-stained cardboard", "soiled box", "food-stained paper"),
        "stream": "Compost / Organics (Green Bin) — tear off clean lid for Dry Recyclables",
        "recyclable": False,
        "contamination_risk": "high",
        "prep_steps": "Never place oil-soaked fibers into paper recycling; grease spoils pulp batches.",
        "co2e_saved_kg_per_kg": 0.92,
    },
    "aluminum_can": {
        "keywords": ("aluminum", "aluminium", "soda can", "tin can", "beverage can"),
        "stream": "Metal Recyclables (High Value)",
        "recyclable": True,
        "contamination_risk": "low",
        "prep_steps": "Quick rinse; infinitely recyclable with 95% energy savings vs virgin ore.",
        "co2e_saved_kg_per_kg": 9.10,
    },
    "lithium_battery": {
        "keywords": ("lithium", "li-ion", "battery", "power bank", "vape"),
        "stream": "Hazardous E-Waste Drop-Off ONLY (Never Curbside Bin)",
        "recyclable": True,
        "contamination_risk": "critical_fire_hazard",
        "prep_steps": "Tape terminals and take to certified e-waste drop-off; prevents MRF truck fires.",
        "co2e_saved_kg_per_kg": 3.40,
    },
    "mlp_chips_pouch": {
        "keywords": ("chips packet", "foil wrapper", "multi-layer", "mlp", "snack pouch"),
        "stream": "Residual / RDF Co-Processing (or Specialized MLP Takeback)",
        "recyclable": False,
        "contamination_risk": "medium",
        "prep_steps": "Keep out of single-stream plastic recycling; laminated foil-polymer fails mechanical sorting.",
        "co2e_saved_kg_per_kg": 0.45,
    },
    "clean_cardboard": {
        "keywords": ("cardboard", "shipping box", "corrugated", "amazon box", "carton"),
        "stream": "Paper & Cardboard Recyclables",
        "recyclable": True,
        "contamination_risk": "low",
        "prep_steps": "Remove packing tape/poly-mailers and flatten dry.",
        "co2e_saved_kg_per_kg": 1.15,
    },
}


def classify_item(description: str, weight_kg: float = 0.25) -> dict[str, Any]:
    """Classify an item description into sorting stream, contamination risk, and CO2e diversion."""
    lower = description.lower().strip()
    matched_key = None
    for key, spec in MATERIAL_CATALOG.items():
        if any(kw in lower for kw in spec["keywords"]):
            matched_key = key
            break

    if matched_key is None:
        return {
            "item": description,
            "matched_category": "unknown_audit_needed",
            "stream": "Manual Check / Local Municipal Lookup",
            "recyclable": False,
            "contamination_risk": "medium",
            "prep_steps": "Avoid wish-cycling: check resin code (#1-#7) or local guidelines before placing in recycling.",
            "estimated_co2e_avoided_kg": 0.0,
        }

    spec = MATERIAL_CATALOG[matched_key]
    return {
        "item": description,
        "matched_category": matched_key,
        "stream": spec["stream"],
        "recyclable": spec["recyclable"],
        "contamination_risk": spec["contamination_risk"],
        "prep_steps": spec["prep_steps"],
        "estimated_co2e_avoided_kg": round(weight_kg * spec["co2e_saved_kg_per_kg"], 3),
    }


@dataclass(slots=True)
class FoodBatch:
    batch_id: str
    donor_name: str
    lat: float
    lon: float
    kg_surplus: float
    hours_until_spoilage: float
    requires_cold_chain: bool


@dataclass(slots=True)
class ShelterNeed:
    shelter_id: str
    name: str
    lat: float
    lon: float
    capacity_kg: float
    has_refrigeration: bool


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def route_surplus_food(
    batches: list[FoodBatch],
    shelters: list[ShelterNeed],
) -> dict[str, Any]:
    """Urgency-first surplus food allocation honoring cold-chain and shelter capacity constraints."""
    rem_cap = {s.shelter_id: s.capacity_kg for s in shelters}
    by_id = {s.shelter_id: s for s in shelters}

    # Prioritize batches closest to spoilage first
    ordered_batches = sorted(batches, key=lambda b: (b.hours_until_spoilage, -b.kg_surplus))
    assignments: list[dict[str, Any]] = []
    unmatched_kg = 0.0
    total_routed_kg = 0.0
    total_distance_km = 0.0

    for batch in ordered_batches:
        eligible = [
            s
            for s in shelters
            if rem_cap[s.shelter_id] > 0.1 and (not batch.requires_cold_chain or s.has_refrigeration)
        ]
        # Nearest feasible shelter
        eligible.sort(key=lambda s: _haversine_km(batch.lat, batch.lon, s.lat, s.lon))

        kg_left = batch.kg_surplus
        for shelter in eligible:
            if kg_left <= 0.01:
                break
            take = min(kg_left, rem_cap[shelter.shelter_id])
            dist = round(_haversine_km(batch.lat, batch.lon, shelter.lat, shelter.lon), 2)
            rem_cap[shelter.shelter_id] = round(rem_cap[shelter.shelter_id] - take, 2)
            kg_left = round(kg_left - take, 2)
            total_routed_kg += take
            total_distance_km += dist
            assignments.append(
                {
                    "batch_id": batch.batch_id,
                    "donor": batch.donor_name,
                    "shelter_id": shelter.shelter_id,
                    "shelter": shelter.name,
                    "routed_kg": round(take, 2),
                    "distance_km": dist,
                    "cold_chain_verified": (not batch.requires_cold_chain) or shelter.has_refrigeration,
                    "spoilage_window_hr": batch.hours_until_spoilage,
                }
            )
        unmatched_kg += kg_left

    meals_saved = int(round(total_routed_kg * 2.5))
    co2e_avoided_kg = round(total_routed_kg * 2.54, 2)  # EPA/WRAP ~2.54 kg CO2e per kg diverted food waste
    return {
        "assignments": assignments,
        "total_routed_kg": round(total_routed_kg, 2),
        "unmatched_kg": round(unmatched_kg, 2),
        "estimated_meals_rescued": meals_saved,
        "co2e_avoided_kg": co2e_avoided_kg,
        "total_route_distance_km": round(total_distance_km, 2),
    }
