# Second Brain

A lightweight command-line note-taking app built with Python and SQLite. It supports tags, interactive editing, and bidirectional wikilinks between notes.

## Features

- Create, view, search, edit, and delete notes locally in SQLite
- Organize notes with reusable tags and filter listings by tag
- Link notes using `[[id]]` wikilinks with automatic backlink tracking
- Interactive single-line and multiline editing powered by `prompt_toolkit`
- Automatic database initialization on first run (no setup script required)

## Requirements

- Python 3.10+
- `prompt-toolkit` (installed via `requirements.txt`)

## Installation

```bash
git clone https://github.com/Kaysran-Will/Second-Brain.git
cd Second-Brain
pip install -r requirements.txt
```

Your local database (`second_brain.db`) is created automatically the first time you run any command. It is listed in `.gitignore` so your private notes stay local.

## Usage

Run all commands through `brain.py`:

```bash
python brain.py <command> [options]
```

### Note Commands

| Command | Description | Example |
| --- | --- | --- |
| `add` | Create a new note (titles must be unique) | `python brain.py add --title "Python Tips" --content "Use pathlib for paths."` |
| `list` | List all notes, optionally filtered by tag | `python brain.py list` or `python brain.py list --tag python` |
| `view` | View a full note and its links by ID or title | `python brain.py view --id 1` or `python brain.py view --name "Python"` |
| `search` | Search notes by ID or title substring | `python brain.py search --name "Tips"` or `python brain.py search --id 1` |
| `edit` | Edit note content (or title with `--title`) | `python brain.py edit --id 1` or `python brain.py edit --id 1 --title` |
| `delete` | Delete a note and its associated links/tags | `python brain.py delete --id 1` |

When using `edit`, you can also search by title instead of ID:

```bash
python brain.py edit --note "Python"
```

In the interactive editor, press `Ctrl+S` to save and exit.

### Tag Commands

Tags must be created before they can be assigned to a note.

| Command | Description | Example |
| --- | --- | --- |
| `addTag` | Create a new tag | `python brain.py addTag --name python` |
| `listTags` | List all tags with their IDs | `python brain.py listTags` |
| `assignTag` | Assign one or more tags to a note | `python brain.py assignTag --note_id 1 --tag_name python cli` |
| `removeTag` | Remove a tag from a note | `python brain.py removeTag --note_id 1 --tag_id 1` |
| `deleteTag` | Delete a tag completely | `python brain.py deleteTag --tag_id 1` |

`assignTag` accepts both space-separated and comma-separated tag names (for example: `--tag_name python,cli notes`).

### Linking Notes (Wikilinks)

Reference another note by putting its ID inside double square brackets anywhere in the note content:

```bash
python brain.py add --title "CLI Project" --content "Built using tips from [[1]]."
```

- `add` and `edit` automatically sync references and report unresolved IDs.
- `view` shows both outgoing links (`References`) and incoming links (`Referenced by`).
- `list` displays connected references alongside each note.
- Deleting a note automatically removes references pointing to or from it.

## Project Structure

- `brain.py`: CLI entry point and interactive prompts
- `db.py`: SQLite schema, CRUD operations, tag management, and wikilink syncing
- `requirements.txt`: Python dependencies
- `test.py`: Standalone Sixel graphics experiment (requires `Pillow`, not used by the CLI)
- `second_brain.db`: Local SQLite database (auto-generated on first run, gitignored)
