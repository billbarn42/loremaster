import os
import argparse
import json
import frontmatter
from pathlib import Path
from src.drive_uploader import authenticate, upload_tree, save_mapping
from src.markdown_parser import find_wikilinks, find_links, is_local_path
from src.notion_client import NotionClient
from src.note_type_mapper import detect_note_type, map_frontmatter_to_properties
from src.checkpoint import Checkpoint


def scan_notes(vault_root: Path):
    notes = []
    for p in vault_root.rglob('*.md'):
        notes.append(p)
    return notes


def build_note_key(path: Path, vault_root: Path):
    return str(path.relative_to(vault_root).with_suffix(''))


def create_notion_pages(notion: NotionClient, root_page_id: str, notes, vault_root: Path, checkpoint: Checkpoint):
    mapping = {}
    # Build folder pages first so we can attach notes under them
    folder_paths = set()
    for note in notes:
        rel_parent = note.parent.relative_to(vault_root)
        folder_paths.add(str(rel_parent))

    # create folder pages in order of depth
    folder_map = {}
    # ensure root path representation for notes in vault root
    if '' in folder_paths:
        folder_paths.remove('')
    sorted_folders = sorted(folder_paths, key=lambda p: len(Path(p).parts))
    for folder in sorted_folders:
        parts = Path(folder).parts
        parent_page = root_page_id
        accum = []
        for part in parts:
            accum.append(part)
            accum_key = '/'.join(accum)
            
            # Check if folder already exists in checkpoint
            existing_id = checkpoint.get_folder(accum_key)
            if existing_id:
                folder_map[accum_key] = {'id': existing_id}
                parent_page = existing_id
                print(f"Reusing folder page {accum_key} -> {existing_id}")
                continue
            
            res = notion.create_page(parent_page, part)
            page_id = res['id']
            page_url = res.get('url')
            folder_map[accum_key] = {'id': page_id, 'url': page_url}
            checkpoint.add_folder(accum_key, page_id)
            parent_page = page_id
            print(f"Created folder page {accum_key} -> {page_id}")

    # Now create or update note pages under their folder page (or root)
    for note in notes:
        title = note.stem
        rel_parent = note.parent.relative_to(vault_root)
        parent_key = str(rel_parent) if str(rel_parent) != '.' else ''
        parent_entry = folder_map.get(parent_key)
        parent_id = parent_entry['id'] if parent_entry else root_page_id
        
        # Extract frontmatter and detect note type
        try:
            with open(note, 'r', encoding='utf-8') as f:
                post = frontmatter.load(f)
                fm = post.metadata
        except Exception as e:
            print(f"Warning: could not parse frontmatter for {note}: {e}")
            fm = {}
        
        # Detect note type and map properties
        note_type = detect_note_type(note, vault_root)
        notion_properties = map_frontmatter_to_properties(note_type, fm)
        
        key = build_note_key(note, vault_root)
        
        # Check if note already imported
        existing_entry = checkpoint.get_note(key)
        if existing_entry:
            # Update existing page
            page_id = existing_entry['notion_page_id']
            page_url = existing_entry.get('notion_url')
            if notion_properties:
                try:
                    notion.update_page_properties(page_id, notion_properties)
                    print(f"Updated Notion page {page_id} for note {note}")
                except Exception as e:
                    print(f"Warning: could not update properties for {note}: {e}")
        else:
            # Create new page
            res = notion.create_page(parent_id, title, properties=notion_properties)
            page_id = res['id']
            page_url = res.get('url')
            checkpoint.add_note(key, page_id, page_url)
            print(f"Created Notion page for {note} -> {page_id} (parent {parent_id})")
        
        mapping[key] = {'id': page_id, 'url': page_url}
        mapping[note.stem] = {'id': page_id, 'url': page_url}
    
    checkpoint.save()
    return mapping


def replace_wikilinks_in_note(text: str, mapping: dict):
    # naive replacement: [[Page]] -> full URL if mapped
    import re
    def repl(m):
        key = m.group(1).strip()
        if key in mapping:
            return mapping[key]
        return m.group(0)
    return re.sub(r"\[\[([^|\]]+)\]\]", repl, text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--vault', required=True)
    parser.add_argument('--drive-creds', required=False)
    parser.add_argument('--drive-token', default='token.json')
    parser.add_argument('--skip-drive-upload', action='store_true', help='Skip uploading attachments to Drive and use existing attachment_map.json')
    parser.add_argument('--notion-token', default=os.environ.get('NOTION_TOKEN'))
    parser.add_argument('--notion-root', default=os.environ.get('NOTION_ROOT_PAGE_ID'))
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    vault = Path(args.vault)
    if not vault.exists():
        print('Vault path does not exist')
        return

    mapping = {}
    attach_map_path = Path('attachment_map.json')
    if args.skip_drive_upload:
        if attach_map_path.exists():
            with open(attach_map_path, 'r') as f:
                mapping = json.load(f)
            print(f"Loaded existing attachment_map.json ({len(mapping)} files); skipping Drive upload.")
        else:
            print('Error: --skip-drive-upload specified but attachment_map.json not found. Run without skip or perform a dry-run first to upload attachments.')
            return
    else:
        if not args.drive_creds:
            print('Error: drive credentials required unless --skip-drive-upload is used (--drive-creds).')
            return
        print('Authenticating Google Drive...')
        service = authenticate(args.drive_creds, args.drive_token)

        print('Uploading attachments to Google Drive...')
        mapping = upload_tree(str(vault), service)
        save_mapping(mapping)
        print(f"Saved attachment mapping to attachment_map.json ({len(mapping)} files)")

    if args.dry_run:
        print('Dry run completed. No Notion API calls were made.')
        return

    if not args.notion_token or not args.notion_root:
        print('Notion token or root page ID missing. Set NOTION_TOKEN and NOTION_ROOT_PAGE_ID env vars or pass --notion-token/--notion-root')
        return

    notion = NotionClient(args.notion_token)
    notes = scan_notes(vault)
    print(f'Found {len(notes)} notes. Creating Notion pages (first pass).')
    
    # Load checkpoint to enable resumable imports
    checkpoint = Checkpoint()
    checkpoint.set_counts(len(notes), len(set(n.parent for n in notes)))
    
    note_map = create_notion_pages(notion, args.notion_root, notes, vault, checkpoint)

    print('Second pass: rewriting wikilinks and local attachments, then populating Notion pages.')
    # load attachment mapping produced earlier
    attach_map_path = Path('attachment_map.json')
    attachment_map = {}
    if attach_map_path.exists():
        with open(attach_map_path, 'r') as f:
            attachment_map = json.load(f)
    else:
        print('Warning: attachment_map.json not found — local attachments will not be replaced.')

    # build helper maps for wikilink resolution
    # mapping keys -> url
    note_url_map = {}
    for k, v in note_map.items():
        if isinstance(v, dict) and 'url' in v:
            note_url_map[k] = v['url']

    def resolve_wikilink(target: str, note_path: Path):
        t = target.strip()
        # try exact relative path key
        if t in note_url_map:
            return note_url_map[t]
        # try by note stem/title
        if t in note_url_map:
            return note_url_map[t]
        # try by stem (case-insensitive)
        for k in note_url_map:
            if Path(k).name.lower() == t.lower() or Path(k).stem.lower() == t.lower():
                return note_url_map[k]
        return None

    import re

    WIKILINK_RE = re.compile(r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]")

    for note in notes:
        raw = note.read_text(encoding='utf-8')
        # replace wikilinks
        def wk_repl(m):
            target = m.group(1)
            url = resolve_wikilink(target, note)
            if url:
                return url
            return m.group(0)

        text = WIKILINK_RE.sub(wk_repl, raw)

        # replace markdown local links/images
        links = find_links(text)
        for ltype, alt, url in links:
            if is_local_path(url):
                # compute relative path from vault root
                # handle paths relative to note location
                candidate = (note.parent / url).resolve()
                try:
                    rel = str(candidate.relative_to(vault))
                except Exception:
                    # fallback to the url as-is
                    rel = url
                drive_url = attachment_map.get(rel) or attachment_map.get(url)
                if drive_url:
                    # replace all occurrences of the specific url string
                    text = text.replace(f"]({url})", f"]({drive_url})")
                    text = text.replace(f"({url})", f"({drive_url})")

        # split into paragraphs and create simple paragraph blocks
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
        blocks = []
        for p in paragraphs:
            blocks.append({'object': 'block', 'type': 'paragraph', 'paragraph': {'text': [{'type':'text','text':{'content': p}}]}})

        page_entry = note_map.get(build_note_key(note, vault)) or note_map.get(note.stem)
        if not page_entry:
            print(f"No Notion page mapping found for {note}, skipping population.")
            continue
        page_id = page_entry['id'] if isinstance(page_entry, dict) else page_entry
        print(f"Populating Notion page {page_id} for note {note}")
        notion.append_blocks(page_id, blocks)

    print('Import complete. Review pages in Notion and check attachment links.')


if __name__ == '__main__':
    main()
