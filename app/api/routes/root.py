from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def welcome() -> dict[str, str]:
    return {"message": "hello world"}


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
