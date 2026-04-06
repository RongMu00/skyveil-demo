import json
from pathlib import Path
from app.models.schemas import PriceBreakdown

class PricingService:
    
    def __init__(self):
        self.pricing = json.loads(
            Path("./data/pricing.json").read_text()
        )
    
    def calculate(self, request) -> PriceBreakdown:
        base = self.pricing["base_price"].get(
            request.jewelry_type, 250
        )
        multiplier = self.pricing["metal_multiplier"].get(
            request.metal, 1.0
        )
        stone = self.pricing["stone_price"].get(
            request.stone_category, {}
        ).get(request.stone_size or "none", 0)
        
        finish_cost = self.pricing["finish_price"].get(
            request.finish or "Polished", 0
        )
        
        subtotal = (base * multiplier) + stone + finish_cost
        tax = subtotal * self.pricing["tax_rate"]
        
        return PriceBreakdown(
            base_price=round(base * multiplier, 2),
            stone_cost=round(stone, 2),
            finish_cost=round(finish_cost, 2),
            subtotal=round(subtotal, 2),
            tax=round(tax, 2),
            total=round(subtotal + tax, 2)
        )