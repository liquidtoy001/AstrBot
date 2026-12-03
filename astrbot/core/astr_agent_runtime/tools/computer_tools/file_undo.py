"""Change preview and single-file undo for ChatUI file write/edit tools.

Only used for the local computer runtime on the webchat platform. Before a
write or edit the file tool captures the current bytes; after it succeeds the
change is recorded in a journal under the AstrBot data directory (outside any
workspace) and a bounded preview is returned as the tool's structured content,
which reaches the ChatUI tool call card but not the model context.
Undo is allowed only for the identity that made the change (a dashboard user,
or an API key for Open API chats), and restores the captured bytes only if
the file is still the same regular file (no symlink, same real path) with the
recorded after-state; it writes through a temporary file and an atomic
replace, and fails closed otherwise. Tool writes and undo of the same file run
under one lock per real path, so a record always describes its own write and
is consumed by at most one undo. File I/O runs in worker threads.

The journal keeps the full previous content (base64), so it holds at most
MAX_JOURNAL_ENTRIES x MAX_SNAPSHOT_BYTES of snapshots: about 35 MB on disk in
the worst case (50 entries of 512 KB), usually far less.
"""

from __future__ import annotations

import asyncio
import base64
import difflib
import hashlib
import json
import os
import re
import tempfile
import time
import uuid
import weakref
from pathlib import Path

import mcp

from astrbot import logger
from astrbot.core.utils.astrbot_path import get_astrbot_data_path

MAX_SNAPSHOT_BYTES = 512 * 1024
"""Files larger than this (before or after) get no preview and no undo."""
MAX_PREVIEW_LINES = 40
"""Maximum removed and maximum added lines shown, over all changed blocks."""
MAX_PREVIEW_LINE_CHARS = 500
"""Longer preview lines are cut, so a minified file stays small in history."""
MAX_JOURNAL_ENTRIES = 50
"""Oldest journal entries beyond this count are pruned."""

_CHANGE_ID_RE = re.compile(r"^[0-9a-f]{32}$")
# Snapshot markers: the file did not exist yet, or no snapshot could be taken
# (the value doubles as the preview's ``reason``).
_MISSING = "missing"
_TOO_LARGE = "too_large"
_UNREADABLE = "unreadable"

# Real path (case-normalized) -> lock shared by tool writes and undo of it.
# On a case-insensitive macOS volume two spellings of one file get two locks.
_path_locks: weakref.WeakValueDictionary[str, asyncio.Lock] = (
    weakref.WeakValueDictionary()
)


def _journal_dir() -> Path:
    return Path(get_astrbot_data_path()) / "chatui_file_undo"


def _read_capped(path: Path) -> bytes:
    # One byte over the limit is enough to tell "too large".
    with path.open("rb") as file:
        return file.read(MAX_SNAPSHOT_BYTES + 1)


def path_lock(path: str) -> asyncio.Lock:
    """Return the lock that serializes tool writes and undo of one file.

    Args:
        path: Path of the file; links and case are normalized.

    Returns:
        The same lock for every path naming the same real file.
    """
    key = os.path.normcase(os.path.realpath(path))
    lock = _path_locks.get(key)
    if lock is None:
        lock = _path_locks[key] = asyncio.Lock()
    return lock


def snapshot_before(path: str) -> bytes | str:
    """Capture a file's bytes before the tool changes it.

    Args:
        path: Absolute, resolved local path the tool is about to write.

    Returns:
        The file bytes, ``"missing"`` if the file does not exist yet, or
        ``"too_large"`` / ``"unreadable"`` (not a regular file, or a read
        error) when no snapshot can be taken, which disables preview and undo
        for this call.
    """
    target = Path(path)
    try:
        if target.is_symlink():
            return _UNREADABLE
        if not target.exists():
            return _MISSING
        if not target.is_file():
            return _UNREADABLE
        data = _read_capped(target)
        return _TOO_LARGE if len(data) > MAX_SNAPSHOT_BYTES else data
    except OSError:
        return _UNREADABLE


def record_change(
    path: str,
    before: bytes | str,
    owner: str,
    conversation: str,
    workspace: str | Path | None = None,
) -> dict:
    """Journal a completed write/edit and build its ChatUI preview.

    Args:
        path: Absolute local path that was written.
        before: Value returned by :func:`snapshot_before` for this path.
        owner: Sender ID (dashboard username or API key identity).
        conversation: WebChat session ID (``webchat!<user>!<conversation>``).
        workspace: The conversation's workspace root, if known.

    Returns:
        Preview dict for the tool call card. Its ``path`` is relative to
        ``workspace`` when the file is inside it, otherwise absolute (the
        tool's text result shows the absolute path anyway). ``hunks`` lists
        the changed blocks (``start_line`` in the old file, ``removed`` and
        ``added`` lines), bounded by MAX_PREVIEW_LINES per side in total and
        MAX_PREVIEW_LINE_CHARS per line, with ``truncated`` set when anything
        was cut. ``undoable`` is False with a ``reason`` (``too_large``,
        ``unreadable`` or ``binary``) when no undo was recorded.
    """
    display_path = path
    try:
        if workspace:
            display_path = (
                Path(path).resolve().relative_to(Path(workspace).resolve()).as_posix()
            )
    except (OSError, ValueError):
        pass
    meta: dict = {
        "path": display_path,
        "created": before == _MISSING,
        "undoable": False,
    }
    if before in (_TOO_LARGE, _UNREADABLE):
        meta["reason"] = before
        return meta
    try:
        if Path(path).is_symlink():
            raise OSError("symlink")
        after = _read_capped(Path(path))
        real_path = str(Path(path).resolve(strict=True))
    except OSError:
        meta["reason"] = "unreadable"
        return meta
    if len(after) > MAX_SNAPSHOT_BYTES:
        meta["reason"] = _TOO_LARGE
        return meta
    before_bytes = b"" if before == _MISSING else before
    try:
        before_lines = before_bytes.decode("utf-8").splitlines()
        after_lines = after.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        meta["reason"] = "binary"
        return meta

    # Strip the common leading and trailing lines first: SequenceMatcher is
    # slow on long runs of repeated lines, and most edits touch a small region.
    start = 0
    while (
        start < min(len(before_lines), len(after_lines))
        and before_lines[start] == after_lines[start]
    ):
        start += 1
    end = 0
    while (
        end < min(len(before_lines), len(after_lines)) - start
        and before_lines[-1 - end] == after_lines[-1 - end]
    ):
        end += 1
    old = before_lines[start : len(before_lines) - end]
    new = after_lines[start : len(after_lines) - end]
    # Count every changed block; show blocks until each side has used its
    # MAX_PREVIEW_LINES, and cut very long lines.
    hunks = []
    removed_count = added_count = shown_removed = shown_added = 0
    truncated = False
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new).get_opcodes():
        if tag == "equal":
            continue
        removed_count += i2 - i1
        added_count += j2 - j1
        removed = old[i1:i2][: MAX_PREVIEW_LINES - shown_removed]
        added = new[j1:j2][: MAX_PREVIEW_LINES - shown_added]
        shown_removed += len(removed)
        shown_added += len(added)
        if any(len(line) > MAX_PREVIEW_LINE_CHARS for line in removed + added):
            truncated = True
        if removed or added:
            hunks.append(
                {
                    "start_line": start + i1 + 1,
                    "removed": [line[:MAX_PREVIEW_LINE_CHARS] for line in removed],
                    "added": [line[:MAX_PREVIEW_LINE_CHARS] for line in added],
                }
            )
    meta.update(
        hunks=hunks,
        removed_count=removed_count,
        added_count=added_count,
        truncated=truncated
        or removed_count > shown_removed
        or added_count > shown_added,
    )

    change_id = uuid.uuid4().hex
    journal = _journal_dir()
    journal.mkdir(parents=True, exist_ok=True)
    (journal / f"{change_id}.json").write_text(
        json.dumps(
            {
                "path": path,
                "real_path": real_path,
                "owner": owner,
                "conversation": conversation,
                "before": None
                if before == _MISSING
                else base64.b64encode(before_bytes).decode("ascii"),
                "after_sha256": hashlib.sha256(after).hexdigest(),
                "created_at": time.time(),
            }
        ),
        encoding="utf-8",
    )
    try:
        entries = sorted(journal.glob("*.json"), key=lambda p: p.stat().st_mtime)
        for stale in entries[:-MAX_JOURNAL_ENTRIES]:
            stale.unlink(missing_ok=True)
    except OSError:
        # Another session pruned or undid an entry meanwhile; prune next time.
        pass
    meta.update(change_id=change_id, undoable=True)
    return meta


async def chatui_tool_result(message: str, event, path: str, before, workspace=None):
    """Record a completed write/edit and attach its preview for ChatUI.

    The preview is structured content, which reaches the ChatUI tool call card
    but not the model; the model only sees ``message``.

    Args:
        message: The tool's text result.
        event: The event the tool call runs with.
        path: Absolute local path that was written.
        before: Value returned by :func:`snapshot_before`.
        workspace: The conversation's workspace root, for the display path.

    Returns:
        A tool result with the preview, or ``message`` if recording failed.
    """
    try:
        change = await asyncio.to_thread(
            record_change,
            path,
            before,
            owner=event.get_sender_id(),
            conversation=event.session_id,
            workspace=workspace,
        )
        return mcp.types.CallToolResult(
            content=[mcp.types.TextContent(type="text", text=message)],
            structuredContent={"file_change": change},
        )
    except Exception as exc:
        logger.warning(f"Failed to record file change for undo: {exc}")
        return message


def clear_conversation_changes(username: str, conversation: str) -> None:
    """Remove undo snapshots belonging to a deleted conversation.

    Args:
        username: Authenticated owner of the conversation.
        conversation: Exact WebChat session identity to remove.
    """
    for entry_path in _journal_dir().glob("*.json"):
        if entry_path.is_symlink():
            continue
        try:
            entry = json.loads(entry_path.read_text(encoding="utf-8"))
            if (
                isinstance(entry, dict)
                and entry.get("owner") == username
                and entry.get("conversation") == conversation
            ):
                entry_path.unlink(missing_ok=True)
        except (OSError, ValueError):
            continue


def _restore(entry_path: Path, entry: dict) -> str | None:
    """Restore one journaled change; called under the file's lock.

    Args:
        entry_path: The journal file, removed once the restore succeeds.
        entry: Its parsed content.

    Returns:
        None on success, otherwise the refusal reason (see undo_change).
    """
    # Another undo of this record may have finished while we waited.
    if not entry_path.exists():
        return "not_found"
    target = Path(entry["path"])
    try:
        # A symlink or a different real path means the file was replaced.
        if target.is_symlink() or str(target.resolve(strict=True)) != entry.get(
            "real_path"
        ):
            return "replaced"
        current = _read_capped(target) if target.is_file() else None
    except OSError:
        current = None
    if current is None or hashlib.sha256(current).hexdigest() != entry["after_sha256"]:
        return "changed"
    try:
        if entry["before"] is None:
            target.unlink()
        else:
            # Write a sibling temp file, then replace atomically: os.replace
            # swaps the directory entry and never writes through a link.
            fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".undo-")
            try:
                with os.fdopen(fd, "wb") as tmp:
                    tmp.write(base64.b64decode(entry["before"]))
                os.chmod(tmp_name, target.stat().st_mode & 0o7777)
                os.replace(tmp_name, target)
            except BaseException:
                Path(tmp_name).unlink(missing_ok=True)
                raise
    except OSError as exc:
        logger.warning(f"Undo of {target} failed: {exc}")
        return "failed"
    entry_path.unlink(missing_ok=True)
    return None


async def undo_change(change_id: str, username: str) -> str | None:
    """Restore a file to its state before a recorded change.

    Args:
        change_id: Journal id from the preview.
        username: Authenticated identity asking for the undo.

    Returns:
        None when the file was restored (or a file the change created was
        deleted), otherwise a stable refusal reason: ``not_found`` (unknown or
        already used record), ``not_owner``, ``replaced`` (moved, replaced or
        now a link), ``changed`` (the content differs from what the change
        wrote) or ``failed`` (the restore itself failed).
    """
    if not _CHANGE_ID_RE.match(change_id or ""):
        return "not_found"
    entry_path = _journal_dir() / f"{change_id}.json"
    try:
        entry = json.loads(
            await asyncio.to_thread(entry_path.read_text, encoding="utf-8")
        )
    except (OSError, ValueError):
        return "not_found"
    if (
        not username
        or entry.get("owner") != username
        or not str(entry.get("conversation") or "").startswith(f"webchat!{username}!")
    ):
        return "not_owner"
    async with path_lock(entry.get("real_path") or entry["path"]):
        return await asyncio.to_thread(_restore, entry_path, entry)
