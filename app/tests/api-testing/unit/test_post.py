def test_create_post(client):
    payload = {
        "title": "Test Post",
        "body": "This is a test body.",
        "category": "Test Category",
        "content": "This is a test post.",
        "author_id": 1,
        "author_name": "Test Author",
        "cover_image": "test_cover.jpg"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["id"] is not None
    assert data["title"] == "Test Post"
    assert data["category"] == "Test Category"
    assert data["body"] == "This is a test body."
    assert data["authorName"] == "Test Author"
    assert data["cover_image"] == "test_cover.jpg"
    assert data["author_id"] == 1

def test_create_post_withNo_title(client):
    payload = {
        "body": "This is a test body.",
        "category": "Test Category",
        "content": "This is a test post.",
        "author_id": 1,
        "author_name": "Test Author",
        "cover_image": "test_cover.jpg"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 422
def test_create_post_withShort_title(client):
    payload = {
        "title": "T",
        "body": "This is a test body.",
        "category": "Test Category",
        "content": "This is a test post.",
        "author_id": 1,
        "author_name": "Test Author",
        "cover_image": "test_cover.jpg"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 422
def test_create_post_withLong_title(client):
    payload = {
        "title": "T" * 256,
        "body": "This is a test body.",
        "category": "Test Category",
        "author_id": 1,
        "author_name": "Test Author",
        "cover_image": "test_cover.jpg"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 422
def test_create_post_withNo_body(client):
    payload = {
        "title": "Test Post",
        "body": "",
        "category": "Test Category",
        "author_id": 1,
        "author_name": "Test Author",
        "cover_image": "test_cover.jpg"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 422

def test_create_post_withNo_catagorey(client):
    payload = {
        "title": "Test Post",
        "body": "This is a test body.",
        "author_id": 1,
        "author_name": "Test Author",
        "cover_image": "test_cover.jpg"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 422
def test_create_post_withShort_body(client):
    payload = {
        "title": "Test Post",
        "body": "T",
        "category": "Test Category",
        "author_id": 1,
        "author_name": "Test Author",
        "cover_image": "test_cover.jpg"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 201

def test_create_post_withNo_author_id(client):
    payload = {
        "title": "Test Post",
        "body": "This is a test body.",
        "category": "Test Category",
        "author_name": "Test Author",
        "cover_image": "test_cover.jpg"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 422
def test_create_post_withNo_author_name(client):
    payload = {
        "title": "Test Post",
        "body": "This is a test body.",
        "category": "Test Category",
        "author_id": 1,
        "cover_image": "test_cover.jpg"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 201
def test_create_post_with_author_name_alias(client):
    payload = {
        "title": "Test Post",
        "body": "This is a test body.",
        "category": "Test Category",
        "author_id": 1,
        "author_name": "Test Author",
        "cover_image": "test_cover.jpg"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 201

def test_create_post_with_camel_case_author_name_alias(client):
    payload = {
        "title": "Test Post",
        "body": "This is a test body.",
        "category": "Test Category",
        "author_id": 1,
        "authorName": "Test Author",
        "cover_image": "test_cover.jpg"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 201
    
def test_create_post_withNo_cover_image(client):
    payload = {
        "title": "Test Post",
        "body": "This is a test body.",
        "category": "Test Category",
        "author_id": 1,
        "author_name": "Test Author"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 201
def test_create_post_withCoverImage_different(client):
    payload = {
        "title": "Test Post",
        "body": "This is a test body.",
        "category": "Test Category",
        "author_id": 1,
        "author_name": "Test Author",
        "coverImage": "different_cover.jpg"
    }
    response = client.post("/posts/", json=payload)
    assert response.status_code == 201
def test_get_all_posts(client):
    response = client.get("/posts/")

    assert response.status_code == 200

    data = response.json()

    assert isinstance(data["posts"], list)
    for post in data["posts"]:
        assert "id" in post
        assert "title" in post
        assert "category" in post
        assert "body" in post
        assert "authorName" in post
        assert "cover_image" in post
        assert "author_id" in post

def test_get_all_posts_returns_created_post(client):
    payload = {
        "title": "Test Post",
        "body": "Test Body",
        "category": "Test Category",
        "author_id": 1,
        "author_name": "Test Author",
        "cover_image": "test.jpg",
    }

    client.post("/posts/", json=payload)

    response = client.get("/posts/")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] >= 1
    assert any(post["title"] == payload["title"] for post in data["posts"])
    assert any(post["author_id"] == payload["author_id"] for post in data["posts"])

def test_get_post_by_id(client):
    payload = {
        "title": "Test Post",
        "body": "Test Body",
        "category": "Test Category",
        "author_id": 1,
        "author_name": "Test Author",
        "cover_image": "test.jpg",
    }

    post_response = client.post("/posts/", json=payload)
    post_id = post_response.json()["id"]

    response = client.get(f"/posts/{post_id}")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == post_id
    assert data["title"] == payload["title"]
    assert data["author_id"] == payload["author_id"]