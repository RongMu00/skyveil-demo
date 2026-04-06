import json
from pathlib import Path
from typing import Optional
from app.core.parser import ConversationParser
from app.core.image_utils import ImageUtils
from app.services.llm_service import LLMService
from app.models.schemas import (
    OrderTrigger, OrderPanelResponse, JewelrySpec,
    UserSelectionOptions, SelectionQuestion,
    GeometryInfo, FieldState
)

class Orchestrator:
    
    def __init__(self):
        self.parser = ConversationParser()
        self.image_utils = ImageUtils()
        self.llm = LLMService()
        self.sessions_path = Path("./inputs")
        self.materials = self._load_materials()
        self.pricing = self._load_pricing()

    async def process_order(self, trigger) -> OrderPanelResponse:
        session_path = self.sessions_path / trigger.session_id
        
        # Load and parse conversation
        conversation = (session_path / "conversation.txt").read_text()
        parsed = self.parser.parse(conversation)
        
        # Look up the specific model the user clicked
        model_info = parsed.model_registry.get(trigger.selected_model_id)
        
        if not model_info:
            raise ValueError(
                f"Model {trigger.selected_model_id} not found in session"
                f"Available: {list(parsed.model_registry.keys())}"
            )
        
        # # Check cache for this specific model
        # cached = self._load_cached_spec(session_path, trigger.selected_model_id)
        
        # if cached:
        #     spec = JewelrySpec(**cached)
        # else:
        # Build context relevant to THIS model only
        # Use conversation up to and including the round that generated it
        relevant_text = self._build_relevant_context(
            parsed, model_info["round_num"]
        )

        stl_props = None
        stl_path = session_path / model_info["file"]
        if stl_path.exists():
            stl_props = self.image_utils.extract_stl_properties(str(stl_path))
            if stl_props:
                relevant_text += self.image_utils.format_stl_context(
                    str(stl_path)
                )
        
        # Select images relevant to this model's round
        images = self._select_images_for_model(
            parsed, model_info, str(session_path)
        )
        
        spec = await self.llm.extract_spec(
            relevant_text, images, parsed.mode
        )

        # Build selection questions
        selection_options = self._build_selection_options(spec, stl_props)

        # Build geometry info
        geometry = self._build_geometry_info(stl_props)

        # Build panel response
        return self._build_panel(
            trigger.session_id,
            model_info,
            spec,
            selection_options,
            geometry
        )
            
        #     # Cache per model ID
        #     self._cache_spec(session_path, trigger.selected_model_id, spec)
        
        # # Build panel using this specific model
        # materials = self._get_material_options(spec)
        # return self._build_panel(
        #     trigger.session_id,
        #     session_path,
        #     spec,
        #     materials,
        #     model_info   # pass specific model info
        # )

    def _build_relevant_context(
        self, 
        parsed,
        up_to_round: int
    ) -> str:
        """
        Only include conversation up to and including
        the round that generated the selected model.
        Ignore later rounds — they belong to a different model.
        """
        blocks = parsed.full_text.split("[IMAGES_GENERATED")
        
        # Take conversation before round 1 + all rounds up to target
        relevant = blocks[0]  # pre-first-round text
        for i, block in enumerate(blocks[1:up_to_round + 1], 1):
            relevant += "[IMAGES_GENERATED" + block
        
        return relevant

    def _select_images_for_model(
        self,
        parsed,
        model_info: dict,
        session_path: str
    ) -> list[dict]:
        images = []
        target_round = model_info["round_num"]
        
        # User confirmed this specific design — always highest priority
        source_path = Path(session_path) / model_info["source_image"]
        if source_path.exists():
            images.append({
                "path": str(source_path),
                "role": "user_selected",
                "priority": 1
            })
        
        # Uploads before or during this round
        priority_map = {
            "sketch": 2,
            "style_reference": 3,
            "unknown": 4
        }
        for upload in parsed.uploads:
            upload_round = self._get_upload_round(upload, parsed)
            if upload_round <= target_round:
                path = Path(session_path) / upload["file"]
                if path.exists():
                    upload_type = upload.get("type", "unknown")
                    images.append({
                        "path": str(path),
                        "role": upload_type,
                        "priority": priority_map.get(upload_type, 4)
                    })
        
        return sorted(images, key=lambda x: x["priority"])

    def _build_geometry_info(self, stl_props: Optional[dict]) -> Optional[GeometryInfo]:
        if not stl_props:
            return None
        return GeometryInfo(
            shape_profile=stl_props["shape_profile"],
            structural_form=stl_props["flatness"],
            detail_level=stl_props["detail_level"],
            height_to_width=stl_props["height_to_width_ratio"],
            depth_to_width=stl_props["depth_to_width_ratio"]
        )

    def _build_selection_options(self, spec: JewelrySpec, stl_props: Optional[dict]) -> UserSelectionOptions:
        jewelry_type = spec.jewelry_type.value 
        type_config  = self.materials.get(jewelry_type, {})
        questions_config = type_config.get("material_questions", [])

         # Map spec fields to question IDs for pre-selection
        field_map = {
            "metal":          spec.metal_family,
            "center_stone":   spec.center_stone_category,
            "design_pattern": spec.design_pattern,
            "style":          spec.style,
        }

        resolved = []
        for q in questions_config:
            options = q.get("options", [])
            # Resolve dynamic options from materials.json
            if "options_key" in q:
                options = self._resolve_options(q["options_key"], spec)

            # Get pre-selection from Claude extraction
            pre_selected       = None
            pre_selected_state = "unknown"
            source             = None

            field_state = field_map.get(q["id"])
            if field_state and field_state.value:
                pre_selected = self._map_to_display(
                    q["id"], field_state.value, options
                )
                pre_selected_state = field_state.state
                source             = field_state.source
            
            if q["id"] in ["metal", "center_stone"]:
                pre_selected = None
                if field_state and field_state.value:
                    # We know the family, so suggest not unknown
                    pre_selected_state = "suggested"
                    source             = field_state.source
                else:
                    pre_selected_state = "unknown"
                    source             = None


            # Apply STL hints if no confirmed value yet
            if pre_selected_state != "confirmed" and stl_props:
                stl_suggestion = self._get_stl_hint(
                    q, stl_props, options
                )
                if stl_suggestion and not pre_selected:
                    pre_selected       = stl_suggestion
                    pre_selected_state = "suggested"
                    source             = "3d_model"

            resolved.append(SelectionQuestion(
                id=q["id"],
                label=q["label"],
                type=q["type"],
                options=options,
                pre_selected=pre_selected,
                pre_selected_state=pre_selected_state,
                source=source,
                required=q.get("required", True)
            ))

        return UserSelectionOptions(
            jewelry_type=jewelry_type,
            questions=resolved
        )

    def _resolve_options(self, options_key: str, spec: JewelrySpec) -> list[str]:
        lookup = self.materials.get(options_key, {})

        if options_key == "metals_by_family":
            family = spec.metal_family.value if spec.metal_family.value else "default"
            return lookup.get(family, lookup.get("default", []))

        if options_key == "stones_by_category":
            category = spec.center_stone_category.value \
                if spec.center_stone_category.value else "default"
            return lookup.get(category, lookup.get("default", []))

        return []

    def _map_to_display(
        self,
        question_id: str,
        raw_value: str,
        options: list[str]
    ) -> Optional[str]:
        DISPLAY_MAP = {
            "style": {
                "minimalist":      "Minimalist",
                "vintage":         "Vintage",
                "modern":          "Modern",
                "celestial":       "Celestial",
                "nature_inspired": "Nature Inspired",
                "bold":            "Bold"
            },
            "design_pattern": {
                "solitaire":  "Solitaire",
                "halo":       "Halo",
                "eternity":   "Eternity",
                "pendant":    "Pendant",
                "crescent":   "Crescent Moon",
                "cluster":    "Cluster"
            }
        }
        
        mapped = DISPLAY_MAP.get(question_id, {})
        if isinstance(mapped, dict):
            result = mapped.get(raw_value)
            if result and result in options:
                return result
        
        # Direct match fallback
        if raw_value in options:
            return raw_value
        
        return None

    def _get_stl_hint(
        self,
        question_config: dict,
        stl_props: dict,
        options: list[str]
    ) -> Optional[str]:
        hint_key = question_config.get("stl_hint")
        if not hint_key:
            return None

        shape_hints = self.materials.get(
            "stl_shape_hints", {}
        ).get(stl_props["shape_profile"], {})

        suggested = shape_hints.get(hint_key, [])
        for s in suggested:
            if s in options:
                return s
        return None


    def _build_panel(
        self, 
        session_id: str,
        model_info: dict,
        spec: JewelrySpec,
        selection_options: UserSelectionOptions,
        geometry: Optional[GeometryInfo]
    ) -> OrderPanelResponse:
        
        return OrderPanelResponse(
            session_id=session_id,
            model_id=model_info["id"],
            round_num=model_info["round_num"],
            selected_image=model_info["source_image"],
            model_file=model_info["file"],
            design_summary=self._build_design_summary(spec, geometry),
            geometry=geometry,
            selection_options=selection_options,
            spec=spec,
            confidence=spec.confidence
        )

    def _build_design_summary(
        self,
        spec: JewelrySpec,
        geometry: Optional[GeometryInfo]
    ) -> str:
        parts = []

        if spec.design_pattern and spec.design_pattern.value:
            parts.append(
                spec.design_pattern.value.replace("_", " ").title()
            )
        if spec.jewelry_type and spec.jewelry_type.value:
            parts.append(spec.jewelry_type.value)
        if geometry:
            if geometry.structural_form == "very_flat":
                parts.append("flat profile")
            if geometry.shape_profile == "tall_vertical":
                parts.append("elongated form")

        return ", ".join(parts) if parts else "Custom design"

    # ── Data Loading ────────────────────────────────

    def _load_materials(self) -> dict:
        path = Path("./data/materials.json")
        if path.exists():
            return json.loads(path.read_text())
        return {}

    def _load_pricing(self) -> dict:
        path = Path("./data/pricing.json")
        if path.exists():
            return json.loads(path.read_text())
        return {}


    def _get_upload_round(self, upload: dict, parsed) -> int:
        """
        Determine which round an upload belongs to
        by finding its position relative to IMAGES_GENERATED blocks
        """
        upload_file = upload["file"]
        full_text = parsed.full_text
        
        # Find position of this upload in the text
        upload_pos = full_text.find(upload_file)
        if upload_pos == -1:
            return 0
        
        # Count how many IMAGES_GENERATED blocks appear before it
        text_before = full_text[:upload_pos]
        round_num = text_before.count("[IMAGES_GENERATED")
        
        return round_num  # 0 means before any round