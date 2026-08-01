from pydantic import BaseModel


class LoginRequest(BaseModel):
    store_code: str
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    user: "UserResponse"


class RefreshRequest(BaseModel):
    refresh_token: str


class AccessTokenResponse(BaseModel):
    access_token: str


class StoreResponse(BaseModel):
    id: int
    store_code: str
    store_name: str

    model_config = {"from_attributes": True}


class UserResponse(BaseModel):
    id: int
    username: str
    name: str
    role: str
    store: StoreResponse

    model_config = {"from_attributes": True}
