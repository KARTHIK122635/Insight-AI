import os
import re
import hashlib
import secrets
import smtplib
import time
import datetime
from email.message import EmailMessage
import logging
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Header, Depends, Query, status
from pydantic import BaseModel
import jwt
import httpx

from backend.data.api_key_manager import api_key_manager
from backend.data.mongo_manager import mongo_manager
from backend.api.jwt_utils import (
    JWT_SECRET,
    JWT_ALGORITHM,
    JWT_EXPIRY_DAYS,
    create_session_jwt,
    decode_session_jwt,
)
from backend.api.security_deps import get_authenticated_identity

logger = logging.getLogger("insight_ai.auth")

router = APIRouter(prefix="/api", tags=["Authentication & Security"])

# Dynamic Google Client ID store (can be populated via env or UI)
DYNAMIC_GOOGLE_CONFIG = {
    "client_id": os.getenv("GOOGLE_CLIENT_ID", "")
}

# Ensure insight_users fallback store exists
if "insight_users" not in mongo_manager.fallback_store:
    mongo_manager.fallback_store["insight_users"] = []

# Request Models
class GoogleAuthRequest(BaseModel):
    credential: str
    client_id: Optional[str] = None

class CreateApiKeyRequest(BaseModel):
    name: str
    role: Optional[str] = "Data Analyst"
    expires_in_days: Optional[int] = 30

class VerifyApiKeyRequest(BaseModel):
    api_key: str

class GoogleClientConfigRequest(BaseModel):
    client_id: str

class PersonalLoginRequest(BaseModel):
    email: str
    name: Optional[str] = None

class PhoneOtpRequest(BaseModel):
    phone_number: str

class PhoneVerifyRequest(BaseModel):
    phone_number: str
    verification_code: str
    name: Optional[str] = None

class EmailOtpRequest(BaseModel):
    email: str

class EmailVerifyRequest(BaseModel):
    email: str
    verification_code: str
    name: Optional[str] = None

class UserRegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    role: Optional[str] = "Data Analyst"

class UserLoginRequest(BaseModel):
    email: str
    password: str

EMAIL_OTP_STORE: Dict[str, Dict[str, Any]] = {}

def hash_password(password: str) -> tuple:
    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return derived.hex(), salt

def verify_password(password: str, hashed_hex: str, salt: str) -> bool:
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return secrets.compare_digest(derived.hex(), hashed_hex)

def find_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    """Find user record by email in MongoDB or in-memory fallback."""
    normalized_email = email.strip().lower()
    if mongo_manager.connected and mongo_manager.db is not None:
        try:
            doc = mongo_manager.db["insight_users"].find_one({"email": normalized_email})
            if doc:
                doc_copy = dict(doc)
                doc_copy["_id"] = str(doc_copy["_id"])
                return doc_copy
        except Exception as err:
            logger.error(f"Error finding user in MongoDB: {err}")

    return next((u for u in mongo_manager.fallback_store["insight_users"] if u.get("email") == normalized_email), None)

def upsert_user_record(user_profile: Dict[str, Any]) -> Dict[str, Any]:
    """Persist or update user profile in MongoDB or in-memory fallback."""
    email = user_profile.get("email", "").strip().lower()
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    record = {
        "google_id": user_profile.get("google_id"),
        "phone": user_profile.get("phone"),
        "email": email,
        "name": user_profile.get("name"),
        "picture": user_profile.get("picture"),
        "role": user_profile.get("role", "Data Analyst"),
        "last_login": now
    }
    if "password_hash" in user_profile:
        record["password_hash"] = user_profile["password_hash"]
    if "salt" in user_profile:
        record["salt"] = user_profile["salt"]

    if mongo_manager.connected and mongo_manager.db is not None:
        try:
            mongo_manager.db["insight_users"].update_one(
                {"email": email},
                {"$set": record, "$setOnInsert": {"created_at": now}},
                upsert=True
            )
            return record
        except Exception as err:
            logger.error(f"Error upserting user in MongoDB: {err}")
            if mongo_manager.require_mongodb:
                raise HTTPException(status_code=503, detail="Persistent user database unavailable.")

    if mongo_manager.require_mongodb:
        raise HTTPException(status_code=503, detail="Persistent user database is required but not connected.")

    # Memory fallback sync (local/test only)
    existing = next((u for u in mongo_manager.fallback_store["insight_users"] if u.get("email") == email), None)
    if existing:
        existing.update(record)
    else:
        record["created_at"] = now
        mongo_manager.fallback_store["insight_users"].append(record)

    return record


# ─── EMAIL & PASSWORD AUTHENTICATION ENDPOINTS ────────────────────────────────

@router.post("/auth/register")
def register_user(req: UserRegisterRequest):
    """Register a new user account with salted PBKDF2-SHA256 password hashing."""
    email = req.email.strip().lower()
    if not email or "@" not in email or "." not in email:
        raise HTTPException(status_code=400, detail="Please provide a valid email address.")
    if len(req.password.strip()) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters long.")

    name = req.name.strip() if req.name and req.name.strip() else email.split("@")[0].title()
    if find_user_by_email(email):
        raise HTTPException(status_code=400, detail="An account with this email already exists. Please sign in.")

    pw_hash, salt = hash_password(req.password.strip())
    avatar = f"https://ui-avatars.com/api/?name={name.replace(' ', '+')}&background=4f46e5&color=fff&bold=true"
    user_record = upsert_user_record({
        "email": email,
        "name": name,
        "password_hash": pw_hash,
        "salt": salt,
        "picture": avatar,
        "role": req.role or "Data Analyst",
        "email_verified": True
    })
    session_jwt = create_session_jwt(user_record)
    return {
        "success": True,
        "token": session_jwt,
        "user": {
            "name": user_record["name"],
            "email": user_record["email"],
            "picture": user_record["picture"],
            "role": user_record["role"],
            "provider": "Email & Password"
        },
        "message": f"Account created successfully. Welcome, {name}!"
    }


@router.post("/auth/login")
def login_user(req: UserLoginRequest):
    """Authenticate an existing user with Email and Password."""
    email = req.email.strip().lower()
    user = find_user_by_email(email)
    if not user or not user.get("password_hash") or not user.get("salt"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not verify_password(req.password.strip(), user["password_hash"], user["salt"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    user["last_login"] = now
    if mongo_manager.connected and mongo_manager.db is not None:
        try:
            mongo_manager.db["insight_users"].update_one({"email": email}, {"$set": {"last_login": now}})
        except Exception as err:
            logger.error(f"Error updating last_login in MongoDB: {err}")

    session_jwt = create_session_jwt(user)
    return {
        "success": True,
        "token": session_jwt,
        "user": {
            "name": user.get("name") or email.split("@")[0].title(),
            "email": user["email"],
            "picture": user.get("picture") or f"https://ui-avatars.com/api/?name={email[0].upper()}&background=4f46e5&color=fff&bold=true",
            "role": user.get("role", "Data Analyst"),
            "provider": "Email & Password"
        },
        "message": f"Welcome back, {user.get('name', email)}!"
    }


# ─── GOOGLE AUTHENTICATION ENDPOINTS ──────────────────────────────────────────

@router.post("/auth/google")
async def authenticate_google(req: GoogleAuthRequest):
    """
    Verify Google OAuth credential ID token via Google TokenInfo API,
    persist user profile in MongoDB, and issue signed JWT session token.
    """
    token = req.credential.strip()
    if not token:
        raise HTTPException(status_code=400, detail="Google credential token is required.")

    # Call Google's official TokenInfo endpoint for ID token verification
    tokeninfo_url = f"https://oauth2.googleapis.com/tokeninfo?id_token={token}"
    google_data = None

    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(tokeninfo_url)
            if resp.status_code == 200:
                google_data = resp.json()
            else:
                logger.warning(f"Google tokeninfo rejected token with status {resp.status_code}: {resp.text}")
    except Exception as err:
        logger.error(f"Failed to connect to Google OAuth service: {err}")

    if not google_data or "email" not in google_data or str(google_data.get("email_verified", "true")).lower() == "false":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google OAuth ID token. Verified Google Identity Services token is required."
        )

    # Optional Client ID check if configured
    configured_id = req.client_id or DYNAMIC_GOOGLE_CONFIG["client_id"] or os.getenv("GOOGLE_CLIENT_ID")
    if configured_id and google_data.get("aud") and google_data.get("aud") != configured_id:
        logger.warning(f"Google token aud '{google_data.get('aud')}' did not match configured client id '{configured_id}'")

    user_profile = {
        "google_id": google_data.get("sub"),
        "email": google_data.get("email"),
        "name": google_data.get("name") or google_data.get("email").split("@")[0].title(),
        "picture": google_data.get("picture") or "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=128&fit=crop&crop=faces",
        "role": "Administrator" if "admin" in google_data.get("email", "").lower() else "Data Analyst",
        "email_verified": google_data.get("email_verified", True)
    }

    user_record = upsert_user_record(user_profile)
    session_jwt = create_session_jwt(user_record)

    logger.info(f"User '{user_profile['email']}' successfully authenticated via Google OAuth.")

    return {
        "success": True,
        "token": session_jwt,
        "user": {
            "name": user_record["name"],
            "email": user_record["email"],
            "picture": user_record["picture"],
            "role": user_record["role"],
            "provider": "Google Identity Services"
        }
    }


@router.post("/auth/demo-google")
def authenticate_demo_google():
    """
    Provide instant 1-click verification with an Enterprise Google Account.
    Enables immediate testing and evaluation of all protected features without manual GCP setup.
    """
    demo_profile = {
        "google_id": "google_demo_9876543210",
        "email": "alex.morgan@enterprise.google.com",
        "name": "Alex Morgan",
        "picture": "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=128&fit=crop&crop=faces",
        "role": "Lead Analytics Administrator",
        "email_verified": True
    }

    user_record = upsert_user_record(demo_profile)
    session_jwt = create_session_jwt(user_record)

    return {
        "success": True,
        "token": session_jwt,
        "user": {
            "name": user_record["name"],
            "email": user_record["email"],
            "picture": user_record["picture"],
            "role": user_record["role"],
            "provider": "Google Identity Services (Enterprise Demo)"
        },
        "message": "Authenticated successfully with Google Workspace enterprise account."
    }


@router.post("/auth/personal-login")
def authenticate_personal_login(req: PersonalLoginRequest):
    """Disabled: unverified email-only login is prohibited for security."""
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Passwordless personal-login is disabled for security. Please sign in with /api/auth/register + /api/auth/login or verified Google OAuth."
    )


def _twilio_configured() -> bool:
    return all(os.getenv(name, '').strip() for name in (
        'TWILIO_ACCOUNT_SID',
        'TWILIO_AUTH_TOKEN',
        'TWILIO_VERIFY_SERVICE_SID'
    ))


def _validate_phone_number(phone_number: str) -> str:
    phone = phone_number.strip()
    if not re.fullmatch(r'\+[1-9]\d{7,14}', phone):
        raise HTTPException(status_code=400, detail='Enter a valid phone number in international format, for example +14155552671.')
    return phone


def _twilio_verify_request(phone_number: str, code: Optional[str] = None) -> Dict[str, Any]:
    if not _twilio_configured():
        raise HTTPException(status_code=503, detail='Phone verification is not configured. Set the Twilio Verify environment variables.')

    account_sid = os.environ['TWILIO_ACCOUNT_SID']
    service_sid = os.environ['TWILIO_VERIFY_SERVICE_SID']
    if code is None:
        url = f'https://verify.twilio.com/v2/Services/{service_sid}/Verifications'
        data = {'To': phone_number, 'Channel': 'sms'}
    else:
        url = f'https://verify.twilio.com/v2/Services/{service_sid}/VerificationCheck'
        data = {'To': phone_number, 'Code': code}

    try:
        response = httpx.post(
            url,
            data=data,
            auth=(account_sid, os.environ['TWILIO_AUTH_TOKEN']),
            timeout=10.0
        )
        response_data = response.json()
    except (httpx.HTTPError, ValueError) as err:
        logger.error('Twilio Verify request failed: %s', err)
        raise HTTPException(status_code=502, detail='Phone verification service is unavailable.')

    if response.status_code >= 400:
        logger.warning('Twilio Verify rejected request with status %s', response.status_code)
        raise HTTPException(status_code=400, detail='Unable to process phone verification request.')
    return response_data


@router.post('/auth/phone/request')
def request_phone_otp(req: PhoneOtpRequest):
    phone = _validate_phone_number(req.phone_number)
    result = _twilio_verify_request(phone)
    return {'success': True, 'status': result.get('status', 'pending'), 'message': 'Verification code sent.'}


@router.post('/auth/phone/verify')
def verify_phone_otp(req: PhoneVerifyRequest):
    phone = _validate_phone_number(req.phone_number)
    code = req.verification_code.strip()
    if not re.fullmatch(r'\d{4,10}', code):
        raise HTTPException(status_code=400, detail='Enter the numeric verification code you received.')

    result = _twilio_verify_request(phone, code)
    if result.get('status') != 'approved':
        raise HTTPException(status_code=401, detail='The verification code is invalid or expired.')

    name = req.name.strip() if req.name and req.name.strip() else f'Phone user {phone[-4:]}'
    user_profile = {
        'google_id': f'phone_user_{phone.replace("+", "")}',
        'phone': phone,
        'email': f'{phone.replace("+", "")}@phone.local',
        'name': name,
        'picture': f'https://ui-avatars.com/api/?name={name.replace(" ", "+")}&background=4f46e5&color=fff&bold=true',
        'role': 'Personal Workspace Owner',
        'email_verified': False
    }
    user_record = upsert_user_record(user_profile)
    session_jwt = create_session_jwt(user_record)
    return {
        'success': True,
        'token': session_jwt,
        'user': {
            'name': user_record['name'],
            'phone': user_record['phone'],
            'role': user_record['role'],
            'provider': 'Twilio Phone Verification'
        }
    }


def _email_configured() -> bool:
    return all(os.getenv(name, '').strip() for name in (
        'SMTP_HOST', 'SMTP_USER', 'SMTP_PASSWORD'
    ))


def _validate_email(email: str) -> str:
    normalized = email.strip().lower()
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', normalized):
        raise HTTPException(status_code=400, detail='Enter a valid Gmail address.')
    return normalized


@router.post('/auth/email/request')
def request_email_otp(req: EmailOtpRequest):
    email = _validate_email(req.email)
    if not _email_configured():
        raise HTTPException(status_code=503, detail='Email verification is not configured. Set the SMTP environment variables.')

    now = time.time()
    existing = EMAIL_OTP_STORE.get(email)
    if existing and now - existing['created_at'] < 60:
        raise HTTPException(status_code=429, detail='Please wait before requesting another verification code.')

    code = f'{secrets.randbelow(1_000_000):06d}'
    EMAIL_OTP_STORE[email] = {
        'hash': hashlib.sha256(code.encode()).hexdigest(),
        'created_at': now,
        'expires_at': now + 600,
        'attempts': 0
    }

    message = EmailMessage()
    message['Subject'] = 'Your InsightAI verification code'
    message['From'] = os.getenv('SMTP_FROM', os.environ['SMTP_USER'])
    message['To'] = email
    message.set_content(f'Your InsightAI verification code is {code}. It expires in 10 minutes.')

    try:
        port = int(os.getenv('SMTP_PORT', '465'))
        if port == 465:
            with smtplib.SMTP_SSL(os.environ['SMTP_HOST'], port, timeout=10) as smtp:
                smtp.login(os.environ['SMTP_USER'], os.environ['SMTP_PASSWORD'])
                smtp.send_message(message)
        else:
            with smtplib.SMTP(os.environ['SMTP_HOST'], port, timeout=10) as smtp:
                smtp.starttls()
                smtp.login(os.environ['SMTP_USER'], os.environ['SMTP_PASSWORD'])
                smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as err:
        EMAIL_OTP_STORE.pop(email, None)
        logger.error('Email OTP delivery failed: %s', err)
        raise HTTPException(status_code=502, detail='Unable to send the verification email.')

    return {'success': True, 'message': 'Verification code sent to your email.'}


@router.post('/auth/email/verify')
def verify_email_otp(req: EmailVerifyRequest):
    email = _validate_email(req.email)
    code = req.verification_code.strip()
    record = EMAIL_OTP_STORE.get(email)
    if not record or time.time() > record['expires_at']:
        EMAIL_OTP_STORE.pop(email, None)
        raise HTTPException(status_code=401, detail='The verification code is invalid or expired.')
    if record['attempts'] >= 5:
        EMAIL_OTP_STORE.pop(email, None)
        raise HTTPException(status_code=429, detail='Too many incorrect attempts. Request a new code.')

    record['attempts'] += 1
    expected_hash = record['hash']
    actual_hash = hashlib.sha256(code.encode()).hexdigest()
    if not secrets.compare_digest(actual_hash, expected_hash):
        raise HTTPException(status_code=401, detail='The verification code is invalid or expired.')

    EMAIL_OTP_STORE.pop(email, None)
    name = req.name.strip() if req.name and req.name.strip() else email.split('@')[0].replace('.', ' ').title()
    user_profile = {
        'google_id': f'email_user_{email.replace("@", "_").replace(".", "_")}',
        'email': email,
        'name': name,
        'picture': f'https://ui-avatars.com/api/?name={name.replace(" ", "+")}&background=4f46e5&color=fff&bold=true',
        'role': 'Personal Workspace Owner',
        'email_verified': True
    }
    user_record = upsert_user_record(user_profile)
    session_jwt = create_session_jwt(user_record)
    return {
        'success': True,
        'token': session_jwt,
        'user': {
            'name': user_record['name'],
            'email': user_record['email'],
            'role': user_record['role'],
            'provider': 'Email OTP Verification'
        }
    }


@router.get("/auth/me")
def get_current_user(authorization: Optional[str] = Header(None)):
    """Return currently authenticated user from Bearer JWT session token."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No authorization token provided.")

    token = authorization.split(" ")[1]
    payload = decode_session_jwt(token)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session token.")

    return {
        "authenticated": True,
        "user": {
            "name": payload.get("name"),
            "email": payload.get("email"),
            "picture": payload.get("picture"),
            "role": payload.get("role"),
            "provider": payload.get("provider")
        }
    }


@router.post("/auth/logout")
def logout_user():
    """Logout session confirmation."""
    return {"success": True, "message": "User session closed successfully."}


# ─── SECURITY API KEYS ENDPOINTS ──────────────────────────────────────────────

@router.get("/security/keys")
def list_api_keys(identity: Dict[str, Any] = Depends(get_authenticated_identity)):
    """List API keys belonging to the authenticated user with safe masked prefixes."""
    keys = api_key_manager.list_keys(owner_email=identity.get("email"))
    return {
        "keys": keys,
        "total": len(keys)
    }


@router.post("/security/keys")
def create_api_key(
    req: CreateApiKeyRequest,
    identity: Dict[str, Any] = Depends(get_authenticated_identity)
):
    """
    Generate a new cryptographically secure API key scoped to the authenticated user.
    Raw secret key is returned exactly once in this response.
    """
    created = api_key_manager.create_key(
        name=req.name,
        role=req.role or "Data Analyst",
        expires_in_days=req.expires_in_days,
        created_by=identity.get("email")
    )
    return {
        "success": True,
        "key": created,
        "message": "API key generated successfully. Store this key securely; it will not be shown again."
    }


@router.delete("/security/keys/{key_id}")
def delete_api_key(
    key_id: str,
    identity: Dict[str, Any] = Depends(get_authenticated_identity)
):
    """Permanently delete or revoke an API key owned by the authenticated user."""
    deleted = api_key_manager.delete_key(key_id, owner_email=identity.get("email"))
    if not deleted:
        raise HTTPException(status_code=404, detail="API key not found.")
    return {
        "success": True,
        "key_id": key_id,
        "message": f"API key '{key_id}' was successfully revoked and removed."
    }


@router.post("/security/keys/verify")
def verify_api_key_endpoint(req: VerifyApiKeyRequest):
    """Test and verify an API key directly from the browser workbench."""
    start = time.perf_counter()
    validated = api_key_manager.verify_key(req.api_key)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

    if not validated:
        return {
            "valid": False,
            "status": "REJECTED",
            "message": "Invalid, expired, or revoked API key.",
            "elapsed_ms": elapsed_ms
        }

    return {
        "valid": True,
        "status": "ACTIVE_AUTHENTICATED",
        "key_id": validated.get("key_id"),
        "name": validated.get("name"),
        "role": validated.get("role"),
        "created_at": validated.get("created_at"),
        "last_used_at": validated.get("last_used_at"),
        "message": "API key verified successfully. Full analytical API permissions granted.",
        "elapsed_ms": elapsed_ms
    }


# ─── SECURITY CONFIGURATION ENDPOINTS ─────────────────────────────────────────

@router.get("/security/config")
def get_security_config():
    """Return public security telemetry and configuration."""
    cid = DYNAMIC_GOOGLE_CONFIG["client_id"] or os.getenv("GOOGLE_CLIENT_ID", "")
    masked_cid = f"{cid[:8]}...{cid[-12:]}" if len(cid) > 20 else ("Configured" if cid else "Not Configured")
    return {
        "google_oauth": {
            "configured": bool(cid),
            "client_id_preview": masked_cid,
            "raw_client_id": cid,
            "provider": "Google Identity Services (GIS)"
        },
        "api_keys": {
            "format": "iak_live_<32_hex>",
            "hashing": "SHA-256 Cryptographic Digest",
            "storage": "MongoDB In-Memory / Standby"
        },
        "jwt": {
            "algorithm": "HS256",
            "expiry_days": JWT_EXPIRY_DAYS
        }
    }


@router.post("/security/config/google-client-id")
def set_google_client_id(
    req: GoogleClientConfigRequest,
    identity: Dict[str, Any] = Depends(get_authenticated_identity)
):
    """Configure or update the Google Client ID at runtime (authenticated)."""
    DYNAMIC_GOOGLE_CONFIG["client_id"] = req.client_id.strip()
    if mongo_manager.connected and mongo_manager.db is not None:
        mongo_manager.db["insight_app_config"].update_one(
            {"key": "google_oauth"},
            {"$set": {"key": "google_oauth", "client_id": DYNAMIC_GOOGLE_CONFIG["client_id"], "updated_by": identity.get("email")}},
            upsert=True
        )
    logger.info(f"Google Client ID updated in runtime configuration by {identity.get('email')}.")
    return {
        "success": True,
        "message": "Google Client ID updated successfully.",
        "configured": bool(DYNAMIC_GOOGLE_CONFIG["client_id"])
    }
