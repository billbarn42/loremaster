import os
import json
from pathlib import Path
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = [
    'https://www.googleapis.com/auth/drive.file',
    'https://www.googleapis.com/auth/drive.metadata'
]


def authenticate(creds_path: str, token_path: str = 'token.json') -> 'googleapiclient.discovery.Resource':
    creds = None
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
        creds = flow.run_local_server(port=0)
        with open(token_path, 'w') as f:
            f.write(creds.to_json())
    service = build('drive', 'v3', credentials=creds)
    return service


def ensure_folder(service, name: str, parent_id: str = None):
    # Try to find existing folder with the name under parent
    q = f"mimeType='application/vnd.google-apps.folder' and name='{name.replace('\'','\\\'')}' and trashed=false"
    if parent_id:
        q += f" and '{parent_id}' in parents"
    res = service.files().list(q=q, spaces='drive', fields='files(id,name)').execute()
    files = res.get('files', [])
    if files:
        return files[0]['id']
    metadata = {'name': name, 'mimeType': 'application/vnd.google-apps.folder'}
    if parent_id:
        metadata['parents'] = [parent_id]
    folder = service.files().create(body=metadata, fields='id').execute()
    return folder['id']


def upload_file(service, local_path: str, parent_id: str = None):
    filename = os.path.basename(local_path)
    media = MediaFileUpload(local_path, resumable=True)
    metadata = {'name': filename}
    if parent_id:
        metadata['parents'] = [parent_id]
    file = service.files().create(body=metadata, media_body=media, fields='id').execute()
    # set permission to anyone with link
    service.permissions().create(fileId=file['id'], body={'role': 'reader', 'type': 'anyone'}).execute()
    # public download link
    public_url = f"https://drive.google.com/uc?export=download&id={file['id']}"
    return {'id': file['id'], 'url': public_url}


def upload_tree(vault_root: str, service, drive_root_folder_name: str = 'Obsidian Attachments'):
    vault_root = Path(vault_root)
    root_folder_id = ensure_folder(service, drive_root_folder_name)
    mapping = {}
    for path in vault_root.rglob('*'):
        if path.is_file():
            # only upload likely attachment file types; skip markdown, json, and other repo files
            ALLOWED_EXT = {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.svg', '.pdf', '.docx', '.xlsx', '.pptx',
                           '.mp3', '.wav', '.m4a', '.mp4', '.mov', '.zip', '.tar', '.gz', '.webm', '.heic', '.heif'}
            if path.suffix.lower() not in ALLOWED_EXT:
                continue
            rel = path.relative_to(vault_root)
            # create folder path in Drive
            parent_id = root_folder_id
            for part in rel.parent.parts:
                parent_id = ensure_folder(service, part, parent_id)
            print(f"Uploading {rel}...")
            res = upload_file(service, str(path), parent_id)
            mapping[str(rel)] = res['url']
    return mapping


def save_mapping(mapping: dict, out_path: str = 'attachment_map.json'):
    with open(out_path, 'w') as f:
        json.dump(mapping, f, indent=2)
