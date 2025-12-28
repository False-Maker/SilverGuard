"""Contact reader utilities for Android devices via ADB."""

import subprocess
import re
from typing import Optional


def get_contacts(device_id: str | None = None) -> list[str]:
    """
    Read phone contacts (display names) via ADB content provider.

    Args:
        device_id: Optional ADB device ID for multi-device setups.

    Returns:
        List of contact display names.
    """
    adb_prefix = _get_adb_prefix(device_id)

    try:
        # Query contacts using content provider
        result = subprocess.run(
            adb_prefix + [
                "shell",
                "content",
                "query",
                "--uri",
                "content://com.android.contacts/contacts",
                "--projection",
                "display_name"
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10
        )

        output = result.stdout + result.stderr
        contacts = []

        # Parse output: Row: 0 display_name=张三
        for line in output.split("\n"):
            match = re.search(r"display_name=(.+?)(?:,|$)", line)
            if match:
                name = match.group(1).strip()
                if name and name != "NULL":
                    contacts.append(name)

        return contacts

    except (subprocess.TimeoutExpired, FileNotFoundError, ValueError) as e:
        return []
    except Exception as e:
        return []


def correct_asr_with_contacts(text: str, contacts: list[str]) -> str:
    """
    Correct ASR output by matching against known contact names.
    
    Uses pinyin similarity to find and replace homophonic errors.
    
    Args:
        text: Raw ASR output text.
        contacts: List of known contact names.
    
    Returns:
        Corrected text with contact names fixed.
    """
    if not contacts:
        return text
    
    try:
        from pypinyin import lazy_pinyin
    except ImportError:
        # pypinyin not installed, skip correction
        return text
    
    # Build pinyin -> contact name mapping
    pinyin_map = {}
    for contact in contacts:
        # Get pinyin without tones
        py = "".join(lazy_pinyin(contact))
        pinyin_map[py.lower()] = contact
    
    # Try to find and replace misrecognized names
    corrected = text
    words = text  # We'll do substring matching
    
    for py, correct_name in pinyin_map.items():
        # For each contact, check if a similar-sounding word exists in text
        # Slide a window of the contact name length
        name_len = len(correct_name)
        for i in range(len(text) - name_len + 1):
            substring = text[i:i + name_len]
            substring_py = "".join(lazy_pinyin(substring)).lower()
            
            # If pinyin matches but characters don't, it's a homophone error
            if substring_py == py and substring != correct_name:
                corrected = corrected.replace(substring, correct_name, 1)
                break  # Only replace first occurrence
    
    return corrected


def _get_adb_prefix(device_id: str | None) -> list:
    """Get ADB command prefix with optional device specifier."""
    if device_id:
        return ["adb", "-s", device_id]
    return ["adb"]
