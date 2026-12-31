from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from postgres import VaultRepository

app = FastAPI(title="Vault - testing FastAPI")
db = VaultRepository()
db.create_table()
db.create_config_table()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="."), name="static")

@app.get("/")
async def serve_index():
    return FileResponse("../frontend/index.html")

@app.get("/auth")
async def serve_auth():
    return FileResponse("../frontend/auth_page.html")

@app.get("/api/config/get")
async def get_config():
    config = db.get_config()
    if not config:
        raise HTTPException(status_code=505, detail="Config not initialized")
    salt, nonce, encrypted_dek = config
    return {"salt": salt, "nonce": nonce, "encrypted_dek": encrypted_dek}

@app.post("/api/config/set")
async def set_config(request: Request):
    try:
        body = await request.json()
        salt = body.get("salt")
        nonce = body.get("nonce")
        encrypted_dek = body.get("encrypted_dek")

        required_fields = ["salt", "nonce", "encrypted_dek"]

        if not any(required_fields):
            raise HTTPException(status_code=401, detail="Missing configuration fields")

        db.set_config(salt, nonce, encrypted_dek)
        return {"status": "success"}
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

@app.post("/api/write", status_code=201)
async def write(request: Request):
    try:
        body = await request.json()
        session_id = body.get("session_id")
        title_data = body.get("title")
        secret_data = body.get("secret")

        if not session_id or not title_data or not secret_data:
            raise HTTPException(status_code=400, detail="session_id, title and secret are required")

        parsed_uuid = db.check_uuid(session_id)
        if not parsed_uuid:
            raise HTTPException(status_code=400, detail="Invalid UUID")

        secret_dict = {
            "title": title_data,
            "secret": secret_data
        }

        db.insert_table(session_id=parsed_uuid, dict_secret=secret_dict)
        return {"status": "encrypted write success", "id": str(parsed_uuid)}

    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

@app.get("/api/read", status_code=200)
async def read(session_id: str):
    try:
        read_secret=db.get_secret_by_id(session_id)
        return {"status": "read table", "result": read_secret}
    except Exception as error:
        raise HTTPException(status_code=404, detail=str(error))

@app.get("/api/show", status_code=200)
async def show():
    try:
        show_list=db.show_table()
        return {"status": "show table", "result": show_list}
    except Exception as error:
        raise HTTPException(status_code=404, detail=str(error))

@app.put("/api/update", status_code=200)
async def update(session_id: str, title: str, secret: str):
    try:
        secret_dict = {
            "title": title,
            "secret": secret
        }
        update_result=db.update_by_id(uuid_code=session_id, dict_secret=secret_dict)
        return {"status": "update secret", "result": update_result}
    except Exception as error:
        raise HTTPException(status_code=404, detail=str(error))

@app.delete("/api/delete", status_code=200)
async def delete(session_id: str):
    try:
        delete_result=db.delete_by_id(uuid_code=session_id)
        return {"status": "deleted", "result": delete_result}
    except Exception as error:
        raise HTTPException(status_code=404, detail=str(error))

@app.post("/api/dump", status_code=200)
async def dump(backup_dir: str="."):
    try:
        db.backup(backup_dir=backup_dir)
        return {"status": "DUMP", "result":True}
    except FileNotFoundError:
        error_msg = "Ошибка: утилита pg_dump не найдена. Убедитесь, что PostgreSQL клиент установлен и доступен в PATH."
        print(error_msg)
        raise HTTPException(status_code=500, detail=error_msg)

@app.post("/api/restore", status_code=200)
async def restore(path: str):
    try:
        db.restore(path)
        return {"status": "RESTORED", "result": True}
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))