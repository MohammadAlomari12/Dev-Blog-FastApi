import asyncio
import json
import os
import shutil
import stat
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

from app.config import Settings
from app.data.content_repository import ContentRepository
from app.data.json_file import JsonFile
from app.exceptions import DataStoreError
from app.main import create_app
from app.schemas import PostCreate
from app.services.posts_service import PostsService
from starlette.types import ASGIApp, Message, Scope

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def request_app(
    application: ASGIApp,
    method: str,
    path: str,
    *,
    params: dict[str, object] | None = None,
    body: dict[str, object] | None = None,
) -> tuple[int, str]:
    request_body = json.dumps(body).encode("utf-8") if body is not None else b""
    query = urlencode(params or {}).encode("ascii")
    response_messages: list[Message] = []
    body_received = False

    async def receive() -> Message:
        nonlocal body_received
        if body_received:
            return {"type": "http.disconnect"}
        body_received = True
        return {
            "type": "http.request",
            "body": request_body,
            "more_body": False,
        }

    async def send(message: Message) -> None:
        response_messages.append(message)

    scope: Scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": query,
        "root_path": "",
        "headers": [(b"content-type", b"application/json")],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }

    async def run() -> None:
        await application(scope, receive, send)

    asyncio.run(run())
    status = next(
        message["status"]
        for message in response_messages
        if message["type"] == "http.response.start"
    )
    response_body = b"".join(
        message.get("body", b"")
        for message in response_messages
        if message["type"] == "http.response.body"
    )
    return int(status), response_body.decode("utf-8")


class JsonFileTests(unittest.TestCase):
    def test_update_persists_valid_json(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "content.json"
            path.write_text('{"items": []}', encoding="utf-8")
            store = JsonFile(path)

            result = store.update(
                lambda document: (
                    {**document, "items": [1]},
                    "saved",
                )
            )

            self.assertEqual(result, "saved")
            self.assertEqual(
                json.loads(path.read_text(encoding="utf-8")),
                {"items": [1]},
            )

    def test_update_preserves_existing_file_permissions(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "content.json"
            path.write_text('{"items": []}', encoding="utf-8")
            path.chmod(0o640)

            JsonFile(path).update(
                lambda document: ({**document, "items": [1]}, None)
            )

            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o640)

    def test_missing_and_invalid_files_raise_storage_errors(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "content.json"
            store = JsonFile(path)
            with self.assertRaises(DataStoreError):
                store.read()

            path.write_text("{", encoding="utf-8")
            with self.assertRaises(DataStoreError):
                store.read()

    def test_paged_read_streams_records_across_buffer_chunks(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "content.json"
            document = {
                "posts": [
                    {
                        "id": post_id,
                        "title": f"Post {post_id}",
                        "body": "x" * 100_000,
                        "category": "Testing",
                        "authorId": 1,
                        "createdAt": "2026-01-01T00:00:00Z",
                    }
                    for post_id in range(1, 4)
                ],
                "Category": [["Testing"]],
                "Author": [{"id": 1, "name": "Author", "role": "Writer"}],
            }
            path.write_text(json.dumps(document), encoding="utf-8")
            repository = ContentRepository(JsonFile(path))

            with patch.object(
                JsonFile,
                "_read_unlocked",
                side_effect=AssertionError(
                    "Pagination must use the streaming reader."
                ),
            ):
                authors, posts, total = repository.get_posts_page(
                    offset=1,
                    limit=1,
                )

            self.assertEqual(len(authors), 1)
            self.assertEqual([post.id for post in posts], [2])
            self.assertEqual(total, 3)


class SettingsTests(unittest.TestCase):
    def test_environment_values_are_centralized_and_validated(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            data_file = Path(temporary_directory) / "content.json"
            environment = {
                "APP_DATA_FILE": str(data_file),
                "APP_HOST": "0.0.0.0",
                "APP_PORT": "8123",
            }
            with patch.dict(os.environ, environment, clear=True):
                settings = Settings.from_environment()

            self.assertEqual(settings.data_file, data_file.resolve())
            self.assertEqual(settings.host, "0.0.0.0")
            self.assertEqual(settings.port, 8123)

            with patch.dict(os.environ, {"APP_PORT": "70000"}, clear=True):
                with self.assertRaises(ValueError):
                    Settings.from_environment()


class BackendApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.data_file = Path(self.temporary_directory.name) / "data.json"
        shutil.copyfile(PROJECT_ROOT / "data.json", self.data_file)
        original_data = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.original_post_count = len(original_data["posts"])
        self.original_post_ids = [post["id"] for post in original_data["posts"]]
        self.next_post_id = max(
            (post["id"] for post in original_data["posts"]),
            default=0,
        ) + 1
        self.application = create_app(Settings(data_file=self.data_file))

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_existing_routes_and_query_behavior(self) -> None:
        status, response_body = request_app(self.application, "GET", "/")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(response_body), {"message": "hello world"})

        status, response_body = request_app(
            self.application,
            "GET",
            "/posts",
            params={"page": 2},
        )
        self.assertEqual(status, 200)
        posts_response = json.loads(response_body)
        self.assertEqual(
            len(posts_response["posts"]),
            min(10, max(self.original_post_count - 10, 0)),
        )
        self.assertEqual(posts_response["total"], self.original_post_count)
        self.assertEqual(posts_response["page"], 2)
        self.assertEqual(posts_response["page_size"], 10)
        self.assertEqual(
            [post["id"] for post in posts_response["posts"]],
            self.original_post_ids[10:20],
        )

        status, response_body = request_app(self.application, "GET", "/posts/1")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(response_body)["id"], 1)
        self.assertEqual(request_app(self.application, "GET", "/posts/999")[0], 404)

        authors_body = request_app(self.application, "GET", "/authors")[1]
        self.assertEqual(len(json.loads(authors_body)), 4)
        self.assertEqual(
            json.loads(request_app(self.application, "GET", "/categories")[1]),
            ["CSS", "React", "Testing", "TypeScript", "Performance", "Career"],
        )

    def test_pagination_parameters_and_metadata(self) -> None:
        status, response_body = request_app(
            self.application,
            "GET",
            "/posts",
            params={"page": 2, "limit": 3},
        )
        self.assertEqual(status, 200)
        response = json.loads(response_body)
        self.assertEqual(
            [post["id"] for post in response["posts"]],
            self.original_post_ids[3:6],
        )
        self.assertEqual(response["total"], self.original_post_count)
        self.assertEqual(response["page"], 2)
        self.assertEqual(response["page_size"], 3)
        self.assertEqual(
            response["total_pages"],
            (self.original_post_count + 2) // 3,
        )

        alias_status, alias_body = request_app(
            self.application,
            "GET",
            "/posts",
            params={"page_size": 4},
        )
        self.assertEqual(alias_status, 200)
        self.assertEqual(len(json.loads(alias_body)["posts"]), 4)

        empty_page_status, empty_page_body = request_app(
            self.application,
            "GET",
            "/posts",
            params={"page": 100, "limit": 3},
        )
        self.assertEqual(empty_page_status, 200)
        self.assertEqual(json.loads(empty_page_body)["posts"], [])

    def test_invalid_pagination_parameters_return_422(self) -> None:
        invalid_parameters = (
            {"page": 0},
            {"limit": 0},
            {"limit": 101},
            {"page_size": 0},
            {"page_size": 101},
            {"limit": 5, "page_size": 5},
        )
        for parameters in invalid_parameters:
            with self.subTest(parameters=parameters):
                status, _ = request_app(
                    self.application,
                    "GET",
                    "/posts",
                    params=parameters,
                )
                self.assertEqual(status, 422)

    def test_post_categories_follow_the_json_catalog(self) -> None:
        data_file = self.data_file.parent / "custom-categories.json"
        document = json.loads(self.data_file.read_text(encoding="utf-8"))
        document["Category"] = [["Accessibility"]]
        document["posts"] = []
        data_file.write_text(json.dumps(document), encoding="utf-8")
        application = create_app(Settings(data_file=data_file))

        categories_status, categories_body = request_app(
            application,
            "GET",
            "/categories",
        )
        self.assertEqual(categories_status, 200)
        self.assertEqual(json.loads(categories_body), ["Accessibility"])
        empty_page_status, empty_page_body = request_app(
            application,
            "GET",
            "/posts",
        )
        self.assertEqual(empty_page_status, 200)
        self.assertEqual(
            json.loads(empty_page_body),
            {
                "posts": [],
                "total": 0,
                "page": 1,
                "page_size": 10,
                "total_pages": 0,
            },
        )

        valid_status, _ = request_app(
            application,
            "POST",
            "/posts",
            body={
                "title": "Accessible post",
                "body": "This category comes from the JSON catalog.",
                "category": "Accessibility",
                "authorId": 1,
            },
        )
        self.assertEqual(valid_status, 201)

        invalid_status, invalid_body = request_app(
            application,
            "POST",
            "/posts",
            body={
                "title": "Unsupported post",
                "body": "This category is not in the JSON catalog.",
                "category": "CSS",
                "authorId": 1,
            },
        )
        self.assertEqual(invalid_status, 422)
        self.assertEqual(json.loads(invalid_body)["detail"], "Unknown category")

    def test_post_creation_validates_and_persists(self) -> None:
        status, response_body = request_app(
            self.application,
            "POST",
            "/posts",
            body={
                "title": "New test post",
                "body": "Created through the API test.",
                "category": "Testing",
                "authorId": 1,
                "coverImage": None,
            },
        )
        self.assertEqual(status, 201)
        response = json.loads(response_body)
        self.assertEqual(response["id"], self.next_post_id)
        self.assertEqual(response["authorName"], "Emily Johnson")

        stored_data = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual(stored_data["posts"][-1]["id"], self.next_post_id)
        self.assertIn("createdAt", stored_data["posts"][-1])

        mismatched_author_status, _ = request_app(
            self.application,
            "POST",
            "/posts",
            body={
                "title": "New test post",
                "body": "Created through the API test.",
                "category": "Testing",
                "authorId": 1,
                "authorName": "Not Emily Johnson",
            },
        )
        self.assertEqual(mismatched_author_status, 422)

        unknown_author_status, _ = request_app(
            self.application,
            "POST",
            "/posts",
            body={
                "title": "New test post",
                "body": "Created through the API test.",
                "category": "Testing",
                "authorId": 99,
            },
        )
        self.assertEqual(unknown_author_status, 422)

        invalid_input_status, _ = request_app(
            self.application,
            "POST",
            "/posts",
            body={
                "title": "x",
                "body": "",
                "category": "Unknown",
                "authorId": 1,
            },
        )
        self.assertEqual(invalid_input_status, 422)

    def test_concurrent_post_creations_keep_unique_ids(self) -> None:
        repository = ContentRepository(JsonFile(self.data_file))
        service = PostsService(repository)
        post = PostCreate(
            title="Concurrent test post",
            body="Created by a concurrent write test.",
            category="Testing",
            author_id=1,
        )

        with ThreadPoolExecutor(max_workers=8) as executor:
            created_ids = list(
                executor.map(lambda _: service.create_post(post).id, range(16))
            )

        self.assertEqual(len(created_ids), len(set(created_ids)))
        stored_data = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual(
            len(stored_data["posts"]),
            self.original_post_count + 16,
        )

    def test_storage_errors_are_hidden_from_clients(self) -> None:
        missing_file_app = create_app(
            Settings(data_file=self.data_file.parent / "missing.json")
        )
        status, response_body = request_app(missing_file_app, "GET", "/authors")
        self.assertEqual(status, 500)
        self.assertEqual(
            json.loads(response_body),
            {"detail": "Data store unavailable"},
        )
        self.assertNotIn(str(self.data_file.parent), response_body)
        missing_posts_status, missing_posts_body = request_app(
            missing_file_app,
            "GET",
            "/posts",
        )
        self.assertEqual(missing_posts_status, 500)
        self.assertEqual(
            json.loads(missing_posts_body),
            {"detail": "Data store unavailable"},
        )

        invalid_data_file = self.data_file.parent / "invalid.json"
        invalid_data_file.write_text('{"Author": []}', encoding="utf-8")
        invalid_data_app = create_app(Settings(data_file=invalid_data_file))
        invalid_status, invalid_body = request_app(
            invalid_data_app,
            "GET",
            "/authors",
        )
        self.assertEqual(invalid_status, 500)
        self.assertEqual(
            json.loads(invalid_body),
            {"detail": "Data store unavailable"},
        )
        invalid_json_file = self.data_file.parent / "invalid-json.json"
        invalid_json_file.write_text(
            '{"posts": [], "Author": [], "Category": [["Testing"]],}',
            encoding="utf-8",
        )
        invalid_json_app = create_app(Settings(data_file=invalid_json_file))
        invalid_json_status, invalid_json_body = request_app(
            invalid_json_app,
            "GET",
            "/posts",
        )
        self.assertEqual(invalid_json_status, 500)
        self.assertEqual(
            json.loads(invalid_json_body),
            {"detail": "Data store unavailable"},
        )


class PostFilterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        path = Path(self.temporary_directory.name) / "data.json"
        self.data_file = path
        document = {
            "posts": [
                {
                    "id": 1, "title": "React intro", "body": "Basics",
                    "category": "React", "authorId": 1,
                },
                {
                    "id": 2, "title": "Other title", "body": "REACT in the body",
                    "category": "React", "authorId": 2,
                },
                {
                    "id": 3, "title": "React tests", "body": "Testing",
                    "category": "Testing", "authorId": 2,
                },
                {
                    "id": 4, "title": "React advanced", "body": "More",
                    "category": "React", "authorId": 2,
                },
                {
                    "id": 5, "title": "Final topic", "body": "react details",
                    "category": "React", "authorId": 2,
                },
                {
                    "id": 6, "title": "Straße", "body": "No match",
                    "category": "Testing", "authorId": 1,
                },
            ],
            "Author": [
                {"id": 1, "name": "First", "role": "Writer"},
                {"id": 2, "name": "Second", "role": "Writer"},
            ],
            "Category": [["React", "Testing"]],
        }
        for post in document["posts"]:
            post["createdAt"] = "2026-01-01T00:00:00Z"
        path.write_text(json.dumps(document), encoding="utf-8")
        self.application = create_app(Settings(data_file=path))

    def test_individual_filters(self) -> None:
        cases = (
            ({"q": " ReAcT "}, [1, 2, 3, 4, 5]),
            ({"q": "body"}, [2]),
            ({"q": "STRASSE"}, [6]),
            ({"category": "Testing"}, [3, 6]),
            ({"author_id": 1}, [1, 6]),
        )
        for params, expected in cases:
            with self.subTest(params=params):
                status, body = request_app(
                    self.application, "GET", "/posts", params=params
                )
                self.assertEqual(status, 200)
                result = json.loads(body)
                self.assertEqual([post["id"] for post in result["posts"]], expected)
                self.assertEqual(result["total"], len(expected))

    def test_combined_filters_precede_pagination(self) -> None:
        params = {
            "q": "react",
            "category": "React",
            "author_id": 2,
            "page": 2,
            "limit": 2,
        }
        with patch.object(
            JsonFile,
            "_read_unlocked",
            side_effect=AssertionError("Filtering must stream the posts."),
        ):
            status, body = request_app(
                self.application, "GET", "/posts", params=params
            )
        self.assertEqual(status, 200)
        result = json.loads(body)
        self.assertEqual([post["id"] for post in result["posts"]], [5])
        self.assertEqual(result["total"], 3)
        self.assertEqual(result["page"], 2)
        self.assertEqual(result["page_size"], 2)
        self.assertEqual(result["total_pages"], 2)

    def test_unknown_filters_return_empty_page(self) -> None:
        for params in (
            {"category": "Unknown"},
            {"category": "react"},
            {"author_id": 999},
            {"q": "absent"},
        ):
            with self.subTest(params=params):
                status, body = request_app(
                    self.application, "GET", "/posts", params=params
                )
                self.assertEqual(status, 200)
                result = json.loads(body)
                self.assertEqual(result["posts"], [])
                self.assertEqual(result["total"], 0)
                self.assertEqual(result["total_pages"], 0)

    def test_unknown_author_returns_empty_even_for_orphaned_posts(self) -> None:
        document = json.loads(self.data_file.read_text(encoding="utf-8"))
        document["posts"][0]["authorId"] = 999
        self.data_file.write_text(json.dumps(document), encoding="utf-8")
        status, body = request_app(
            self.application, "GET", "/posts", params={"author_id": 999}
        )
        self.assertEqual(status, 200)
        result = json.loads(body)
        self.assertEqual(result["posts"], [])
        self.assertEqual(result["total"], 0)

    def test_filtered_out_invalid_post_still_reports_storage_error(self) -> None:
        document = json.loads(self.data_file.read_text(encoding="utf-8"))
        document["posts"][-1]["title"] = ""
        self.data_file.write_text(json.dumps(document), encoding="utf-8")
        status, body = request_app(
            self.application, "GET", "/posts", params={"category": "React"}
        )
        self.assertEqual(status, 500)
        self.assertEqual(json.loads(body), {"detail": "Data store unavailable"})

    def test_invalid_filters_return_422(self) -> None:
        for params in (
            {"q": ""},
            {"q": " \t "},
            {"category": ""},
            {"category": "   "},
            {"author_id": 0},
            {"author_id": -1},
            {"author_id": "not-an-id"},
        ):
            with self.subTest(params=params):
                status, _ = request_app(
                    self.application, "GET", "/posts", params=params
                )
                self.assertEqual(status, 422)


if __name__ == "__main__":
    unittest.main()
