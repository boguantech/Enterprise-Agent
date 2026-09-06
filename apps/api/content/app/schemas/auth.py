from pydantic import BaseModel, EmailStr


class SetupStatusResponse(BaseModel):
    needs_setup: bool


class SetupRequest(BaseModel):
    email: EmailStr
    password: str
    password_confirm: str


class SignInRequest(BaseModel):
    email: EmailStr
    password: str


class MeResponse(BaseModel):
    id: str | None
    email: str | None
    is_active: bool
    content_role: str | None = None
    content_enabled: bool = False
    # Deprecated compatibility projection for old clients. New authorization
    # and UI decisions use content_role/content_enabled.
    is_admin: bool = False
    is_global_admin: bool = False
    workspace_id: str | None = None
    dam_actor_id: str | None = None
    dam_binding_enabled: bool = False
    access_token: str | None = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str
    password_confirm: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class MessageResponse(BaseModel):
    message: str


