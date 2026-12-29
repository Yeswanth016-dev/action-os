"""Notes and folders in the local workspace."""
import json
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import ConfigDict, Field, field_validator

from .main import UserRequest, database, utc_now

router = APIRouter()
UserId = Annotated[str, Query(min_length=1, max_length=128)]


class FolderSave(UserRequest):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=100)


class NoteSave(UserRequest):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(default="", max_length=50000)
    folder_id: int | None = Field(default=None, gt=0)
    pinned: bool = False
    archived: bool = False
    tags: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default_factory=list, max_length=20)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value):
        if not value.strip():
            raise ValueError("Title cannot be blank")
        return value.strip()


def note_row(row):
    return {**{k:v for k,v in dict(row).items() if k != "tags_json"}, "pinned": bool(row["pinned"]),
            "archived": bool(row["archived"]), "tags": json.loads(row["tags_json"])}


def check_folder(connection, folder_id, user_id):
    if folder_id is not None and not connection.execute(
        "SELECT id FROM os_note_folders WHERE id = ? AND user_id = ?", (folder_id, user_id),
    ).fetchone():
        raise HTTPException(404, "Folder not found")


@router.get("/api/workspace")
def workspace(user_id: UserId):
    with database() as connection:
        folders = connection.execute(
            "SELECT * FROM os_note_folders WHERE user_id = ? ORDER BY title, id", (user_id,),
        ).fetchall()
        notes = connection.execute(
            "SELECT * FROM os_notes WHERE user_id = ? ORDER BY pinned DESC, updated_at DESC, id DESC", (user_id,),
        ).fetchall()
    return {"folders": [dict(row) for row in folders], "notes": [note_row(row) for row in notes]}


@router.post("/api/workspace/folders", status_code=201)
def create_folder(request: FolderSave):
    with database() as connection:
        cursor = connection.execute(
            "INSERT INTO os_note_folders (user_id, title, created_at) VALUES (?, ?, ?)",
            (request.user_id, request.title, utc_now()),
        )
        return dict(connection.execute("SELECT * FROM os_note_folders WHERE id = ?", (cursor.lastrowid,)).fetchone())


@router.put("/api/workspace/folders/{folder_id}")
def update_folder(folder_id: int, request: FolderSave):
    with database() as connection:
        cursor = connection.execute("UPDATE os_note_folders SET title = ? WHERE id = ? AND user_id = ?",
                                    (request.title, folder_id, request.user_id))
        if not cursor.rowcount:
            raise HTTPException(404, "Folder not found")
        return dict(connection.execute("SELECT * FROM os_note_folders WHERE id = ?", (folder_id,)).fetchone())


@router.delete("/api/workspace/folders/{folder_id}")
def delete_folder(folder_id: int, user_id: UserId):
    with database() as connection:
        cursor = connection.execute("DELETE FROM os_note_folders WHERE id = ? AND user_id = ?", (folder_id, user_id))
        if not cursor.rowcount:
            raise HTTPException(404, "Folder not found")
    return {"deleted": True}


@router.post("/api/workspace/notes", status_code=201)
def create_note(request: NoteSave):
    with database() as connection:
        check_folder(connection, request.folder_id, request.user_id)
        now = utc_now()
        cursor = connection.execute(
            """INSERT INTO os_notes (user_id, folder_id, title, content, pinned, created_at, updated_at, archived, tags_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (request.user_id, request.folder_id, request.title, request.content, request.pinned, now, now, request.archived, json.dumps(request.tags)),
        )
        return note_row(connection.execute("SELECT * FROM os_notes WHERE id = ?", (cursor.lastrowid,)).fetchone())


@router.put("/api/workspace/notes/{note_id}")
def update_note(note_id: int, request: NoteSave):
    with database() as connection:
        check_folder(connection, request.folder_id, request.user_id)
        cursor = connection.execute(
            """UPDATE os_notes SET folder_id = ?, title = ?, content = ?, pinned = ?, updated_at = ?, archived = ?, tags_json = ?
            WHERE id = ? AND user_id = ?""",
            (request.folder_id, request.title, request.content, request.pinned, utc_now(), request.archived, json.dumps(request.tags), note_id, request.user_id),
        )
        if not cursor.rowcount:
            raise HTTPException(404, "Note not found")
        return note_row(connection.execute("SELECT * FROM os_notes WHERE id = ?", (note_id,)).fetchone())


@router.delete("/api/workspace/notes/{note_id}")
def delete_note(note_id: int, user_id: UserId):
    with database() as connection:
        cursor = connection.execute("DELETE FROM os_notes WHERE id = ? AND user_id = ?", (note_id, user_id))
        if not cursor.rowcount:
            raise HTTPException(404, "Note not found")
    return {"deleted": True}
