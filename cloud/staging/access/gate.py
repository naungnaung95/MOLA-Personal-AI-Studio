"""Origin-side Cloudflare Access validation. Never log incoming headers."""
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import jwt


class Gate:
    def __init__(self, team, audience):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}\.cloudflareaccess\.com", team):
            raise ValueError("Invalid Access team domain")
        if not re.fullmatch(r"[a-f0-9]{64}", audience):
            raise ValueError("Invalid Access application AUD")
        self.issuer = "https://" + team
        self.audience = audience
        self.keys = jwt.PyJWKClient(self.issuer + "/cdn-cgi/access/certs", timeout=5)

    def allowed(self, token):
        if not token or len(token) > 16384:
            return False
        try:
            header = jwt.get_unverified_header(token)
            if header.get("alg") != "RS256" or not header.get("kid"):
                return False
            key = self.keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=["RS256"], audience=self.audience,
                                issuer=self.issuer, options={"require": ["exp", "iat", "sub"]})
            return bool(claims.get("email")) and claims.get("type") == "app"
        except Exception:
            return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        values = self.headers.get_all("Cf-Access-Jwt-Assertion", [])
        ok = self.path.partition("?")[0] == "/verify" and len(values) == 1 and self.server.gate.allowed(values[0])
        self.send_response(204 if ok else 403)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8081), Handler)
    server.gate = Gate(os.environ["ACCESS_TEAM_DOMAIN"], os.environ["ACCESS_AUD"])
    server.serve_forever()
