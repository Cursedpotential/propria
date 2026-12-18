"""Load the confidential Logto application settings for Seahub."""

import json
from pathlib import Path

_config = json.loads(Path(__file__).with_name("logto-oauth.json").read_text(encoding="utf-8"))

ENABLE_OAUTH = True
OAUTH_CREATE_UNKNOWN_USER = False
OAUTH_PROVIDER = "logto"
OAUTH_CLIENT_ID = _config["client_id"]
OAUTH_CLIENT_SECRET = _config["client_secret"]
OAUTH_REDIRECT_URL = _config["callback"]
OAUTH_AUTHORIZATION_URL = _config["authorization_endpoint"]
OAUTH_TOKEN_URL = _config["token_endpoint"]
OAUTH_USER_INFO_URL = _config["userinfo_endpoint"]
OAUTH_SCOPE = ["openid", "profile", "email"]
OAUTH_ATTRIBUTE_MAP = {
    "sub": (True, "uid"),
    "email": (True, "email"),
    "name": (False, "name"),
}
CLIENT_SSO_VIA_LOCAL_BROWSER = True
