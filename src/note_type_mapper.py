"""
Map Obsidian note types to Notion properties based on folder and frontmatter.
"""
from pathlib import Path
from typing import Dict, Tuple, Any


def detect_note_type(note_path: Path, vault_root: Path) -> str:
    """Detect note type based on folder path."""
    rel_path = note_path.relative_to(vault_root)
    path_str = str(rel_path).lower()
    
    # Check folder markers (emoji or keyword-based)
    if "📚 songs" in path_str or "/songs/" in path_str:
        return "song"
    elif "🕍 venues" in path_str or "/venues/" in path_str:
        return "venue"
    elif "🎤 live performances" in path_str or "/performances/" in path_str:
        return "performance"
    else:
        return "default"


def map_frontmatter_to_properties(note_type: str, frontmatter_dict: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert frontmatter fields to Notion page properties.
    Returns a dict with Notion property definitions.
    """
    properties = {}
    
    if note_type == "song":
        properties = map_song_properties(frontmatter_dict)
    elif note_type == "venue":
        properties = map_venue_properties(frontmatter_dict)
    elif note_type == "performance":
        properties = map_performance_properties(frontmatter_dict)
    
    return properties


def map_song_properties(fm: Dict[str, Any]) -> Dict[str, Any]:
    """Map song frontmatter to Notion properties."""
    props = {}
    
    # title (already set by page title, but can be a property too)
    if "title" in fm and fm["title"]:
        props["Song Title"] = {"rich_text": [{"text": {"content": str(fm["title"])}}]}
    
    # artist
    if "artist" in fm and fm["artist"]:
        props["Artist"] = {"rich_text": [{"text": {"content": str(fm["artist"])}}]}
    
    # album
    if "album" in fm and fm["album"]:
        props["Album"] = {"rich_text": [{"text": {"content": str(fm["album"])}}]}
    
    # publication_date
    if "publication_date" in fm and fm["publication_date"]:
        try:
            date_str = str(fm["publication_date"]).strip("'\"")
            props["Publication Date"] = {"date": {"start": date_str}}
        except:
            pass
    
    # familiarity (multi-select)
    if "familiarity" in fm and fm["familiarity"]:
        fam_list = fm["familiarity"] if isinstance(fm["familiarity"], list) else [fm["familiarity"]]
        props["Familiarity"] = {"multi_select": [{"name": str(f).strip()} for f in fam_list if f]}
    
    # learned_date
    if "learned_date" in fm and fm["learned_date"] and fm["learned_date"] != "{{learned_date}}":
        try:
            date_str = str(fm["learned_date"]).strip("'\"")
            props["Learned Date"] = {"date": {"start": date_str}}
        except:
            pass
    
    return props


def map_venue_properties(fm: Dict[str, Any]) -> Dict[str, Any]:
    """Map venue frontmatter to Notion properties."""
    props = {}
    
    # Name (often the page title, but include as property too)
    if "Name" in fm and fm["Name"]:
        props["Venue Name"] = {"rich_text": [{"text": {"content": str(fm["Name"])}}]}
    
    # Type (select)
    if "Type" in fm and fm["Type"]:
        props["Type"] = {"select": {"name": str(fm["Type"]).strip()}}
    
    # Phone
    if "Phone" in fm and fm["Phone"] and fm["Phone"] != "{{phone}}":
        props["Phone"] = {"phone_number": str(fm["Phone"])}
    
    # Booking Contact
    if "Booking Contact" in fm and fm["Booking Contact"]:
        props["Booking Contact"] = {"rich_text": [{"text": {"content": str(fm["Booking Contact"])}}]}
    
    # Email (can be array; take first or concatenate)
    if "Email" in fm and fm["Email"]:
        emails = fm["Email"] if isinstance(fm["Email"], list) else [fm["Email"]]
        if emails and emails[0]:
            props["Email"] = {"email": str(emails[0]).strip()}
    
    return props


def map_performance_properties(fm: Dict[str, Any]) -> Dict[str, Any]:
    """Map live performance frontmatter to Notion properties."""
    props = {}
    
    # date
    if "date" in fm and fm["date"]:
        try:
            date_str = str(fm["date"]).strip("'\"")
            props["Date"] = {"date": {"start": date_str}}
        except:
            pass
    
    # location
    if "location" in fm and fm["location"]:
        props["Location"] = {"rich_text": [{"text": {"content": str(fm["location"])}}]}
    
    # event_type (select)
    if "event_type" in fm and fm["event_type"]:
        props["Event Type"] = {"select": {"name": str(fm["event_type"]).strip()}}
    
    # tips_earned (number)
    if "tips_earned" in fm and fm["tips_earned"]:
        try:
            props["Tips Earned"] = {"number": float(fm["tips_earned"])}
        except:
            pass
    
    # recorded (checkbox)
    if "recorded" in fm:
        recorded = fm["recorded"]
        # Handle string booleans or actual booleans
        is_recorded = recorded in (True, "true", "True", "yes", "Yes", "1")
        props["Recorded"] = {"checkbox": is_recorded}
    
    return props
