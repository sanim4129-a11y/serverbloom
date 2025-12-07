from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer
from jose import jwt, JWTError
import httpx
import redis.asyncio as redis
from pydantic import BaseModel
import os
import json
from typing import List, Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)

class UserProfile(BaseModel):
    sub: str
    email: str
    email_verified: bool = False
    name: str = ""
    given_name: str = ""
    family_name: str = ""
    picture: str = ""
    locale: str = ""
    nickname: str = ""
    updated_at: Optional[str] = None
    roles: List[str] = []
    permissions: List[str] = []
    user_id: str = ""

class AuthService:
    def __init__(self):
        self.domain = os.getenv("AUTH0_DOMAIN")
        self.audience = os.getenv("AUTH0_AUDIENCE")
        self.issuer = f"https://{self.domain}/"
        self.redis_client = None
        self.jwks_cache_key = f"jwks_{self.domain}"
        self.userinfo_cache_prefix = "userinfo_"
        
        if not self.domain or not self.audience:
            raise ValueError("AUTH0_DOMAIN and AUTH0_AUDIENCE environment variables are required")

    async def get_redis(self) -> redis.Redis:
        if not self.redis_client:
            redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
            self.redis_client = redis.from_url(
                redis_url, 
                encoding="utf-8", 
                decode_responses=True,
                max_connections=10
            )
        return self.redis_client

    async def get_jwks(self) -> Dict[str, Any]:
        redis_client = await self.get_redis()
        
        cached_jwks = await redis_client.get(self.jwks_cache_key)
        if cached_jwks:
            return json.loads(cached_jwks)
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                resp = await client.get(f"https://{self.domain}/.well-known/jwks.json")
                resp.raise_for_status()
                jwks = resp.json()
                await redis_client.setex(self.jwks_cache_key, 3600, json.dumps(jwks))
                return jwks
            except httpx.HTTPError as e:
                logger.error(f"Failed to fetch JWKS: {e}")
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Authentication service unavailable"
                )

    async def verify_access_token(self, token: str) -> Dict[str, Any]:
        jwks = await self.get_jwks()
        
        try:
            unverified_header = jwt.get_unverified_header(token)
            kid = unverified_header.get("kid")
            
            if not kid:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token header missing key ID"
                )
            
            signing_key = None
            for key in jwks["keys"]:
                if key["kid"] == kid:
                    signing_key = key
                    break
            
            if not signing_key:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="No matching verification key found"
                )
            
            payload = jwt.decode(
                token,
                signing_key,
                algorithms=["RS256"],
                audience=self.audience,
                issuer=self.issuer,
                options={"verify_exp": True, "verify_aud": True, "verify_iss": True}
            )
            
            return payload
            
        except JWTError as e:
            logger.error(f"JWT validation failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Token validation failed: {str(e)}"
            )

    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        redis_client = await self.get_redis()
        user_cache_key = f"{self.userinfo_cache_prefix}{access_token[-20:]}"
        
        cached_userinfo = await redis_client.get(user_cache_key)
        if cached_userinfo:
            return json.loads(cached_userinfo)
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                headers = {
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json"
                }
                
                resp = await client.get(
                    f"https://{self.domain}/userinfo",
                    headers=headers
                )
                
                if resp.status_code != 200:
                    logger.error(f"UserInfo endpoint returned {resp.status_code}")
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Failed to retrieve user information"
                    )
                
                userinfo = resp.json()
                await redis_client.setex(user_cache_key, 300, json.dumps(userinfo))
                
                logger.info(f"UserInfo response keys: {list(userinfo.keys())}")
                return userinfo
                
            except httpx.HTTPError as e:
                logger.error(f"Failed to fetch user info: {e}")
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="User information service unavailable"
                )

    def _extract_name(self, userinfo: Dict[str, Any]) -> str:
        name = userinfo.get('name')
        if name:
            return name
        
        given_name = userinfo.get('given_name', '')
        family_name = userinfo.get('family_name', '')
        if given_name or family_name:
            return f"{given_name} {family_name}".strip()
        
        nickname = userinfo.get('nickname')
        if nickname:
            return nickname
        
        username = userinfo.get('username')
        if username:
            return username
        
        email = userinfo.get('email', '')
        if email and '@' in email:
            return email.split('@')[0]
        
        return ""

    async def verify_token(self, token: str) -> UserProfile:
        try:
            token_payload = await self.verify_access_token(token)
            userinfo = await self.get_user_info(token)
            
            namespace = "https://sharepilot.ng/"
            custom_roles = token_payload.get(f"{namespace}roles", [])
            custom_permissions = token_payload.get(f"{namespace}permissions", [])
            
            if not custom_roles:
                custom_roles = userinfo.get(f"{namespace}roles", [])
            if not custom_permissions:
                custom_permissions = userinfo.get(f"{namespace}permissions", [])
            
            name = self._extract_name(userinfo)
            
            user_profile = UserProfile(
                sub=userinfo["sub"],
                email=userinfo.get("email", ""),
                email_verified=userinfo.get("email_verified", False),
                name=name,
                given_name=userinfo.get("given_name", ""),
                family_name=userinfo.get("family_name", ""),
                picture=userinfo.get("picture", ""),
                locale=userinfo.get("locale", ""),
                nickname=userinfo.get("nickname", ""),
                updated_at=userinfo.get("updated_at", ""),
                roles=custom_roles,
                permissions=custom_permissions,
                user_id=userinfo["sub"]
            )
            
            logger.info(f"User profile created: {user_profile.email}, name: '{user_profile.name}'")
            return user_profile
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Unexpected error during authentication: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Authentication process failed"
            )

# Global instances
security = HTTPBearer()
auth_service = AuthService()

async def get_current_user(credentials: str = Depends(security)) -> UserProfile:
    try:
        user_profile = await auth_service.verify_token(credentials.credentials)
        logger.info(f"Final user profile - Name: '{user_profile.name}', Email: {user_profile.email}")
        return user_profile
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in get_current_user: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed"
        )

def require_role(required_role: str):
    async def role_checker(user: UserProfile = Depends(get_current_user)):
        if required_role not in user.roles:
            logger.warning(f"User {user.email} missing required role: {required_role}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {required_role}"
            )
        return user
    return role_checker

def require_permission(required_permission: str):
    async def permission_checker(user: UserProfile = Depends(get_current_user)):
        if required_permission not in user.permissions:
            logger.warning(f"User {user.email} missing required permission: {required_permission}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires permission: {required_permission}"
            )
        return user
    return permission_checker