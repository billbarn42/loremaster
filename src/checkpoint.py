"""
Manage import checkpoints to enable resumable imports and upserts.
"""
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional


CHECKPOINT_FILE = "import_checkpoint.json"


class Checkpoint:
    """Manages import state and resumability."""
    
    def __init__(self, filepath: str = CHECKPOINT_FILE):
        self.filepath = filepath
        self.state = self.load()
    
    def load(self) -> Dict[str, Any]:
        """Load checkpoint from disk, or return empty state if none exists."""
        if Path(self.filepath).exists():
            with open(self.filepath, 'r') as f:
                return json.load(f)
        return {
            'imported_notes': {},
            'created_folders': {},
            'last_run': None,
            'notes_count': 0,
            'folders_count': 0
        }
    
    def save(self):
        """Save checkpoint to disk."""
        with open(self.filepath, 'w') as f:
            json.dump(self.state, f, indent=2)
    
    def add_folder(self, folder_key: str, page_id: str):
        """Record a created folder."""
        self.state['created_folders'][folder_key] = {
            'notion_page_id': page_id,
            'created_at': datetime.now().isoformat()
        }
    
    def get_folder(self, folder_key: str) -> Optional[str]:
        """Retrieve a folder's Notion page ID if it exists."""
        if folder_key in self.state['created_folders']:
            return self.state['created_folders'][folder_key].get('notion_page_id')
        return None
    
    def add_note(self, note_key: str, page_id: str, page_url: str = None):
        """Record a created/updated note."""
        self.state['imported_notes'][note_key] = {
            'notion_page_id': page_id,
            'notion_url': page_url,
            'imported_at': datetime.now().isoformat()
        }
    
    def get_note(self, note_key: str) -> Optional[Dict[str, str]]:
        """Retrieve a note's Notion page info if it exists."""
        return self.state['imported_notes'].get(note_key)
    
    def is_note_imported(self, note_key: str) -> bool:
        """Check if a note has already been imported."""
        return note_key in self.state['imported_notes']
    
    def update_last_run(self):
        """Update the last run timestamp."""
        self.state['last_run'] = datetime.now().isoformat()
    
    def set_counts(self, notes_count: int, folders_count: int):
        """Set total counts for reference."""
        self.state['notes_count'] = notes_count
        self.state['folders_count'] = folders_count
