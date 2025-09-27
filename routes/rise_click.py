import httpx
from fastapi import APIRouter, HTTPException

from app.schemas.rise_click import PaymentResponse, PaymentRequest

router = APIRouter()


# Replace with your actual token
RISECLICK_TOKEN = "8DD2F1BC-051D-431E-9EA3-911753763DB0_78089111"
RISECLICK_API_URL = "https://riseclick.store/payin/index.php"

@router.post("/create-payment-link", response_model=PaymentResponse)
async def create_payment_link(data: PaymentRequest):
    headers = {
        "Authorization": f"Bearer {RISECLICK_TOKEN}",
        "Content-Type": "application/json"
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                RISECLICK_API_URL,
                json=data.dict(),
                headers=headers
            )

        if response.status_code != 200:
            raise HTTPException(status_code=500, detail="Failed to generate payment link")

        response_data = response.json()

        if response_data.get("status") != "success":
            raise HTTPException(status_code=400, detail=response_data.get("remark", "Payment link generation failed"))

        return response_data

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))