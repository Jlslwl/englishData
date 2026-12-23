"""FastAPI application for practice and word management."""
import os
import subprocess
import logging
import wave
from pathlib import Path

from fastapi import Body, Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import auth
from .audio import synthesize_ipa
from .images import save_image
from .importer import read_import
from .practice import Practice

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
practice = Practice()
app = FastAPI(title="单词乐园 API", version="1.0.0")


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return JSONResponse({"error": str(exc.detail)}, status_code=exc.status_code, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse({"error": "请求格式错误，请检查输入字段"}, status_code=422)


@app.exception_handler(ValueError)
async def value_error(request: Request, exc: ValueError):
    return JSONResponse({"error": str(exc)}, status_code=400)


def token(request: Request):
    return auth.session_token(request.headers.get("cookie"))


def require_admin(request: Request):
    if not auth.authenticated(token(request)):
        raise HTTPException(401, "请先登录管理员账号")


def same_origin_write(request: Request):
    if request.headers.get("X-Requested-With") != "XMLHttpRequest":
        raise HTTPException(403, "请求来源无效")


def admin_write(request: Request):
    require_admin(request)
    same_origin_write(request)


class QuestionRequest(BaseModel):
    grade: int | str | None = None
    unit: str | None = Field(default=None, max_length=80)
    mode: str = "ipa"
    previous: str | None = None


class QuestionId(BaseModel):
    id: str


class AudioRequest(QuestionId):
    index: int = Field(default=0, ge=0, le=99)


class AnswerRequest(QuestionId):
    answer: str = Field(max_length=1000)


class HintRequest(QuestionId):
    kind: str


class LoginRequest(BaseModel):
    username: str = Field(max_length=200)
    password: str = Field(max_length=500)


class WordRequest(BaseModel):
    word: str
    ipa: str
    original: str | None = None
    meaning: str = ""
    grade: int | str | None = None
    unit: str = ""
    image_data: str | None = Field(default=None, max_length=3 * 1024 * 1024)
    remove_image: bool = False


class DeleteRequest(BaseModel):
    word: str


class ImportRequest(BaseModel):
    filename: str = Field(max_length=255)
    content: str = Field(max_length=7 * 1024 * 1024)
    confirm: bool = False


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        limit = 7 * 1024 * 1024 if request.url.path == "/api/import" else 3 * 1024 * 1024
        try:
            length = int(request.headers.get("content-length", "0"))
        except ValueError:
            return JSONResponse({"error": "请求格式错误"}, status_code=400)
        if length > limit:
            return JSONResponse({"error": "请求内容过大"}, status_code=413)
    return await call_next(request)


@app.get("/manage.html", include_in_schema=False)
def manage_page(request: Request):
    if not auth.authenticated(token(request)):
        return RedirectResponse("/login.html", status_code=303, headers={"Cache-Control": "no-store"})
    return FileResponse(ROOT / "backend/templates/manage.html", headers={"Cache-Control": "no-store"})


@app.post("/api/login", dependencies=[Depends(same_origin_write)])
def login(data: LoginRequest, response: Response):
    session = auth.login(data.username, data.password)
    if not session:
        raise HTTPException(401, "账号或密码错误")
    response.set_cookie("admin_session", session, max_age=auth.TTL, httponly=True,
                        samesite="strict", secure=os.environ.get("COOKIE_SECURE") == "1")
    response.headers["Cache-Control"] = "no-store"
    return {"ok": True}


@app.post("/api/logout", dependencies=[Depends(admin_write)])
def logout(request: Request, response: Response):
    auth.logout(token(request))
    response.delete_cookie("admin_session", httponly=True, samesite="strict",
                           secure=os.environ.get("COOKIE_SECURE") == "1")
    return {"ok": True}


@app.get("/api/groups")
def groups():
    return practice.groups()


@app.post("/api/question")
def question(data: QuestionRequest = Body(default=QuestionRequest())):
    return practice.next_question(data.grade, data.unit, data.mode, data.previous)


def get_question_value(operation, *args):
    try:
        return operation(*args)
    except KeyError:
        raise HTTPException(404, "题目已失效，请换一题") from None


@app.post("/api/check")
def check(data: AnswerRequest):
    return {"correct": get_question_value(practice.check, data.id, data.answer)}


@app.post("/api/hint")
def hint(data: HintRequest):
    if data.kind not in ("meaning", "image"):
        raise HTTPException(400, "提示类型错误")
    hints = get_question_value(practice.hints, data.id)
    result = {data.kind: hints[data.kind]}
    if data.kind == "meaning":
        result["has_image"] = bool(hints["image"])
    return result


@app.post("/api/pronunciation")
def pronunciation(data: QuestionId):
    return {"word": get_question_value(practice.pronunciation, data.id)}


@app.post("/api/audio")
def audio(data: AudioRequest):
    variants = get_question_value(practice.pronunciations, data.id)
    if data.index >= len(variants):
        raise HTTPException(400, "音标序号无效")
    try:
        content = synthesize_ipa(variants[data.index])
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    except (RuntimeError, OSError, subprocess.SubprocessError, wave.Error, EOFError):
        logging.exception("Speech synthesis failed")
        raise HTTPException(503, "服务器语音引擎不可用，请检查 espeak-ng") from None
    return Response(content, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@app.get("/api/words", dependencies=[Depends(require_admin)])
def words():
    return practice.list_words()


@app.post("/api/words/save", dependencies=[Depends(admin_write)])
def save_word(data: WordRequest):
    image = "" if data.remove_image else None
    if data.image_data:
        image = save_image(data.image_data)
    practice.save_word(data.word, data.ipa, data.original, data.meaning, image, data.grade, data.unit)
    return {"ok": True}


@app.post("/api/words/delete", dependencies=[Depends(admin_write)])
def delete_word(data: DeleteRequest):
    practice.delete_word(data.word)
    return {"ok": True}


@app.post("/api/import", dependencies=[Depends(admin_write)])
def import_words(data: ImportRequest):
    records, errors = read_import(data.filename, data.content)
    result = practice.import_words(records, preview=True) if records else {"added": 0, "skipped": 0, "errors": []}
    if errors:
        result["errors"] = (errors + result["errors"])[:50]
    if result["errors"]:
        result["added"] = 0
    elif data.confirm:
        result = practice.import_words(records)
    return result


app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")))
