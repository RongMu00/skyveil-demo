from pydantic import BaseModel
from typing import Optional, Literal

class OrderTrigger(BaseModel):
    session_id: str
    selected_model_id: str
    mode: Optional[str] = None

class JewelrySpec(BaseModel):
    jewelry_type: Optional[str] = None
    metal: Optional[str] = None
    stone_category: Optional[str] = None
    stone_cut: Optional[str] = None
    stone_size: Optional[str] = None
    setting_style: Optional[str] = None
    band_profile: Optional[str] = None
    chain_type: Optional[str] = None
    style: Optional[str] = None
    max_length_mm: Optional[float] = None
    max_width_mm: Optional[float] = None
    confidence: Literal["high", "medium", "low"] = "low"
    conflicts: list[str] = []

class MaterialOption(BaseModel):
    metal: list[str]
    stone_cuts: list[str]
    stone_sizes: list[str]
    chain_types: Optional[list[str]] = None

class PriceRequest(BaseModel):
    session_id: str
    model_id: str
    jewelry_type: str
    metal: str
    stone_category: str
    stone_size: Optional[str] = None
    finish: Optional[str] = "Polished"

class PriceBreakdown(BaseModel):
    base_price: float
    stone_cost: float
    finish_cost: float
    subtotal: float
    tax: float
    total: float
    currency: str = "USD"

class OrderPanelResponse(BaseModel):
    session_id: str
    spec: JewelrySpec
    selected_image: Optional[str] = None
    model_file: Optional[str] = None
    model_id: Optional[str] = None
    round_num: Optional[int] = None
    summary: str
    material_options: Optional[MaterialOption] = None
    confidence: str
