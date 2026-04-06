import re
from dataclasses import dataclass, field
from typing import Optional, Literal

@dataclass
class ParsedSession:
    mode: str
    full_text: str
    rounds: list[dict]
    uploads: list[dict]
    selected_images: list[dict]
    model_registry: dict

class ConversationParser:

    def parse(self, conversation_text: str) -> ParsedSession:
        return ParsedSession(
            mode=self._detect_mode(conversation_text),
            full_text=conversation_text,
            rounds=self._extract_rounds(conversation_text),
            uploads=self._extract_uploads(conversation_text),
            selected_images=self._extract_selections(conversation_text),
            model_registry=self._extract_model_registry(conversation_text),
        )

    def _detect_mode(self, text:str) -> str:
        if text.startswith("[USER] Start") and "scale from 1 to 10" in text:
            return "dream_mode"
        if "[QUICK_PROMPT]" in text:
            return "quick_prompt"
        return "regular"
    
    def _extract_uploads(self, text: str) -> list[dict]:
        uploads = []
        pattern = r'\[IMAGE_UPLOAD[^\]]*\]\[file=([^\]]+)\]'
        for match in re.finditer(pattern, text):
            uploads.append({"file": match.group(1)})
        return uploads

    def _extract_selections(self, text: str) -> list[dict]:
        selections = []
        pattern = r'\[USER_SELECTED[^\]]*\]\[file=([^\]]+)\]'
        for match in re.finditer(pattern, text):
            selections.append({"file": match.group(1)})
        return selections

    def _extract_model_registry(self, text:str) -> dict:
        registry = {}
        blocks = text.split("[IMAGES_GENERATED")
        
        for i, block in enumerate(blocks[1:], 1):
            # Extract model info
            model_match = re.search(
                r'\[3D_GENERATED\]\[id=([^\]]+)\]\[source=([^\]]+)\]\[file=([^\]]+)\]',
                block
            )
            if model_match:
                model_id = model_match.group(1)
                registry[model_id] = {
                    "id": model_id,
                    "file": model_match.group(3),
                    "source_image": model_match.group(2),
                    "round_num": i,
                    "preceding_text": blocks[i - 1]  # text before this round
                }
        
        return registry

    def _extract_rounds(self, text: str) -> list[dict]:
        rounds = []
        blocks = text.split("[IMAGES_GENERATED")
        for i, block in enumerate(blocks[1:], 1):
            images = re.findall(r'\[IMG[^\]]*\]\[file=([^\]]+)\]', block)
            selected = re.findall(r'\[USER_SELECTED[^\]]*\]\[file=([^\]]+)\]', block)
            rounds.append({
                "round_num": i,
                "images": images,
                "selected": selected[0] if selected else None,
                "had_selection": len(selected) > 0,
                "preceding_text": blocks[i - 1]
            })
        return rounds