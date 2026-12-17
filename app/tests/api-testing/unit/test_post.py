from datetime import datetime

import pytest


def make_post_payload(**overrides):
    payload = {
        "title": "Test Post",
        "body": "This is a test body.",
        "category": "Test Category",
        "author_id": 1,
        "author_name": "Test Author",
        "cover_image": "test_cover.jpg",
    }
    payload.update(overrides)
    return payload


def test_create_post(client):
    payload = make_post_payload()
    response = client.post("/posts/", json=payload)

    assert response.status_code == 201
    data = response.json()
    assert data["id"] > 0
    assert data["title"] == payload["title"]
    assert data["body"] == payload["body"]
    assert data["category"] == payload["category"]
    assert data["author_id"] == payload["author_id"]
    assert data["authorName"] == payload["author_name"]
    assert data["cover_image"] == payload["cover_image"]
    assert datetime.fromisoformat(data["created_at"])


@pytest.mark.parametrize("field", ["title", "body", "category", "author_id"])
def test_create_post_withNo_required_field(client, field):
    payload = make_post_payload()
    payload.pop(field)

    response = client.post("/posts/", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == field


@pytest.mark.parametrize(
    "field,value",
    [
        ("title", ""),
        ("title", "ab"),
        ("title", "a" * 121),
        ("title", None),
        ("title", 123),
        ("body", ""),
        ("body", None),
        ("body", 123),
        ("category", ""),
        ("category", None),
        ("category", 123),
        ("author_id", 0),
        ("author_id", -1),
        ("author_id", None),
        ("author_id", "not-an-id"),
        ("author_name", 123),
        ("cover_image", 123),
    ],
)
def test_create_post_withInvalid_field(client, field, value):
    response = client.post("/posts/", json=make_post_payload(**{field: value}))

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == field


@pytest.mark.parametrize("title", ["abc", "a" * 120])
def test_create_post_withValid_title_length(client, title):
    response = client.post("/posts/", json=make_post_payload(title=title))

    assert response.status_code == 201
    assert response.json()["title"] == title


def test_create_post_withShort_body(client):
    response = client.post("/posts/", json=make_post_payload(body="T"))

    assert response.status_code == 201
    assert response.json()["body"] == "T"


def test_create_post_withUnknown_category(client):
    response = client.post("/posts/", json=make_post_payload(category="Unknown"))

    assert response.status_code == 422
    assert response.json()["detail"] == "Unknown category"


def test_create_post_withUnknown_author_id(client):
    response = client.post("/posts/", json=make_post_payload(author_id=999))

    assert response.status_code == 422
    assert response.json()["detail"] == "Unknown author ID"


def test_create_post_withMismatched_author_name(client):
    response = client.post("/posts/", json=make_post_payload(author_name="Someone Else"))

    assert response.status_code == 422
    assert response.json()["detail"] == "authorName does not match authorId"


@pytest.mark.parametrize("field", ["author_name", "cover_image"])
def test_create_post_withNo_optional_field(client, field):
    payload = make_post_payload()
    payload.pop(field)

    response = client.post("/posts/", json=payload)

    assert response.status_code == 201
    if field == "author_name":
        assert response.json()["authorName"] == "Test Author"
    else:
        assert response.json()["cover_image"] is None


@pytest.mark.parametrize("field", ["author_name", "cover_image"])
def test_create_post_withNull_optional_field(client, field):
    response = client.post("/posts/", json=make_post_payload(**{field: None}))

    assert response.status_code == 201
    if field == "author_name":
        assert response.json()["authorName"] == "Test Author"
    else:
        assert response.json()["cover_image"] is None


@pytest.mark.parametrize(
    "field,alias",
    [
        ("author_id", "authorId"),
        ("author_name", "authorName"),
        ("cover_image", "coverImage"),
    ],
)
def test_create_post_with_camel_case_alias(client, field, alias):
    payload = make_post_payload()
    payload[alias] = payload.pop(field)

    response = client.post("/posts/", json=payload)

    assert response.status_code == 201
    response_field = "authorName" if field == "author_name" else field
    assert response.json()[response_field] == payload[alias]


def test_get_all_posts(client):
    response = client.get("/posts/")

    assert response.status_code == 200
    data = response.json()
    assert data == {
        "posts": [],
        "total": 0,
        "page": 1,
        "page_size": 10,
        "total_pages": 0,
    }


def test_get_all_posts_returns_created_post(client):
    payload = make_post_payload()
    created = client.post("/posts/", json=payload)
    assert created.status_code == 201

    response = client.get("/posts/")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["posts"] == [created.json()]


def test_get_post_by_id(client):
    payload = make_post_payload()
    created = client.post("/posts/", json=payload)
    assert created.status_code == 201

    response = client.get(f"/posts/{created.json()['id']}")

    assert response.status_code == 200
    assert response.json() == created.json()


def test_get_post_by_id_withUnknown_id(client):
    response = client.get("/posts/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Post not found"


def test_get_post_by_id_withInvalid_id(client):
    response = client.get("/posts/not-an-id")

    assert response.status_code == 422


@pytest.mark.parametrize(
    "params,expected_count",
    [
        ({"q": "  TEST POST  "}, 1),
        ({"q": "test body"}, 1),
        ({"q": "not found"}, 0),
        ({"category": "Test Category"}, 1),
        ({"category": "Other Category"}, 0),
        ({"author_id": 1}, 1),
        ({"author_id": 999}, 0),
        ({"q": "test", "category": "Test Category", "author_id": 1}, 1),
        ({"q": "test", "author_id": 999}, 0),
    ],
)
def test_get_all_posts_with_filters(client, params, expected_count):
    created = client.post("/posts/", json=make_post_payload())
    assert created.status_code == 201

    response = client.get("/posts/", params=params)

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == expected_count
    assert data["posts"] == ([created.json()] if expected_count else [])


@pytest.mark.parametrize(
    "params",
    [
        {"q": ""},
        {"q": "   "},
        {"category": ""},
        {"category": "   "},
        {"author_id": 0},
        {"author_id": "invalid"},
        {"page": 0},
        {"limit": 0},
        {"limit": 101},
        {"page_size": 0},
        {"page_size": 101},
        {"limit": 1, "page_size": 1},
    ],
)
def test_get_all_posts_withInvalid_query(client, params):
    response = client.get("/posts/", params=params)

    assert response.status_code == 422


def test_get_all_posts_with_pagination(client):
    created = [
        client.post("/posts/", json=make_post_payload(title=f"Post {number}"))
        for number in range(3)
    ]
    assert all(response.status_code == 201 for response in created)

    first_page = client.get("/posts/", params={"page": 1, "limit": 2})
    response = client.get("/posts/", params={"page": 2, "limit": 2})

    assert first_page.status_code == 200
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert data["page"] == 2
    assert data["page_size"] == 2
    assert data["total_pages"] == 2
    posts = first_page.json()["posts"] + data["posts"]
    assert len(data["posts"]) == 1
    assert {post["id"] for post in posts} == {
        response.json()["id"] for response in created
    }


def test_get_all_posts_with_page_beyond_last_page(client):
    created = client.post("/posts/", json=make_post_payload())
    assert created.status_code == 201

    response = client.get("/posts/", params={"page": 2, "limit": 1})

    assert response.status_code == 200
    assert response.json()["posts"] == []
    assert response.json()["total"] == 1
    assert response.json()["total_pages"] == 1


def test_get_all_posts_with_page_size_alias(client):
    response = client.get("/posts/", params={"page_size": 3})

    assert response.status_code == 200
    assert response.json()["page_size"] == 3
