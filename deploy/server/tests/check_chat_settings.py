"""Reads the chat page's public /api/config and fails when a setting the firm chose is not as chosen. Intent: the captain's settings list for the chat page."""
import json, sys

cfg = json.load(open(sys.argv[1]))
feat = cfg.get("features", {})
expected = {
    "login form off": feat.get("enable_login_form") is False,
    "password sign-up off": feat.get("enable_signup") is False,
    "community sharing off": feat.get("enable_community_sharing") is False,
    "web search off": feat.get("enable_web_search") is False,
    "image generation off": feat.get("enable_image_generation") is False,
    "sign-in through the provider on": "oidc" in (cfg.get("oauth") or {}).get("providers", {}),
    "API keys off": feat.get("enable_api_key") is False,
}
for name, ok in expected.items():
    print(("ok   " if ok else "FAIL ") + name)
if not all(expected.values()):
    print(json.dumps(cfg, indent=1)[:3000]); sys.exit(1)
