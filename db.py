import re
import sqlite3
from pathlib import Path
DB_PATH = Path(__file__).with_name("second_brain.db")
def get_conn():
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    con.row_factory = sqlite3.Row
    return con
def initialise_table():
    con = get_conn()
    cur = con.cursor()
    cur.executescript("""CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL UNIQUE,
    content TEXT NOT NULL,
    created_at TEXT DEFAULT (strftime('%d/%m/%Y %H:%M:%S', 'now')),
    updated_at TEXT DEFAULT (strftime('%d/%m/%Y %H:%M:%S', 'now'))
    );

    CREATE UNIQUE INDEX IF NOT EXISTS idx_notes_title_unique ON notes(title);

    CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
    );

    CREATE TABLE IF NOT EXISTS note_tags (
    note_id INTEGER NOT NULL,
    tag_id INTEGER NOT NULL,

    PRIMARY KEY (note_id, tag_id),

    FOREIGN KEY (note_id)
        REFERENCES notes(id)
        ON DELETE CASCADE,

    FOREIGN KEY (tag_id)
        REFERENCES tags(id)
        ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS note_references (
    referenced_from INTEGER NOT NULL,
    referenced_to   INTEGER NOT NULL,

    PRIMARY KEY (referenced_from, referenced_to),
    CHECK (referenced_from != referenced_to),
    
    FOREIGN KEY (referenced_from) REFERENCES notes(id) ON DELETE CASCADE,
    FOREIGN KEY (referenced_to)   REFERENCES notes(id) ON DELETE CASCADE
    );

    CREATE INDEX IF NOT EXISTS idx_note_references_to ON note_references(referenced_to);

    UPDATE notes
    SET created_at = strftime('%d/%m/%Y %H:%M:%S', created_at)
    WHERE created_at LIKE '____-__-__%';

    UPDATE notes
    SET updated_at = strftime('%d/%m/%Y %H:%M:%S', updated_at)
    WHERE updated_at LIKE '____-__-__%';
    """
    )
    con.commit()
    with con:
        _sync_all_references(con)
    con.close()

from contextlib import closing

WIKILINK_RE = re.compile(r"\[\[\s*(\d+)\s*\]\]")


def extract_wikilinks(content):
    links = WIKILINK_RE.findall(content)
    ids = []
    seen = set()
    for raw in links:
        note_id = int(raw)
        if note_id not in seen:
            seen.add(note_id)
            ids.append(note_id)
    return ids


def _sync_all_references(con):
    con.execute("DELETE FROM note_references")
    notes = con.execute("SELECT id, content FROM notes").fetchall()
    existing_ids = {row["id"] for row in notes}

    edges = set()
    # Explicit [[id]] wikilinks (directed: note_id -> target_id)
    for row in notes:
        note_id = row["id"]
        for target_id in extract_wikilinks(row["content"]):
            if target_id != note_id and target_id in existing_ids:
                edges.add((note_id, target_id))

    # Shared-tag links (undirected: connect every pair sharing a tag)
    tag_rows = con.execute(
        """SELECT nt1.note_id AS a, nt2.note_id AS b
           FROM note_tags nt1
           JOIN note_tags nt2
             ON nt1.tag_id = nt2.tag_id AND nt1.note_id < nt2.note_id"""
    ).fetchall()
    for row in tag_rows:
        a, b = row["a"], row["b"]
        if (a, b) not in edges and (b, a) not in edges:
            edges.add((a, b))

    con.executemany(
        "INSERT OR IGNORE INTO note_references(referenced_from, referenced_to) VALUES (?, ?)",
        sorted(edges),
    )


def get_note_references(note_id):
    with closing(get_conn()) as con:
        with con:
            outgoing = con.execute(
                """SELECT n.id, n.title
                   FROM note_references nr
                   JOIN notes n ON nr.referenced_to = n.id
                   WHERE nr.referenced_from = ?
                   ORDER BY n.id ASC""",
                (note_id,),
            ).fetchall()
            incoming = con.execute(
                """SELECT n.id, n.title
                   FROM note_references nr
                   JOIN notes n ON nr.referenced_from = n.id
                   WHERE nr.referenced_to = ?
                   ORDER BY n.id ASC""",
                (note_id,),
            ).fetchall()
    return {"outgoing": outgoing, "incoming": incoming}


def get_connected_references_map():
    with closing(get_conn()) as con:
        with con:
            rows = con.execute(
                """SELECT nr.referenced_from AS note_id, n.id AS ref_id, n.title AS ref_title
                   FROM note_references nr
                   JOIN notes n ON nr.referenced_to = n.id
                   UNION
                   SELECT nr.referenced_to AS note_id, n.id AS ref_id, n.title AS ref_title
                   FROM note_references nr
                   JOIN notes n ON nr.referenced_from = n.id
                   ORDER BY note_id ASC, ref_id ASC"""
            ).fetchall()
    refs_map = {}
    for row in rows:
        refs_map.setdefault(row["note_id"], []).append((row["ref_id"], row["ref_title"]))
    return refs_map


def find_unresolved_links(content, exclude_note_id=None):
    ids = extract_wikilinks(content)
    if not ids:
        return []
    unresolved = []
    with closing(get_conn()) as con:
        with con:
            for target_id in ids:
                if target_id == exclude_note_id:
                    unresolved.append(target_id)
                    continue
                row = con.execute("SELECT id FROM notes WHERE id = ?", (target_id,)).fetchone()
                if row is None:
                    unresolved.append(target_id)
    return unresolved


def insert_note(title, content):
    with closing(get_conn()) as con:
        with con:
            try:
                cur = con.execute(
                    """INSERT INTO notes(title, content, created_at, updated_at)
                       VALUES (?, ?, strftime('%d/%m/%Y %H:%M:%S', 'now'), strftime('%d/%m/%Y %H:%M:%S', 'now'))""",
                    (title, content),
                )
                note_id = cur.lastrowid
            except sqlite3.IntegrityError:
                return None
            _sync_all_references(con)
    return note_id

def insert_tag(tag_name):
    with closing(get_conn()) as con:
        with con:
            try:
                cur = con.execute("INSERT INTO tags(name) VALUES (?)", (tag_name,))
                tag_id = cur.lastrowid
            except sqlite3.IntegrityError as e:
                return None
    return tag_id

def delete_note(note_id):
    with closing(get_conn()) as con:
        with con:
            cur = con.execute("DELETE FROM notes WHERE id = ?", (note_id,))
            if(cur.rowcount == 0): return None
            deleted_id = note_id
    return deleted_id
def delete_tag(tag_id):
    with closing(get_conn()) as con:
        with con:
            cur = con.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
            if cur.rowcount == 0:
                return None
            _sync_all_references(con)
            deleted_id = tag_id
    return deleted_id
def list_notes(tag=None):
    tags_subquery = """(SELECT GROUP_CONCAT(name, ', ')
        FROM (SELECT t2.name
              FROM note_tags nt2
              JOIN tags t2 ON nt2.tag_id = t2.id
              WHERE nt2.note_id = n.id
              ORDER BY t2.name ASC)) AS tags"""
    created_order = (
        "substr(n.created_at, 7, 4) || substr(n.created_at, 4, 2) || "
        "substr(n.created_at, 1, 2) || substr(n.created_at, 11)"
    )
    with closing(get_conn()) as con:
        with con:
            if tag is not None:
                cur = con.execute(
                    f"""SELECT n.*, {tags_subquery}
                        FROM notes n
                        JOIN note_tags nt ON n.id = nt.note_id
                        JOIN tags t ON nt.tag_id = t.id
                        WHERE t.name = ?
                        ORDER BY {created_order} DESC, n.id DESC""",
                    (tag,),
                )
            else:
                cur = con.execute(
                    f"""SELECT n.*, {tags_subquery}
                        FROM notes n
                        ORDER BY {created_order} DESC, n.id DESC"""
                )
            records = cur.fetchall()
    return records
def search_notes(note_id=None, name=None):
    if note_id is not None:
        with closing(get_conn()) as con:
                    with con:
                        cur = con.execute ("SELECT * FROM notes WHERE id = ? ORDER BY id ASC", (note_id,))
                        records = cur.fetchall()
        return records
    elif name is not None:
        with closing(get_conn()) as con:
                            with con:
                                cur = con.execute ("SELECT * FROM notes WHERE title LIKE ? ORDER BY id ASC", (f"%{name}%",))
                                records = cur.fetchall()
        return records
def update_notes(newContent=None, note_id=None, newTitle=None):
    if note_id is None or (newContent is None and newTitle is None):
        return None
    fields = []
    params = []
    if newTitle is not None:
        fields.append("title = ?")
        params.append(newTitle)
    if newContent is not None:
        fields.append("content = ?")
        params.append(newContent)
    fields.append("updated_at = strftime('%d/%m/%Y %H:%M:%S', 'now')")
    params.append(note_id)
    query = f"UPDATE notes SET {', '.join(fields)} WHERE id = ?"
    with closing(get_conn()) as con:
        with con:
            try:
                cur = con.execute(query, params)
            except sqlite3.IntegrityError:
                return None
            if cur.rowcount == 0:
                return None
            if newContent is not None:
                _sync_all_references(con)
    return note_id
def remove_tag(note_id, tag_id):
    with closing(get_conn()) as con:
        with con:
            cur = con.execute("DELETE FROM note_tags WHERE note_id = ? AND tag_id = ?", (note_id, tag_id))
            if cur.rowcount == 0:
                return None
            _sync_all_references(con)
            deleted_id = (note_id, tag_id)
    return deleted_id
def assign_tag(note_id, tag_name):
    with closing(get_conn()) as con:
        with con:
            cur = con.execute("SELECT id FROM tags WHERE name = ?", (tag_name,))
            row = cur.fetchone()
            if row is None:
                return None
            tag_id = row["id"]
            try:
                con.execute("INSERT INTO note_tags(note_id, tag_id) VALUES(?,?)", (note_id, tag_id))
                insert_id = (note_id, tag_id)
            except sqlite3.IntegrityError:
                return None
            _sync_all_references(con)
    return insert_id
def listTags():
    with closing(get_conn()) as con:
        with con:
            cur = con.execute("SELECT * FROM tags ORDER BY id ASC")
            records = cur.fetchall()
    return records

