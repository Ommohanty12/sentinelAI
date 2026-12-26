from pydantic import BaseModel, Field


class ApiResponse[T](BaseModel):
    """Standardized success response envelope for all /api/v1 endpoints."""

    success: bool = True
    message: str
    data: T | None = None


class ApiError(BaseModel):
    """Standardized error response envelope without internal traces or secrets."""

    success: bool = False
    message: str
    error_code: str


class PaginationMeta(BaseModel):
    """Standardized pagination metadata for list endpoints."""

    page: int = Field(..., ge=1)
    page_size: int = Field(..., ge=1, le=100)
    total_items: int = Field(..., ge=0)
    total_pages: int = Field(..., ge=0)
