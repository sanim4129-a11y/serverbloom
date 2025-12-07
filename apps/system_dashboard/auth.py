from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer
from jose import jwt
import requests

AUTH0_DOMAIN = "https://dev-hof35z845ungr3c1.us.auth0.com"
API_AUDIENCE = "https://sharepilot.ng"
ALGORITHMS = ["RS256"]

security = HTTPBearer()

def get_jwks():
    url = f"https://{AUTH0_DOMAIN}/.well-known/jwks.json"
    return requests.get(url).json()

def verify_token(token: str = Depends(security)):
    token = token.credentials

    jwks = get_jwks()
    unverified_header = jwt.get_unverified_header(token)
    kid = unverified_header["kid"]

    key = next(k for k in jwks["keys"] if k["kid"] == kid)

    try:
        payload = jwt.decode(
            token,
            key,
            algorithms=ALGORITHMS,
            audience=API_AUDIENCE,
            issuer=f"https://{AUTH0_DOMAIN}/"
        )
        return payload
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")

def require_role(role: str):
    def checker(user=Depends(verify_token)):
        roles = user.get("https://sharepilot.ng/roles", [])
        if role not in roles:
            raise HTTPException(status_code=403, detail="Forbidden")
        return user
    return checker

