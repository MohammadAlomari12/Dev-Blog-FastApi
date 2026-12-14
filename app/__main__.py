import uvicorn

from app.config import Settings


def main() -> None:
    settings = Settings.from_environment()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
    )


if __name__ == "__main__":
    main()
