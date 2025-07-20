import json
import os
from datetime import datetime

# Function to eliminate the repeated logs in the test logs
def remove_duplicated_logs(text):
    lines = text.strip().splitlines()
    seen = set()
    result = []

    for line in lines:
        # Remove timestamp (assumed first 23 characters) for duplication check
        content = line[24:] if len(line) > 24 else line

        if content not in seen:
            seen.add(content)
            result.append(line)

    return "\n".join(result)

def lookup_captcha_data(input_data, json_file="captcha_image_data.json"):
    """
    Look up the string data in the captcha_image_data.json file and return the key if input data is matched.
    
    Args:
        input_data (str): The string data to search for.
        json_file (str): Path to the JSON file. Default is "captcha_image_data.json".
        
    Returns:
        str or None: The key if a match is found, None otherwise.
    """
    try:
        # Get the directory of the current file
        current_dir = os.path.dirname(os.path.abspath(__file__))
        # Build the path to the JSON file
        json_path = os.path.join(current_dir, json_file)
        
        # Load the JSON data
        with open(json_path, 'r') as file:
            captcha_data = json.load(file)
        
        # Search for the input data in the values
        for key, value in captcha_data.items():
            if value == input_data:
                return key
                
        # If no match is found
        return None
    
    except Exception as e:
        print(f"Error looking up captcha data: {e}")
        return None

def starts_with_datetime(s):
    try:
        # try to parse the first 23 characters "YYYY-MM-DD HH:MM:SS.sss"
        datetime.strptime(s[:23], "%Y-%m-%d %H:%M:%S.%f")
        return True
    except ValueError:
        return False

def extract_between_separators(text, separator):
    lines = text.splitlines()
    sep_indices = [i for i, line in enumerate(lines) if line.strip() == separator.strip()]

    if len(sep_indices) < 2:
        return ""  # or return "" if you prefer

    # Extract lines between first and second separator
    content_lines = lines[sep_indices[0] + 1 : sep_indices[1]]
    return "\n".join(content_lines).strip()

def extract_after_second_separator(text, separator):
    lines = text.splitlines()
    sep_indices = [i for i, line in enumerate(lines) if line.strip() == separator.strip()]
    
    if len(sep_indices) < 2:
        return None  # or "" if you prefer consistency

    # Return all content after the second separator
    content_lines = lines[sep_indices[1] + 1:]
    return "\n".join(content_lines).strip()

def extract_meaningful_log_lines(text_data: str) -> str:
    """
    Extracts and returns only lines containing INFO(), SECTION(), FAIL:, PASS:
    """
    lines = text_data.splitlines()
    filtered_lines = [
        line for line in lines
        if "INFO(" in line or "SECTION(" in line or "FAIL:" in line or "PASS:" in line
    ]
    return "\n".join(filtered_lines)