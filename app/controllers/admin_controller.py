from app.controllers.accounts_controller import AccountsController
from app.services.admin_service import AdminService


class AdminController(AccountsController):
    def __init__(self, admin_service: AdminService) -> None:
        self.accounts_service = admin_service

