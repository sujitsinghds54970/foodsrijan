from datetime import datetime, timedelta
import jwt
from jwt import InvalidTokenError as JWTError
from passlib.context import CryptContext
from app.utils.auth_system import ACCESS_TOKEN_AUDIENCE, ALGORITHM, SECRET_KEY

ACCESS_TOKEN_EXPIRE_MINUTES = 60

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str):
    return pwd_context.hash(password)

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    token_type = to_encode.get("token_type") or to_encode.get("type")
    if token_type is None:
        to_encode["type"] = "access"
        token_type = "access"
    if token_type == "access":
        to_encode.setdefault("aud", ACCESS_TOKEN_AUDIENCE)
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)