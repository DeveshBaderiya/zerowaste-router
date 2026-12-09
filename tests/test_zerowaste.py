"""Tests for ZeroWaste Router material classification and cold-chain surplus food routing."""

from __future__ import annotations

from zerowaste.engine import FoodBatch, ShelterNeed, classify_item, route_surplus_food


def test_material_sorting_catches_contamination_and_hazards() -> None:
    greasy = classify_item("greasy pizza box", 0.4)
    assert greasy["recyclable"] is False
    assert greasy["contamination_risk"] == "high"

    battery = classify_item("swollen lithium power bank battery", 0.2)
    assert battery["contamination_risk"] == "critical_fire_hazard"

    can = classify_item("crushed aluminum soda can", 0.5)
    assert can["recyclable"] is True
    assert can["estimated_co2e_avoided_kg"] > 4.0


def test_surplus_food_routing_honors_cold_chain_and_spoilage_urgency() -> None:
    batches = [
        FoodBatch("B1", "Kitchen A", 21.15, 79.08, 25.0, 1.5, True),
        FoodBatch("B2", "Bakery B", 21.14, 79.07, 15.0, 6.0, False),
    ]
    shelters = [
        ShelterNeed("S1", "No-Fridge Shelter", 21.1501, 79.0801, 50.0, False),
        ShelterNeed("S2", "Fridge Shelter", 21.16, 79.09, 30.0, True),
    ]
    plan = route_surplus_food(batches, shelters)
    b1_routes = [a for a in plan["assignments"] if a["batch_id"] == "B1"]
    assert all(a["shelter_id"] == "S2" for a in b1_routes)
    assert plan["total_routed_kg"] == 40.0
    assert plan["unmatched_kg"] == 0.0
