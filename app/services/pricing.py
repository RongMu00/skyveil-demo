import json
from pathlib import Path
from app.models.schemas import PriceBreakdown

class PricingService:

    def __init__(self):
        self.pricing = json.loads(
            Path("./data/pricing.json").read_text()
        )

    def calculate(self, request) -> PriceBreakdown:
        answers = request.answers if hasattr(request, 'answers') else {}

        jewelry_type = request.jewelry_type
        metal        = answers.get("metal", "")
        stone_size   = answers.get("stone_size", "none")
        center_stone = answers.get("center_stone", "")
        finish       = answers.get("finish", "Polished")
        chain_length  = answers.get("chain_length", "")
        constraints   = answers.get("technical_constraints", [])
        bracelet_length = answers.get("bracelet_length", "")
        ring_size       = answers.get("ring_size", "")

        base       = self.pricing["base_price"].get(jewelry_type, 250)
        multiplier = self.pricing["metal_multiplier"].get(metal, 1.0)
        stone_cost = self._calculate_stone_cost(center_stone, stone_size)
        chain_cost = self.pricing.get(
            "chain_length_price", {}
        ).get(chain_length, 0)
        bracelet_cost = self.pricing.get(
            "bracelet_length_price", {}
        ).get(bracelet_length, 0)
        ring_cost = self.pricing.get(
            "ring_size_price", {}
        ).get(ring_size, 0)
        finish_cost = self.pricing["finish_price"].get(finish, 0)

        constraint_cost = sum(
            self.pricing.get("technical_constraint_price", {}).get(c, 0)
            for c in constraints
        )

        subtotal = (base * multiplier) + stone_cost + finish_cost + chain_cost + bracelet_cost + ring_cost + constraint_cost
        tax      = subtotal * self.pricing["tax_rate"]

        return PriceBreakdown(
            base_price=round(base * multiplier, 2),
            stone_cost=round(stone_cost, 2),
            finish_cost=round(finish_cost, 2),
            chain_cost=round(chain_cost, 2),
            constraint_cost=round(constraint_cost, 2),
            bracelet_cost=round(bracelet_cost, 2),
            ring_cost=round(ring_cost, 2),
            subtotal=round(subtotal, 2),
            tax=round(tax, 2),
            total=round(subtotal + tax, 2)
        )

    def _calculate_stone_cost(self, stone: str, size: str) -> float:
        size = size.replace(" each", "").strip()
        stone_lower = stone.lower()
        if "diamond" in stone_lower:
            category = "white_diamond"
        elif "sapphire" in stone_lower:
            category = "white_sapphire"
        elif "topaz" in stone_lower:
            category = "white_sapphire"    # ← same price tier as sapphire
        elif "moissanite" in stone_lower:
            category = "white_sapphire"    # ← same price tier
        elif "moonstone" in stone_lower:
            category = "moonstone"
        else:
            category = "colored_gemstone"
        
        return self.pricing["stone_price"].get(
            category, {}
        ).get(size, 0)