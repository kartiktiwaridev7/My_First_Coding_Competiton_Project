import json
import os
import time
from collections import defaultdict, deque
from typing import List, Optional, Dict, Any

from dotenv import load_dotenv
from fastapi import FastAPI, Cookie, HTTPException, Response, UploadFile, File, Request
from fastapi.responses import HTMLResponse, StreamingResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from tinyfish_agent import discover_urls_via_tinysearch, stream_extract_site
from planner import rank_opportunities, generate_action_plan
from resume_parser import parse_resume_bytes, ResumeValidationError
from database import (
    init_db,
    create_user,
    authenticate_user,
    create_session,
    get_user_by_session,
    delete_session,
    get_user_profile,
    save_user_profile,
    USE_POSTGRES,
)

load_dotenv()
init_db()

COOKIE_NAME = "ox_session"
IS_PROD = bool(
    os.getenv("RENDER")
    or os.getenv("ENV", "").strip().lower() == "production"
)

app = FastAPI(
    title="OpportunityX — Autonomous Opportunity Discovery Agent",
    docs_url=None if IS_PROD else "/docs",
    redoc_url=None if IS_PROD else "/redoc",
    openapi_url=None if IS_PROD else "/openapi.json",
)


# ---------------- PURE ASGI SECURITY HEADERS (SSE-SAFE) ----------------
class SecurityHeadersMiddleware:
    def __init__(self, asgi_app):
        self.app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                extra = [
                    (b"x-frame-options", b"DENY"),
                    (b"x-content-type-options", b"nosniff"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                ]
                if IS_PROD:
                    extra.append(
                        (b"strict-transport-security", b"max-age=31536000; includeSubDomains")
                    )
                headers.extend(extra)
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)


app.add_middleware(SecurityHeadersMiddleware)
app.mount("/static", StaticFiles(directory="static"), name="static")


# ---------------- SLIDING-WINDOW IP RATE LIMITER ----------------
_RATE_BUCKETS: Dict[str, deque] = defaultdict(deque)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce_rate_limit(request: Request, action: str, max_requests: int, window_seconds: int = 60) -> None:
    key = f"{action}:{_client_ip(request)}"
    now = time.monotonic()
    bucket = _RATE_BUCKETS[key]
    while bucket and (now - bucket[0]) > window_seconds:
        bucket.popleft()
    if len(bucket) >= max_requests:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait a minute and try again.",
        )
    bucket.append(now)


# ---------------- REQUEST MODELS ----------------
class SignupRequest(BaseModel):
    name: str
    birth_date: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    birth_date: Optional[str] = None
    email: Optional[str] = None
    categories: List[str] = ["internship", "hackathon"]
    skills: str = ""
    interests: str = ""
    preferences: str = ""
    max_sites: int = 2
    custom_urls: str = ""


class DiscoverRequest(BaseModel):
    skills: List[str]
    interests: List[str]
    preferences: str = "Remote or India, high impact"
    categories: List[str] = ["hackathon", "internship"]
    custom_urls: Optional[List[str]] = None
    max_sites: int = 2
    stealth: bool = False


class PlanRequest(BaseModel):
    opportunity: Dict[str, Any]
    skills: List[str]
    interests: List[str]
    preferences: str = ""


def sse_format(payload: Dict[str, Any]) -> str:
    return f"data: {json.dumps(payload)}\n\n"


def _read_html(path: str) -> HTMLResponse:
    with open(path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


# ---------------- HEALTH & PAGE ROUTES ----------------
@app.get("/health")
async def health_check():
    return {"status": "ok", "database": "postgresql" if USE_POSTGRES else "sqlite", "prod": IS_PROD}


@app.get("/")
async def serve_home(ox_session: Optional[str] = Cookie(default=None)):
    if not get_user_by_session(ox_session):
        return RedirectResponse(url="/login", status_code=302)
    return _read_html("static/home.html")


@app.get("/dashboard")
async def serve_dashboard(ox_session: Optional[str] = Cookie(default=None)):
    if not get_user_by_session(ox_session):
        return RedirectResponse(url="/login", status_code=302)
    return _read_html("static/index.html")


@app.get("/about")
async def serve_about():
    return _read_html("static/about.html")


@app.get("/login")
async def serve_login(ox_session: Optional[str] = Cookie(default=None)):
    if get_user_by_session(ox_session):
        return RedirectResponse(url="/", status_code=302)
    return _read_html("static/login.html")


@app.get("/signup")
async def serve_signup(ox_session: Optional[str] = Cookie(default=None)):
    if get_user_by_session(ox_session):
        return RedirectResponse(url="/", status_code=302)
    return _read_html("static/signup.html")


# ---------------- AUTH, PROFILE & RESUME API ROUTES ----------------
@app.post("/api/signup")
async def api_signup(req: SignupRequest, request: Request):
    enforce_rate_limit(request, "signup", max_requests=5, window_seconds=60)

    if not req.name.strip():
        raise HTTPException(status_code=400, detail="Please enter your full name.")
    if not req.birth_date.strip():
        raise HTTPException(status_code=400, detail="Please select your birth date.")
    if "@" not in req.email or "." not in req.email:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if len(req.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters long.")

    ok, message = create_user(req.name, req.birth_date, req.email, req.password)
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    return {"ok": True, "message": message}


@app.post("/api/login")
async def api_login(req: LoginRequest, request: Request, response: Response):
    enforce_rate_limit(request, "login", max_requests=8, window_seconds=60)

    user = authenticate_user(req.email, req.password)
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password. Please check and try again.",
        )

    token = create_session(user["id"])
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=IS_PROD,
        samesite="lax",
        max_age=60 * 60 * 24 * 7,
    )
    return {"ok": True, "user": user}


@app.post("/api/logout")
async def api_logout(response: Response, ox_session: Optional[str] = Cookie(default=None)):
    delete_session(ox_session)
    response.delete_cookie(COOKIE_NAME, httponly=True, secure=IS_PROD, samesite="lax")
    return {"ok": True}


@app.get("/api/me")
async def api_me(ox_session: Optional[str] = Cookie(default=None)):
    user = get_user_by_session(ox_session)
    if not user:
        raise HTTPException(status_code=401, detail="Not logged in")
    return {"user": user}


@app.get("/api/profile")
async def api_get_profile(ox_session: Optional[str] = Cookie(default=None)):
    user = get_user_by_session(ox_session)
    if not user:
        raise HTTPException(status_code=401, detail="Not logged in")
    profile = get_user_profile(user["id"])
    return {"user": user, "profile": profile}


@app.post("/api/profile")
async def api_save_profile(
    req: ProfileUpdateRequest, request: Request, ox_session: Optional[str] = Cookie(default=None)
):
    enforce_rate_limit(request, "profile", max_requests=20, window_seconds=60)
    user = get_user_by_session(ox_session)
    if not user:
        raise HTTPException(status_code=401, detail="Not logged in")

    try:
        updated_profile = save_user_profile(
            user_id=user["id"],
            categories=req.categories,
            skills=req.skills,
            interests=req.interests,
            preferences=req.preferences,
            max_sites=req.max_sites,
            custom_urls=req.custom_urls,
            name=req.name,
            birth_date=req.birth_date,
            email=req.email,
        )
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))

    refreshed_user = get_user_by_session(ox_session)
    return {"ok": True, "user": refreshed_user, "profile": updated_profile}


@app.post("/api/parse-resume")
async def api_parse_resume(
    request: Request,
    file: UploadFile = File(...),
    ox_session: Optional[str] = Cookie(default=None),
):
    enforce_rate_limit(request, "resume", max_requests=10, window_seconds=60)
    if not get_user_by_session(ox_session):
        raise HTTPException(status_code=401, detail="Please log in first.")

    content = await file.read()
    try:
        extracted = await parse_resume_bytes(file.filename or "", content)
    except ResumeValidationError as err:
        raise HTTPException(status_code=400, detail=str(err))

    return {"ok": True, "extracted": extracted}


# ---------------- OPPORTUNITYX AGENT ROUTES ----------------
@app.post("/api/discover")
async def discover_opportunities(
    req: DiscoverRequest, request: Request, ox_session: Optional[str] = Cookie(default=None)
):
    enforce_rate_limit(request, "discover", max_requests=4, window_seconds=60)
    if not get_user_by_session(ox_session):
        raise HTTPException(status_code=401, detail="Please log in first.")

    safe_max_sites = max(1, min(3, int(req.max_sites or 2)))

    async def event_generator():
        try:
            yield sse_format({
                "event": "stage",
                "stage": "DISCOVERY",
                "message": "TinyFish TinySearch is scanning the live web for target portals...",
            })

            if req.custom_urls and len(req.custom_urls) > 0:
                targets = [
                    {
                        "url": u.strip(),
                        "category": req.categories[0] if req.categories else "opportunity",
                        "source_title": u.strip(),
                    }
                    for u in req.custom_urls
                    if u.strip().startswith(("http://", "https://"))
                ][:safe_max_sites]
            else:
                targets = await discover_urls_via_tinysearch(
                    categories=req.categories,
                    skills=req.skills,
                    interests=req.interests,
                    preferences=req.preferences,
                    max_sites=safe_max_sites,
                )

            yield sse_format({
                "event": "targets",
                "targets": targets,
                "message": f"Discovered {len(targets)} live target site(s). Launching TinyFish Web Agent...",
            })

            all_extracted: List[Dict[str, Any]] = []

            for idx, target in enumerate(targets, start=1):
                url = target["url"]
                cat = target["category"]
                yield sse_format({
                    "event": "stage",
                    "stage": "NAVIGATING",
                    "message": f"[{idx}/{len(targets)}] Deploying TinyFish browser to {url}",
                })

                async for update in stream_extract_site(
                    url=url,
                    category=cat,
                    skills=req.skills,
                    interests=req.interests,
                    preferences=req.preferences,
                    stealth=req.stealth,
                ):
                    if update["event"] == "extracted":
                        items = update["opportunities"]
                        all_extracted.extend(items)
                        yield sse_format({
                            "event": "log",
                            "message": f"Extracted {len(items)} live opportunity(s) from {url}",
                        })
                        ranked_so_far = rank_opportunities(
                            all_extracted,
                            req.skills,
                            req.interests,
                            req.preferences,
                            req.categories,
                        )
                        yield sse_format({
                            "event": "results",
                            "opportunities": ranked_so_far,
                        })
                    else:
                        yield sse_format(update)

            final_ranked = rank_opportunities(
                all_extracted,
                req.skills,
                req.interests,
                req.preferences,
                req.categories,
            )

            if final_ranked:
                yield sse_format({
                    "event": "stage",
                    "stage": "PLANNING",
                    "message": f"Generating personalized action plan for #1 match: {final_ranked[0]['title']}...",
                })
                top_plan = await generate_action_plan(
                    final_ranked[0], req.skills, req.interests, req.preferences
                )
                final_ranked[0]["action_plan"] = top_plan

            yield sse_format({
                "event": "done",
                "opportunities": final_ranked,
                "message": f"Mission complete! Ranked {len(final_ranked)} live opportunities.",
            })

        except Exception as e:
            yield sse_format({
                "event": "error",
                "message": "Agent encountered an error while scanning." if IS_PROD else f"Agent error: {str(e)}",
            })

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/plan")
async def create_plan(
    req: PlanRequest, request: Request, ox_session: Optional[str] = Cookie(default=None)
):
    enforce_rate_limit(request, "plan", max_requests=15, window_seconds=60)
    if not get_user_by_session(ox_session):
        raise HTTPException(status_code=401, detail="Please log in first.")

    plan = await generate_action_plan(
        req.opportunity, req.skills, req.interests, req.preferences
    )
    return {"plan": plan}