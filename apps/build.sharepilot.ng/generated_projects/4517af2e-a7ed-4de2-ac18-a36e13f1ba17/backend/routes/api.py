from fastapi import APIRouter, HTTPException, status
from backend.models.database import ProductRequest, ProductResponse

router = APIRouter(
    prefix="/api/v1",
    tags=["calculator"],
    responses={404: {"description": "Not found"}},
)

@router.post("/calculate/product", response_model=ProductResponse)
async def calculate_product(request: ProductRequest):
    """
    Calculates the product of two numbers.

    Args:
        request (ProductRequest): A Pydantic model containing `number1` and `number2`.

    Returns:
        ProductResponse: A Pydantic model containing the original numbers and their product.

    Raises:
        HTTPException: If an unexpected error occurs during calculation.
    """
    try:
        product = request.number1 * request.number2
        return ProductResponse(
            number1=request.number1,
            number2=request.number2,
            product=product
        )
    except Exception as e:
        # Log the error for debugging purposes (in a real app, use a proper logger)
        print(f"Error calculating product: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during calculation."
        )