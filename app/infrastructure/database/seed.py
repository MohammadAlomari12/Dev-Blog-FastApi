
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.core.enums import UserRole, AccountStatus
from app.core.security import hash_password
from app.infrastructure.database.models import Author, Category, Post
from app.infrastructure.database.session import SessionLocal


DATA_FILE = Path(__file__).resolve().parents[3] / "data.json"


def _load_data() -> dict[str, Any]:
    with DATA_FILE.open(encoding="utf-8") as source:
        return json.load(source)


def seed_database() -> None:
    data = _load_data()

    with SessionLocal() as session:

        # -------------------------
        # Categories
        # -------------------------

        existing_categories = {
            category.name: category
            for category in session.scalars(select(Category)).all()
        }

        for name in data["Category"][0]:
            if name not in existing_categories:
                category = Category(name=name)
                session.add(category)
                existing_categories[name] = category

        # -------------------------
        # Authors
        # -------------------------

        existing_authors = {
            author.name: author
            for author in session.scalars(select(Author)).all()
        }

        authors_by_source_id: dict[int, Author] = {}

        for author_data in data["Author"]:

            author = existing_authors.get(author_data["name"])

            if author is None:
                author = Author(
                    name=author_data["name"],
                    role=UserRole.AUTHOR,
                    category=None,
                    username=author_data["name"].lower().replace(" ", "."),
                    password_hash=hash_password("ChangeMe123!"),
                    status=AccountStatus.APPROVED,
                )

                session.add(author)
                existing_authors[author.name] = author

            authors_by_source_id[author_data["id"]] = author

        # -------------------------
        # Posts
        # -------------------------

        session.flush()

        existing_post_titles = set(
            session.scalars(select(Post.title)).all()
        )

        for post_data in data["posts"]:

            if post_data["title"] in existing_post_titles:
                continue

            post = Post(
                title=post_data["title"],
                body=post_data["body"],
                author=authors_by_source_id[post_data["authorId"]],
                cover_image=post_data.get("coverImage"),
                created_at=datetime.fromisoformat(
                    post_data["createdAt"].replace("Z", "+00:00")
                ),
                categories=[
                    existing_categories[post_data["category"]]
                ],
            )

            session.add(post)
            existing_post_titles.add(post_data["title"])

        session.commit()


if __name__ == "__main__":
    seed_database()
