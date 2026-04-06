import json
from pathlib import Path
from app.core.parser import ConversationParser
from app.core.image_utils import ImageUtils
from app.services.llm_service import LLMService
from app.models.schemas import (
    OrderPanelResponse, JewelrySpec, MaterialOption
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
        
        # Select images relevant to this model's round
        images = self._select_images_for_model(
            parsed, model_info, str(session_path)
        )
        
        spec = await self.llm.extract_spec(
            relevant_text, images, parsed.mode
        )

        materials = self._get_material_options(spec)
        return self._build_panel(trigger.session_id, session_path, spec, materials, model_info)
            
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

    def _build_panel(
        self, 
        session_id: str,
        session_path: Path,
        spec: JewelrySpec,
        materials: MaterialOption,
        model_info: dict
    ) -> OrderPanelResponse:
        
        return OrderPanelResponse(
            session_id=session_id,
            spec=spec,
            selected_image=model_info["source_image"],  # from model_info
            model_file=model_info["file"],              # from model_info
            model_id=model_info["id"],
            round_num=model_info["round_num"],
            summary=self._build_summary(spec),
            material_options=materials,
            confidence=spec.confidence,
            had_intent_reset=False
        )
    
    def _build_summary(self, spec: JewelrySpec) -> str:
        parts = []
        if spec.jewelry_type:
            parts.append(spec.jewelry_type.capitalize())
        if spec.metal:
            parts.append(spec.metal.replace("_", " ").title())
        if spec.stone_category:
            parts.append(f"with {spec.stone_category}")
        if spec.setting_style:
            parts.append(f"{spec.setting_style} setting")
        return ", ".join(parts) if parts else "Design details pending"
    
    def _get_material_options(self, spec: JewelrySpec) -> MaterialOption:
        key = spec.stone_category or "default"
        data = self.materials.get(key, self.materials["default"])
        return MaterialOption(**data)
    
    def _load_cached_spec(self, session_path: Path, model_id: str) -> dict | None:
        cache_file = session_path / "session.json"
        if cache_file.exists():
            data = json.loads(cache_file.read_text())
            return data.get("model_specs", {}).get(model_id)
        return None
    
    def _cache_spec(self, session_path: Path, spec: JewelrySpec):
        cache_file = session_path / "session.json"
        existing = {}
        if cache_file.exists():
            existing = json.loads(cache_file.read_text())
        if "model_specs" not in existing:
            existing["model_specs"] = {}
        existing["extracted_spec"] = spec.model_dump()
        cache_file.write_text(json.dumps(existing, indent=2))
    
    def _load_materials(self) -> dict:
        path = Path("./data/materials.json")
        if path.exists():
            return json.loads(path.read_text())
        return {"default": {
            "metal": ["18k White Gold", "Platinum", "Sterling Silver"],
            "stone_cuts": ["Round", "Oval", "Princess"],
            "stone_sizes": ["0.25ct", "0.5ct", "1.0ct"]
        }}
    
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