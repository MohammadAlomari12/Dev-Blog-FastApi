from fastapi import Request

from app.controllers.authors_controller import AuthorsController
from app.controllers.categories_controller import CategoriesController
from app.controllers.posts_controller import PostsController


def get_posts_controller(request: Request) -> PostsController:
    return request.app.state.posts_controller


def get_authors_controller(request: Request) -> AuthorsController:
    return request.app.state.authors_controller


def get_categories_controller(request: Request) -> CategoriesController:
    return request.app.state.categories_controller
