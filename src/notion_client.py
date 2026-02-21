import os
import requests
import time

NOTION_BASE = 'https://api.notion.com/v1'
NOTION_VERSION = '2022-06-28'
MAX_RETRIES = 3
INITIAL_BACKOFF = 1  # seconds


class NotionClient:
    def __init__(self, token: str):
        self.token = token

    def _headers(self):
        return {
            'Authorization': f'Bearer {self.token}',
            'Notion-Version': NOTION_VERSION,
            'Content-Type': 'application/json'
        }

    def _retry_request(self, method, url, **kwargs):
        """Retry with exponential backoff on rate-limit (429) or timeout."""
        for attempt in range(MAX_RETRIES):
            try:
                if method == 'post':
                    r = requests.post(url, **kwargs)
                elif method == 'patch':
                    r = requests.patch(url, **kwargs)
                else:
                    raise ValueError(f"Unknown method {method}")
                
                if r.status_code == 429:
                    # Rate limited; wait and retry
                    backoff = INITIAL_BACKOFF * (2 ** attempt)
                    print(f"Rate limited (429). Waiting {backoff}s before retry (attempt {attempt+1}/{MAX_RETRIES})...")
                    time.sleep(backoff)
                    continue
                
                return r
            except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError) as e:
                if attempt < MAX_RETRIES - 1:
                    backoff = INITIAL_BACKOFF * (2 ** attempt)
                    print(f"Timeout/connection error. Waiting {backoff}s before retry (attempt {attempt+1}/{MAX_RETRIES})...")
                    time.sleep(backoff)
                else:
                    raise
        
        return r

    def create_page(self, parent_page_id: str, title: str, content: str = None, properties: dict = None):
        url = f"{NOTION_BASE}/pages"
        page_properties = {
            'title': {
                'title': [
                    {'text': {'content': title}}
                ]
            }
        }
        # Merge custom properties if provided
        if properties:
            page_properties.update(properties)
        
        body = {
            'parent': {'page_id': parent_page_id},
            'properties': page_properties
        }
        if content:
            # create with a single paragraph block
            body['children'] = [
                {'object': 'block', 'type': 'paragraph', 'paragraph': {'text': [{'type':'text','text':{'content': content}}]}}
            ]
        r = self._retry_request('post', url, headers=self._headers(), json=body)
        if not r.ok:
            print(f"ERROR: Notion API error: {r.status_code} {r.reason}")
            print(f"Response: {r.text}")
            print(f"Request body: {body}")
        r.raise_for_status()
        return r.json()

    def append_blocks(self, page_id: str, blocks: list):
        url = f"{NOTION_BASE}/blocks/{page_id}/children"
        r = self._retry_request('patch', url, headers=self._headers(), json={'children': blocks})
        r.raise_for_status()
        return r.json()

    def update_page_properties(self, page_id: str, properties: dict):
        """Update a page's properties."""
        url = f"{NOTION_BASE}/pages/{page_id}"
        body = {'properties': properties}
        r = self._retry_request('patch', url, headers=self._headers(), json=body)
        if not r.ok:
            print(f"ERROR: Notion API error updating page {page_id}: {r.status_code} {r.reason}")
            print(f"Response: {r.text}")
        r.raise_for_status()
        return r.json()

    def update_paragraph_text(self, block_id: str, text: str):
        # Notion's API requires replacing the block; keep this simple and not used heavily here.
        pass
