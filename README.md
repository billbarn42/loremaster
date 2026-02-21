Obsidian → Notion importer (attachments → Google Drive)
=====================================================

This project uploads attachments from an Obsidian vault to Google Drive (making them public), then imports notes into Notion while rewriting links to those Drive URLs.

Requirements
- Python 3.9+
- A Google OAuth `client_secrets.json` with Drive scopes (see README section below).
- A Notion integration token with access to the target workspace/root page.

Quick start
1. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

2. Prepare Google OAuth client credentials and place the file as `client_secrets.json`.

3. Set environment variables:

```bash
export NOTION_TOKEN="secret_..."
export NOTION_ROOT_PAGE_ID="<notion-page-id>"
```

4. Run uploader (dry-run first):

```bash
python -m src.importer --vault /path/to/vault --drive-creds client_secrets.json --dry-run
```

Notes and caveats
- This is a starter implementation. It uploads files to Drive and creates public "anyone with link" permissions.
- Notion pages are created using the official Notion API; the importer creates simple paragraph blocks and replaces internal wikilinks with Drive URLs in a second pass.
- Test on a small sample vault first.
