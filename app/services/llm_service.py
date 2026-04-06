import os
import json
from anthropic import Anthropic
from app.core.image_utils import ImageUtils
from app.models.schemas import JewelrySpec

class LLMService:
    def __init__(self):
        self.client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.image_utils = ImageUtils()
        self.model = os.getenv("MODEL_NAME", "claude-sonnet-4-5")

    async def extract_spec(
        self,
        conversation_text: str,
        images: list[dict],
        mode: str,
    ) -> JewelrySpec:
        content = self._build_content(conversation_text, images, mode)

        response = self.client.messages.create(
            model=self.model,
            max_tokens=1000,
            system=self._system_prompt(mode),
            messages=[{
                "role": "user",
                "content": content
            }]
        )

        raw = response.content[0].text
        print("=== Claude raw response ===")
        print(repr(raw))
        print("===========================")
        
        data = self._parse_response(raw)
        return JewelrySpec(**data)

    def _parse_response(self, raw: str) -> dict:
        # Strip whitespace
        raw = raw.strip()
        
        # Strip markdown code blocks
        if raw.startswith("```"):
            lines = raw.split("\n")
            # Remove first line (```json) and last line (```)
            raw = "\n".join(lines[1:-1])
        
        raw = raw.strip()
        
        if not raw:
            raise ValueError("Claude returned empty response")
        
        return json.loads(raw)
        
    def _build_content(
        self,
        text: str,
        images: list[dict],
        mode: str,
    ) -> list:

        content = []
        for img in images:
            content.append({
                "type": "text",
                "text": f"[{img['role'].upper()}]"
            })
            content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": self.image_utils.encode_image(img["path"])
                }
            })

        content.append({
            "type": "text",
            "text": f"Conversation ({mode}):\n\n{text}"
        })

        return content

    def _system_prompt(self, mode: str) -> str:
        
        mode_instruction = {
            "dream_mode": """
This is a Dream Mode conversation with 1-10 scale answers.
- Raw scale answers are ground truth
- AI summary paragraph is supporting context only
- If scale answers contradict AI summary, trust scale answers
""",
            "quick_prompt": """
This is a Quick Prompt conversation with structured tag inputs.
- Tag selections are high confidence
- Treat them as explicit user choices
""",
            "regular": """
This is a free text conversation.
- Extract from natural language directly
- Later statements override earlier ones
"""
        }.get(mode, "")
        
        return f"""
You extract jewelry specifications from design conversations.
{mode_instruction}

Images provided have role labels above them:
- USER_REFERENCE: user uploaded, highest trust for style intent
- USER_SELECTED: user chose this generated design, high trust
- CANDIDATE: generated but not selected, low trust

Return ONLY valid JSON matching this schema:
{{
    "jewelry_type": "necklace|ring|earring|bracelet|null",
    "metal": "string or null",
    "stone_category": "string or null",
    "stone_cut": "string or null",
    "stone_size": "string or null",
    "setting_style": "string or null",
    "band_profile": "string or null",
    "chain_type": "string or null",
    "style": "string or null",
    "max_length_mm": "number or null",
    "max_width_mm": "number or null",
    "confidence": "high|medium|low",
    "conflicts": ["list of conflict descriptions"]
}}

No explanation. JSON only.
"""
