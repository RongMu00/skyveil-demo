from fastapi import APIRouter, HTTPException
from app.models.schemas import OrderTrigger, OrderPanelResponse, PriceRequest, PriceBreakdown
from app.services.orchestrator import Orchestrator
from app.services.pricing import PricingService

router = APIRouter()
orchestrator = Orchestrator()
pricing_service = PricingService()

@router.post("/order-panel", response_model=OrderPanelResponse)
async def get_order_panel(trigger: OrderTrigger):
    try:
        return await orchestrator.process_order(trigger)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Session {trigger.session_id} not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/price-estimate", response_model=PriceBreakdown)
async def get_price_estimate(request: PriceRequest):
    try:
        return pricing_service.calculate(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/sessions")
async def list_sessions():
    from pathlib import Path
    sessions = [d.name for d in Path("./inputs").iterdir() if d.is_dir()]
    sessions.sort()
    return {"sessions": sessions}

@router.get("/sessions/{session_id}/models")
async def list_models(session_id: str):
    try:
        from pathlib import Path
        session_path = Path("./inputs") / session_id
        conv_path = session_path / "conversation.txt"
        
        if not conv_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Session {session_id} not found"
            )
        
        from app.core.parser import ConversationParser
        parser = ConversationParser()
        parsed = parser.parse(conv_path.read_text())
        
        models = [
            {
                "model_id":     model_id,
                "round_num":    info["round_num"],
                "source_image": info["source_image"],
                "model_file":   info["file"]
            }
            for model_id, info in parsed.model_registry.items()
        ]
        
        return {"session_id": session_id, "models": models}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health():
    return {"status": "ok"}