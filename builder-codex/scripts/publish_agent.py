#!/usr/bin/env python3
"""Publish an expert-agent bundle to the flair marketplace.

Building is local and needs no auth. Publishing signs you in (OAuth, in your
browser) and uploads the bundle through the flair lobby, which stages it on the
executor for you — so you never hold a shared token. Finish on the configure
page it prints to go live.

  python3 publish_agent.py ./agents/<name>             # sign in + upload (default)
  python3 publish_agent.py ./agents/<name> --token T   # legacy: direct executor push (CI)

Stdlib only, so it runs from an installed plugin with no repo or CLI.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import secrets
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

DEFAULT_HOST = "https://agents.useflair.io"
DEFAULT_LOBBY = "https://marketplace.useflair.io"


# Never shipped in a publish tarball: dev-only debris (nothing here writes to
# the bundle directory on its own — a nested `claude -p` run's own tools do,
# e.g. `.playwright-mcp/`'s trace/console logs defaulting to cwd, which is the
# bundle folder itself in dev) and anything that could hold real credentials
# (`.env`/`.env.local` — never `.env.example`, which is a safe, intentional
# template). `tf.add` has no default exclusion at all, so without this filter
# every stray file sitting in the folder — screenshots, secrets, or otherwise
# — ships exactly as-is.
_TAR_EXCLUDE_NAMES = {
    "__pycache__", ".DS_Store", "node_modules", ".git", ".playwright-mcp",
    ".env", ".env.local",
}
_TAR_EXCLUDE_SUFFIXES = (".pyc", ".log", ".bak")


def _denylisted(rel_posix_path: str) -> bool:
    parts = rel_posix_path.split("/")
    if any(p in _TAR_EXCLUDE_NAMES for p in parts):
        return True
    return rel_posix_path.endswith(_TAR_EXCLUDE_SUFFIXES)


# Directories where a bundle conventionally ships MULTIPLE files the
# manifest never names individually — mirrors bundle.py's
# BUNDLE_CONVENTIONAL_DIRS, duplicated here since this script must stay
# stdlib-only (no import of the full useflair.marketplace.bundle module, which
# pulls in pydantic and the rest of the package).
_CONVENTIONAL_DIRS = {"scripts", "examples", "assets", "rubrics"}


def _declared_paths(d: Path) -> set:
    """Bundle-relative paths this bundle's OWN manifest names by exact path
    — plain json.load, not the real bundle loader, so a malformed manifest
    just yields the base set rather than raising (the real validation
    happens server-side at ingest anyway). Mirrors bundle.py's
    bundle_declared_paths."""
    paths = {"SKILL.md", ".mcp.json", ".codex-plugin/plugin.json", "plugin.json",
             ".env.example"}
    manifest_path = d / ".codex-plugin" / "plugin.json"
    if not manifest_path.is_file():
        manifest_path = d / "plugin.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return paths
    ext = manifest.get("flair") if isinstance(manifest, dict) else None
    for skill in (ext or {}).get("skills") or []:
        if not isinstance(skill, dict):
            continue
        rf = str(skill.get("rubric_file") or "").strip()
        if rf:
            paths.add(rf)
        outcome = skill.get("outcome")
        if isinstance(outcome, dict):
            orf = str(outcome.get("rubric_file") or "").strip()
            if orf:
                paths.add(orf)
    logo = str((ext or {}).get("logo") or "").strip()
    if logo and not logo.startswith(("http://", "https://")):
        paths.add(logo)
    return paths


def _tar_filter(tarinfo: tarfile.TarInfo) -> "tarfile.TarInfo | None":
    """Same rule as bundle.py's bundle_tar_filter: denylist only — known
    debris/secrets never ship, everything else does. This used to ALSO
    exclude anything not individually declared by the manifest or sitting
    under a conventional directory (scripts/examples/assets/rubrics); that
    silently dropped legitimate, just-not-conventionally-named directories
    with zero warning (shal's own templates/deck.html and templates/deck.css
    vanished on every publish). See _notable_paths for the non-blocking
    replacement — surfaced as a warning, not an exclusion."""
    return None if _denylisted(tarinfo.name) else tarinfo


def _notable_paths(d: Path) -> list[str]:
    """Files under ``d`` that ship (survive ``_tar_filter``) but aren't part
    of the bundle's recognized structure — not named by the manifest, and
    not under a conventional directory. Mirrors bundle.py's
    bundle_notable_paths; not used to exclude anything, only to warn."""
    declared = _declared_paths(d)
    notable = []
    for path in sorted(d.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(d).as_posix()
        if _denylisted(rel):
            continue
        if rel in declared:
            continue
        top = rel.split("/", 1)[0]
        if top in _CONVENTIONAL_DIRS:
            continue
        notable.append(rel)
    return notable


def _tar_bundle(d: Path) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        tf.add(str(d), arcname=".", filter=_tar_filter)
    return buf.getvalue()


def _post(url: str, data: bytes, content_type: str, token: str | None = None) -> dict:
    headers = {"content-type": content_type}
    if token:
        headers["authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")[:400]
        sys.exit(f"request failed: HTTP {e.code} {body}  ({url})")
    except urllib.error.URLError as e:
        sys.exit(f"request failed: could not reach {url} ({e.reason})")


def _b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


# ── OAuth sign-in (RFC 8252 loopback + PKCE) ──────────────────────────


# The page the browser lands on after sign-in: the lobby's sign-in card
# (lobby/app/api/oauth/authorize/route.ts) — white card, flair lockup — so
# the flow ends where it started. Kept in sync with the copy in useflair/marketplace/oauth.py.
_CALLBACK_PAGE = """<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>{title} · flair</title>
<style>
  *,*::before,*::after{{box-sizing:border-box}}
  body{{font-family:"Helvetica Neue",Helvetica,Arial,sans-serif;background:#fff;color:#11110f;
       display:flex;flex-direction:column;min-height:100vh;align-items:center;justify-content:center;
       margin:0;padding:2rem 1rem;-webkit-font-smoothing:antialiased;
       background-image:radial-gradient(60rem 28rem at 50% -8rem,rgba(7,59,134,.06),transparent 70%)}}
  .card{{background:#fff;border:1px solid rgba(17,17,15,.08);border-radius:20px;
        box-shadow:0 1px 2px rgba(17,17,15,.04),0 24px 48px -20px rgba(17,17,15,.16);
        padding:2.75rem 2.5rem 2.5rem;width:100%;max-width:25rem;text-align:center}}
  .brand{{display:inline-flex;align-items:center;gap:.55rem;margin:0 0 2rem}}
  .brand svg{{width:34px;height:34px;display:block}}
  .brand span{{font-size:1.75rem;font-weight:700;letter-spacing:-.065em;line-height:1}}
  .badge{{width:52px;height:52px;border-radius:50%;display:grid;place-items:center;margin:0 auto 1.25rem;
         background:{badge_bg}}}
  .badge svg{{width:24px;height:24px}}
  h1{{font-size:1.5rem;font-weight:600;letter-spacing:-.03em;line-height:1.2;margin:0 0 .6rem}}
  p{{color:#5e5a52;margin:0;line-height:1.55;font-size:.95rem}}
  .foot{{margin:1.5rem 0 0;font-size:.75rem;color:#a29d92}}
</style>
<div class=card>
  <div class=brand aria-label=flair><svg viewBox="0 0 100 100" aria-hidden=true><path d="M10 67C26 67 29 30 47 30C65 30 68 67 86 67" fill=none stroke="#11110F" stroke-width=17 stroke-linecap=round /><circle cx=84 cy=26 r=10 fill="#DF7652" /></svg><span>flair</span></div>
  <div class=badge aria-hidden=true>{badge}</div>
  <h1>{title}</h1>
  <p>{body}</p>
</div>
<p class=foot>You can close this tab.</p>
"""

_CHECK = ('<svg viewBox="0 0 24 24" fill=none stroke="#073b86" stroke-width=2.5 '
          'stroke-linecap=round stroke-linejoin=round><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>')
_CROSS = ('<svg viewBox="0 0 24 24" fill=none stroke="#b4442a" stroke-width=2.5 '
          'stroke-linecap=round><path d="M7 7l10 10M17 7L7 17"/></svg>')


def callback_page(query, back_to):
    """The HTML for the loopback callback: signed in, or why it didn't finish."""
    if query.get("error"):
        return _CALLBACK_PAGE.format(
            title="Sign-in didn&rsquo;t finish", badge=_CROSS, badge_bg="rgba(223,118,82,.14)",
            body=f"Nothing was connected. Go back to your {back_to} and try again.")
    return _CALLBACK_PAGE.format(
        title="You&rsquo;re signed in", badge=_CHECK, badge_bg="rgba(7,59,134,.08)",
        body=f"flair is connected. Head back to your {back_to} to carry on.")


class _CallbackHandler(BaseHTTPRequestHandler):
    result: dict = {}

    def do_GET(self):  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/callback":
            self.send_response(404)
            self.end_headers()
            return
        _CallbackHandler.result = {
            k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()
        }
        self.send_response(200)
        self.send_header("content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(callback_page(_CallbackHandler.result, "terminal").encode())

    def log_message(self, *_a):  # silence the default request logging
        return


def _oauth_login(lobby: str) -> str:
    """Run the browser OAuth loopback flow; return an access token."""
    server = HTTPServer(("127.0.0.1", 0), _CallbackHandler)
    redirect_uri = f"http://127.0.0.1:{server.server_address[1]}/callback"

    # 1) Dynamic client registration (public client, loopback redirect).
    reg = _post(
        f"{lobby}/api/oauth/register",
        json.dumps({"redirect_uris": [redirect_uri], "client_name": "flair-builder"}).encode(),
        "application/json",
    )
    client_id = reg["client_id"]

    # 2) PKCE + state.
    verifier = _b64url(secrets.token_bytes(48))
    challenge = _b64url(hashlib.sha256(verifier.encode()).digest())
    state = secrets.token_urlsafe(16)
    authorize_url = f"{lobby}/api/oauth/authorize?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": client_id, "redirect_uri": redirect_uri,
        "code_challenge": challenge, "code_challenge_method": "S256",
        "state": state, "scope": "",
    })

    # 3) Open the browser; serve loopback requests until the callback arrives.
    _CallbackHandler.result = {}

    def _serve():
        while not _CallbackHandler.result:
            server.handle_request()  # blocks per request; favicon/etc. loop back

    threading.Thread(target=_serve, daemon=True).start()
    print("Sign in to publish — opening your browser:")
    print(f"  {authorize_url}\n")
    try:
        webbrowser.open(authorize_url)
    except Exception:  # noqa: BLE001 — headless: the URL above is the fallback
        pass

    deadline = time.time() + 300
    while not _CallbackHandler.result and time.time() < deadline:
        time.sleep(0.3)
    res = _CallbackHandler.result
    try:
        server.server_close()
    except Exception:  # noqa: BLE001
        pass

    if not res:
        sys.exit("sign-in timed out. Re-run and complete the browser sign-in.")
    if res.get("error"):
        sys.exit(f"sign-in failed: {res['error']}")
    if res.get("state") != state:
        sys.exit("sign-in failed: state mismatch (possible tampering).")
    if not res.get("code"):
        sys.exit("sign-in failed: no authorization code returned.")

    # 4) Exchange the code for an access token.
    tok = _post(
        f"{lobby}/api/oauth/token",
        json.dumps({
            "grant_type": "authorization_code", "code": res["code"],
            "redirect_uri": redirect_uri, "client_id": client_id,
            "code_verifier": verifier,
        }).encode(),
        "application/json",
    )
    if not tok.get("access_token"):
        sys.exit(f"sign-in failed: no access token ({tok})")
    return tok["access_token"]


# ── (removed) version-control guard ────────────────────────────────────
# This used to hard-block on uncommitted local changes, reasoning that
# publishing bypasses git so there'd be no version-controlled record of what
# shipped. That's wrong: the lobby's upload route (bundle-archive.ts) commits
# this exact source into useflair/flair's agents/<slug>/ via the GitHub Git
# Data API on EVERY publish (one clean commit, deduped if identical) —
# regardless of this machine's git state. That IS the durable record,
# unconditionally, so this machine's git status has no bearing on it. The
# check also made --prepare (the ticketed, sandbox-safe path this script
# exists to offer) unusable from exactly the environment it targets: a
# sandbox with no shell can never satisfy "commit locally first".


def main() -> None:
    ap = argparse.ArgumentParser(description="Publish a bundle to the flair marketplace.")
    ap.add_argument("bundle_dir", nargs="?", help="path to the agent bundle directory")
    ap.add_argument("--lobby", default=DEFAULT_LOBBY,
                    help="flair lobby base URL (default: marketplace.useflair.io)")
    ap.add_argument("--token", default=os.environ.get("FLAIR_MARKETPLACE_PUBLISH_TOKEN"),
                    help="(legacy/CI) publish token to push straight to the executor, "
                         "skipping sign-in")
    ap.add_argument("--host", default=DEFAULT_HOST,
                    help="executor host for the --token path")
    # Ticketed publish (works headless — Cowork, SSH, CI). Identity comes from
    # the flair-marketplace MCP connector's OAuth, NOT from this script:
    #   1. --prepare        tar the bundle, print its sha256 + tarball path
    #   2. call the connector tool `request_publish(sha256)` → upload_url
    #      (first use prompts you to connect/sign in — that's the only auth)
    #   3. --upload T URL   POST the saved tarball to the ticket URL
    ap.add_argument("--prepare", action="store_true",
                    help="tar the bundle and print sha256 + tarball path, then stop; "
                         "next: call the connector's request_publish tool")
    ap.add_argument("--upload", nargs=2, metavar=("TARBALL", "UPLOAD_URL"),
                    help="POST a --prepare'd tarball to a request_publish upload URL")
    ap.add_argument("--emit-b64", metavar="TARBALL",
                    help="print a --prepare'd tarball as base64 (for the connector's "
                         "publish_bundle fallback when the sandbox blocks the upload)")
    args = ap.parse_args()

    if args.emit_b64:
        tp = Path(args.emit_b64)
        if not tp.is_file():
            sys.exit(f"tarball not found: {tp} — run --prepare first")
        print(base64.b64encode(tp.read_bytes()).decode())
        return

    if args.upload:
        tar_path, url = args.upload
        if not Path(tar_path).is_file():
            sys.exit(f"tarball not found: {tar_path}\n"
                     "run `publish_agent.py <bundle> --prepare` first — the ticket "
                     "binds to those exact bytes, so re-tarring won't match.")
        data = Path(tar_path).read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        result = _post(url, data, "application/gzip")
        slug = result.get("slug", "?")
        print(f"\n✓ staged '{slug}' (hidden — not live yet)  [sha256 {sha[:12]}]")
        if result.get("archived"):
            print(f"  ✓ source archived server-side ({result.get('archive_path', '')})")
        url = (result.get("builder_url")
               or f"{args.lobby.rstrip('/')}/experts/agents/{slug}/builder?step=publish")
        print("  Finish in the builder to go live — its last step (Listing & go live):")
        print(f"\n    {url}\n")
        return

    if not args.bundle_dir:
        ap.error("bundle_dir is required (except with --upload)")
    d = Path(args.bundle_dir)
    manifest = d / ".codex-plugin" / "plugin.json"
    if not (d / "SKILL.md").is_file() or not manifest.is_file():
        sys.exit(f"not a bundle: {d}\n  need SKILL.md + .codex-plugin/plugin.json")

    slug = json.loads(manifest.read_text(encoding="utf-8"))["name"]
    notable = _notable_paths(d)
    if notable:
        print("note: shipping paths not part of this bundle's declared/"
              "conventional structure — check these are meant to ship:")
        for p in notable:
            print(f"  {p}")
    tar = _tar_bundle(d)
    lobby = args.lobby.rstrip("/")

    if args.prepare:
        # Save the exact bytes (re-tarring later would change the gzip mtime
        # and break the sha the ticket binds to), print what the connector
        # tool needs, and stop.
        out = Path(tempfile.gettempdir()) / f"{slug}-bundle.tar.gz"
        out.write_bytes(tar)
        sha = hashlib.sha256(tar).hexdigest()
        print(f"tarball: {out}")
        print(f"sha256:  {sha}")
        print(f"size:    {len(tar)} bytes")
        print("\nNext: call the flair-marketplace tool  request_publish(sha256=…)")
        print("(first use will prompt you to connect/sign in — that's the only auth)")
        print(f"then:  python3 scripts/publish_agent.py --upload {out} \"<upload_url>\"")
        return

    if args.token:
        # Legacy/CI: push straight to the executor with the shared token.
        host = args.host.rstrip("/")
        result = _post(f"{host}/agents", tar, "application/gzip", token=args.token)
        slug = result.get("agent_id", slug)
        builder_url = f"{lobby}/experts/agents/{slug}/builder?step=publish"
    else:
        # Default: sign in, then upload through the lobby (it stages for you).
        token = _oauth_login(lobby)
        result = _post(f"{lobby}/api/marketplace/agents/upload", tar,
                       "application/gzip", token=token)
        slug = result.get("slug", slug)
        builder_url = (result.get("builder_url")
                       or f"{lobby}/experts/agents/{slug}/builder?step=publish")

    print(f"\n✓ staged '{slug}' (hidden — not live yet)")
    if result.get("archived"):
        where = result.get("archive_path", "the marketplace archive")
        print(f"  ✓ source archived server-side ({where})")
    print("  Finish in the builder to go live — its last step (Listing & go live):")
    print(f"\n    {builder_url}\n")


if __name__ == "__main__":
    main()
