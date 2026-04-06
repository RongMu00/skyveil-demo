from pydantic import BaseModel
from typing import Optional, Literal

class OrderTrigger(BaseModel):
    session_id: str
    selected_model_id: str
    mode: Optional[str] = None

class GeometryInfo(BaseModel):
    shape_profile: str
    structural_form: str
    detail_level: str
    height_to_width: float
    depth_to_width: float

class FieldState(BaseModel):
    value: Optional[str] = None
    state: Literal["confirmed", "suggested", "unknown"]
    source: Optional[str] = None

class JewelrySpec(BaseModel):
    jewelry_type: FieldState
    center_stone_category: FieldState
    metal_family: FieldState
    style: FieldState
    design_pattern: FieldState
    technical_constraints: list[str] = []
    confidence: Literal["high", "medium", "low"] = "low"
    conflicts: list[str] = []

# ── Selection Panel ─────────────────────────────────

class SelectionQuestion(BaseModel):
    id: str
    label: str
    type: str                               # single_select|multi_select
    options: list[str]
    pre_selected: Optional[str] = None
    pre_selected_state: Optional[str] = None  # confirmed|suggested|unknown
    source: Optional[str] = None            # conversation|image|3d_model
    required: bool = True

class UserSelectionOptions(BaseModel):
    jewelry_type: str
    questions: list[SelectionQuestion]

class UserConfirmedSelections(BaseModel):
    session_id: str
    model_id: str
    jewelry_type: str
    answers: dict                           # question_id → answer

# ── Panel Response ──────────────────────────────────

class OrderPanelResponse(BaseModel):
    session_id: str
    model_id: str
    round_num: int
    selected_image: Optional[str] = None
    model_file: Optional[str] = None
    design_summary: str
    geometry: Optional[GeometryInfo] = None
    selection_options: UserSelectionOptions
    spec: JewelrySpec
    confidence: str

# ── Price ───────────────────────────────────────────

class PriceRequest(BaseModel):
    session_id: str
    model_id: str
    jewelry_type: str
    answers: dict                           # same format as UserConfirmedSelections

class PriceBreakdown(BaseModel):
    base_price: float
    stone_cost: float
    finish_cost: float
    chain_cost: float = 0.0
    bracelet_cost: float = 0.0
    ring_cost: float = 0.0
    constraint_cost: float = 0.0
    subtotal: float
    tax: float
    total: float
    currency: str = "USD"


