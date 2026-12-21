import argparse
import os
import db
from prompt_toolkit import prompt
from prompt_toolkit.key_binding import KeyBindings
parser = argparse.ArgumentParser()
subparsers = parser.add_subparsers(
    dest = "command",
    required = True
)

cd_parser = subparsers.add_parser("cd")
cd_parser.add_argument("path")

add_parser = subparsers.add_parser("add")
add_parser.add_argument("--title",type=str, required=True)
add_parser.add_argument("--content",type=str, required=True)

addTag_parser = subparsers.add_parser("addTag")
addTag_parser.add_argument("--name", type=str, required=True)

deleteTag_parser = subparsers.add_parser("deleteTag")
deleteTag_parser.add_argument("--tag_id", type=int, required=True)

list_parser = subparsers.add_parser("list")
list_parser.add_argument("--tag")

search_parser = subparsers.add_parser("search")
group = search_parser.add_mutually_exclusive_group(required=True)
group.add_argument("--name", type = str)
group.add_argument("--id", type = int)

view_parser = subparsers.add_parser("view")
group1 = view_parser.add_mutually_exclusive_group(required=True)
group1.add_argument("--id", type = int)
group1.add_argument("--name", type = str)

delete_parser = subparsers.add_parser("delete")
delete_parser.add_argument("--id", type = int, required=True)

edit_parser = subparsers.add_parser("edit")
group2 = edit_parser.add_mutually_exclusive_group(required=True)
group2.add_argument("--note", type = str)
group2.add_argument("--id", type = int)
edit_parser.add_argument("--title", action="store_true")

assignTag_parser = subparsers.add_parser("assignTag")
assignTag_parser.add_argument("--note_id", type = int, required=True)
assignTag_parser.add_argument("--tag_name", type = str, nargs="+", required=True)

removeTag_parser = subparsers.add_parser("removeTag")
removeTag_parser.add_argument("--note_id", type = int,required=True)
removeTag_parser.add_argument("--tag_id", type = int,required=True)

listTags_parser = subparsers.add_parser("listTags")

args = parser.parse_args()
db.initialise_table()

kb = KeyBindings()
@kb.add("c-s")
def _(event):
    event.current_buffer.validate_and_handle()
def format_preview(content, limit=60):
    single_line = " ".join(content.split())
    if len(single_line) > limit:
        return single_line[:limit - 3] + "..."
    return single_line


def print_note_row(note, show_created=False, references=None):
    print(f"  [{note['id']}] {note['title']}")
    if show_created:
        print(f"      Created    : {note['created_at']}  |  Updated : {note['updated_at']}")
    if "tags" in note.keys() and note["tags"]:
        print(f"      Tags       : {note['tags']}")
    if references:
        prefix = "      References : "
        indent = " " * len(prefix)
        for idx, (ref_id, ref_title) in enumerate(references):
            line_prefix = prefix if idx == 0 else indent
            print(f"{line_prefix}[{ref_id}] {format_preview(ref_title, limit=25)}")
    print(f"      Preview    : {format_preview(note['content'], limit=70)}")
    print()


def print_link_summary(note_id, content):
    refs = db.get_note_references(note_id)
    if refs["outgoing"]:
        linked = ", ".join(f"[{r['id']}] {r['title']}" for r in refs["outgoing"])
        print(f"Linked to: {linked}")
    unresolved = db.find_unresolved_links(content, exclude_note_id=note_id)
    if unresolved:
        print(f"Unresolved links (no matching note): {', '.join(str(i) for i in unresolved)}")


def display_note(note):
    print(f"\n[{note['id']}] {note['title']}\n")
    print(note["content"])
    refs = db.get_note_references(note["id"])
    if refs["outgoing"]:
        print("\nReferences:")
        for ref in refs["outgoing"]:
            print(f"  -> [{ref['id']}] {ref['title']}")
    if refs["incoming"]:
        print("\nReferenced by:")
        for ref in refs["incoming"]:
            print(f"  <- [{ref['id']}] {ref['title']}")


def edit_note(note, edit_title=False):
    if edit_title:
        new_title = prompt("Edit title: ", default=note["title"], key_bindings=kb)
        updated_note_id = db.update_notes(newTitle=new_title, note_id=note["id"])
        if updated_note_id is None:
            print(f"Update unsuccessful: a note titled '{new_title}' may already exist.")
        else:
            print(f"Note {updated_note_id} updated successfully.")
    else:
        new_content = prompt("Edit: ", default=note["content"], multiline=True, key_bindings=kb)
        updated_note_id = db.update_notes(newContent=new_content, note_id=note["id"])
        if updated_note_id is None:
            print(f"No note found with ID {note['id']}.")
        else:
            print(f"Note {updated_note_id} updated successfully.")
            print_link_summary(updated_note_id, new_content)


if args.command == "cd":
    if os.path.isdir(args.path):
        os.chdir(args.path)
        print(f"Current directory: {os.getcwd()}")
    else:
        print("Invalid path. Please check the directory and try again.")

if args.command == "add":
    insert_id = db.insert_note(args.title,args.content)
    if insert_id is None:
        print(f"Note addition unsuccessful: a note titled '{args.title}' already exists.")
    else:
        print(f"Note added successfully (ID: {insert_id}).")
        print_link_summary(insert_id, args.content)

if args.command == "delete":
    deleted_id = db.delete_note(args.id)
    if(deleted_id is None): print("Deletion unsuccessful")
    else: print(f"Deleted note with ID: {deleted_id}.")

if args.command == "list":
    records = db.list_notes(tag=args.tag)
    refs_map = db.get_connected_references_map()
    if args.tag is not None:
        if not records:
            print(f"No notes found with tag '{args.tag}'.")
        else:
            print(f"\nNotes tagged with '{args.tag}':\n")
            for i in records:
                print_note_row(i, show_created=True, references=refs_map.get(i["id"]))
    else:
        print(f"\nYour Notes ({len(records)}):\n")
        for i in records:
            print_note_row(i, show_created=True, references=refs_map.get(i["id"]))

if args.command == "search":
    if(args.name is not None):
        records = db.search_notes(name = args.name)
        print(f"\nSearch results for '{args.name}' ({len(records)}):\n")
        for i in records:
            print_note_row(i)
    else:
        records = db.search_notes(note_id = args.id)
        print(f"\nSearch results for ID {args.id} ({len(records)}):\n")
        for i in records:
            print_note_row(i)

if args.command == "edit":
    if args.id is not None:
        notes_list = db.search_notes(note_id = args.id)
        if not notes_list:
            print(f"No note found with ID {args.id}.")
        else:
            edit_note(notes_list[0], edit_title=args.title)
    else:
        notes_list = db.search_notes(name = args.note)
        if not notes_list:
            print(f"No notes found matching '{args.note}'.")
        else:
            print(f"\nMatching notes for '{args.note}':")
            for i in notes_list:
                print_note_row(i)
            try:
                required_id = int(prompt("Select id: "))
            except ValueError:
                print("Invalid ID.")
                required_id = None

            if required_id is not None:
                #Binary search for the new id(Yes, seriously)
                low = 0
                high = len(notes_list) - 1
                target_note = None
                while low<=high:
                    mid = low + (high-low) // 2
                    if notes_list[mid]["id"] == required_id:
                        target_note = notes_list[mid]
                        break
                    if notes_list[mid]["id"]< required_id:
                        low = mid+1
                    else:
                        high = mid-1
                if target_note is None:
                    print(f"Note ID {required_id} was not found in the search results.")
                else:
                    edit_note(target_note, edit_title=args.title)
        

if args.command == "addTag":
    tag_id = db.insert_tag(args.name)
    if(tag_id is None): print("Tag addition unsuccessful")
    else: print(f"Tag '{args.name}' created with ID: {tag_id}.")

if args.command == "deleteTag":
    deleted_tag_id = db.delete_tag(args.tag_id)
    if(deleted_tag_id is None): print("Deletion of tag unsuccessful")
    else: print(f"Deleted tag with ID: {deleted_tag_id}.")
if args.command == "assignTag":
    tag_names = [part.strip() for raw in args.tag_name for part in raw.split(",") if part.strip()]
    if not tag_names:
        print("Assignment unsuccessful: no valid tag names provided.")
    else:
        for tag_name in tag_names:
            assigned_info = db.assign_tag(args.note_id, tag_name)
            if assigned_info is None:
                print(f"Assignment unsuccessful for tag '{tag_name}'.")
            else:
                print(f"Assigned tag '{tag_name}' to note {assigned_info[0]}.")
if args.command == "removeTag":
    removed_info = db.remove_tag(args.note_id, args.tag_id)
    if removed_info is None: print("Removal unsuccessful")
    else: print(f"Removed tag {removed_info[1]} from note {removed_info[0]}.")
if args.command == "listTags":
    tags = db.listTags()
    if not tags:
        print("No tags found.")
    else:
        print("\nYour Tags:\n")
        for tag in tags:
            print(f"  [{tag['id']}] {tag['name']}")
        print()
if args.command == "view":
    if(args.id is not None):
        note_content = db.search_notes(note_id=args.id)
        if not note_content:
            print(f"No note found with ID {args.id}.")
        else:
            display_note(note_content[0])
    else:
        possible_list = db.search_notes(name=args.name)
        if not possible_list:
            print(f"No note found with Name: {args.name}.")
        else:
            print(f"\nMatching notes for '{args.name}':\n")
            for i in possible_list:
                print_note_row(i)
            try:
                required_id = int(prompt("Select the appropriate id from the list: "))
            except ValueError:
                print("Invalid ID.")
                required_id = None
            if required_id is not None:
                note_content = db.search_notes(note_id=required_id)
                if not note_content:
                    print(f"No note found with id: {required_id}.")
                else:
                    display_note(note_content[0])

        