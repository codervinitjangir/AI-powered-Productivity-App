"""
Vision Router — Image-to-Tasks extraction endpoint
POST /api/vision/extract — Upload an image, get structured tasks back
"""

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from services import vision_service
from auth import get_current_user

router = APIRouter()

ALLOWED_MIME_TYPES = {
    "image/jpeg", "image/jpg", "image/png",
    "image/webp", "image/heic", "image/heif",
}
MAX_FILE_SIZE_MB = 10


@router.post("/extract")
async def extract_tasks_from_image(
    image: UploadFile = File(..., description="Image file (JPEG, PNG, WebP, HEIC)"),
    user_id: str = Depends(get_current_user),
):
    """
    Upload an image and extract all tasks/todos from it using Gemini 1.5 Flash Vision.

    Supported inputs:
    - Handwritten to-do lists
    - Whiteboard photos
    - Shopping bills / receipts
    - Meeting notes screenshots

    Returns structured tasks ready to add to the task list.
    """
    # Validate file type
    content_type = image.content_type or ""
    if content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported image type: {content_type}. Use JPEG, PNG, or WebP.",
        )

    # Read and validate file size
    image_bytes = await image.read()
    size_mb = len(image_bytes) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=f"Image too large ({size_mb:.1f} MB). Max size is {MAX_FILE_SIZE_MB} MB.",
        )

    if len(image_bytes) == 0:
        raise HTTPException(status_code=400, detail="Empty image file")

    # Extract tasks using Gemini Vision
    result = await vision_service.extract_tasks_from_image(image_bytes, content_type)

    if not result["success"]:
        raise HTTPException(
            status_code=500,
            detail=f"Vision extraction failed: {result.get('error', 'Unknown error')}",
        )

    return {
        "tasks": result["tasks"],
        "raw_text": result["raw_text"],
        "count": result["count"],
        "filename": image.filename,
        "success": True,
    }
