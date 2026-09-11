from fastapi import APIRouter  # pyright: ignore[reportMissingImports, reportUnknownVariableType]

router = APIRouter(tags=["health"])  # pyright: ignore[reportUnknownVariableType]


@router.get("/health")  # pyright: ignore[reportUnknownMemberType, reportUntypedFunctionDecorator]
async def health() -> dict[str, str]:
    return {"status": "ok"}
