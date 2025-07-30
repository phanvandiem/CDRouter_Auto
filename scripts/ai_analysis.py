import json
import google.generativeai as genai
import requests
from anthropic import AI_PROMPT, HUMAN_PROMPT, Anthropic
from openai import OpenAI

from .system_variables import *


def analyze_failed_test(
    test_description: str, full_test_logs: str, ai_platform: str
) -> dict:
    if ai_platform == "gemini":
        return analyze_test_logs_with_gemini(
            test_description,
            full_test_logs,
            GOOGLEAI_API_KEY,
            model="gemini-2.5-flash-lite-preview-06-17",
        )
    elif ai_platform == "openai":
        return analyze_test_issue_via_openai(
            test_description, full_test_logs, OPENAI_API_KEY, model="gpt-4o-preview"
        )
    elif ai_platform == "deepseek":
        return analyze_issue_with_deepseek(
            test_description, full_test_logs, DEEPSEEK_API_KEY, model="deepseek-chat"
        )
    elif ai_platform == "claude":
        return analyze_test_issue_with_claude(
            test_description,
            full_test_logs,
            api_key=CLAUDE_API_KEY,
            model="claude-3-opus-20240229",
        )
    else:
        raise ValueError(f"Unsupported AI platform: {ai_platform}")


def analyze_test_issue_with_claude(
    test_description, full_test_logs, api_key=None, model="claude-3-opus-20240229"
):
    """
    Uses Claude API to analyze test issue and return structured JSON containing:
    1) Summary of issue
    2) Test description
    3) Failed reason
    4) Detailed failed logs
    5) Failed at steps
    6) Suggested fixes
    """
    client = Anthropic(api_key=api_key)
    ISSUE_ANALYSIS_PROMPT = f"""
    You are a senior network engineer. Analyze the test description and logs below and return:

    1. Summary of issue (1 line, maximum 20 words).
    2. Test description (as provided, or refined if necessary).
    3. Failed reason (technical reason why it failed).
    4. Detailed failed logs (relevant failing portion only, max 30 lines if possible).
    5. Failed at steps (based on test description).
    6. Suggested fixes (if applicable).

    Return the result in the following JSON format without extra commentary:
    {{
    "summary_of_issue": "...",
    "test_description": "...",
    "failed_reason": "...",
    "detailed_failed_logs": "...",
    "failed_at_steps": "...",
    "suggested_fixes": "..."
    }}

    # Test Description:
    {test_description}

    # Full Test Logs:
    {full_test_logs}
    """
    message = client.messages.create(
        model=model,
        max_tokens=1024,
        temperature=0,
        messages=[{"role": "user", "content": ISSUE_ANALYSIS_PROMPT}],
    )

    # Return the structured JSON Claude outputs
    return message.content[0].text.strip()


def analyze_issue_with_deepseek(
    test_description, full_test_logs, api_key=None, model="deepseek-chat"
):
    """
    Uses DeepSeek API to analyze test logs and description, returning a structured issue summary.

    Parameters:
        test_description (str): Test description provided.
        full_test_logs (str): Full test logs.
        api_key (str): Your DeepSeek API key.
        model (str): Model name, default 'deepseek-chat'.

    Returns:
        dict: Structured issue summary as JSON.
    """
    url = "https://api.deepseek.com/v1/chat/completions"

    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}

    ISSUE_ANALYSIS_PROMPT = f"""
    You are a senior network engineer. Analyze the test description and logs below and return:

    1. Summary of issue (1 line, maximum 20 words).
    2. Test description (as provided, or refined if necessary).
    3. Failed reason (technical reason why it failed).
    4. Detailed failed logs (relevant failing portion only, max 30 lines if possible).
    5. Failed at steps (based on test description).
    6. Suggested fixes (if applicable).

    Return the result in the following JSON format without extra commentary:
    {{
    "summary_of_issue": "...",
    "test_description": "...",
    "failed_reason": "...",
    "detailed_failed_logs": "...",
    "failed_at_steps": "...",
    "suggested_fixes": "..."
    }}

    # Test Description:
    {test_description}

    # Full Test Logs:
    {full_test_logs}
"""
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "You are a senior network engineer specializing in debugging network test logs.",
            },
            {"role": "user", "content": ISSUE_ANALYSIS_PROMPT},
        ],
        "temperature": 0,
    }

    response = requests.post(url, headers=headers, json=payload)
    response.raise_for_status()
    output_text = response.json()["choices"][0]["message"]["content"]

    # Try to parse JSON directly from model output
    import json
    import re

    try:
        json_text_match = re.search(r"\{.*\}", output_text, re.DOTALL)
        if json_text_match:
            json_text = json_text_match.group(0)
            return json.loads(json_text)
    except Exception as e:
        # If parsing fails, return raw text for debugging
        return {"error": str(e), "raw_output": output_text}

    return {"raw_output": output_text}


def analyze_test_logs_with_gemini(
    test_description, full_test_logs, api_key=None, model="gemini-2.0-flash-lite"
) -> dict:
    """
    Analyze test logs using Google Gemini API and return structured issue summary.

    Args:
        test_description (str): The test description.
        full_test_logs (str): The complete test logs.
        api_key (str): Your Google Gemini API key.

    Returns:
        dict: A dictionary containing summary_of_issue, test_description, failed_reason, detailed_failed_logs.
    """
    # Initialize Gemini client
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model)
    # gemini-2.5-flash-lite-preview-06-17
    # gemini-2.0-flash
    # gemini-2.0-flash-lite
    # Generate response
    ISSUE_ANALYSIS_PROMPT = f"""
    You are a senior network engineer. Analyze the test description and logs below and return:

    1. Summary of issue (1 line, maximum 20 words).
    2. Test description (as provided, or refined if necessary).
    3. Failed reason (technical reason why it failed).
    4. Detailed failed logs (relevant failing portion only, max 30 lines if possible).
    5. Failed at steps (based on test description).
    6. Suggested fixes (if applicable).

    Return the result in the following JSON format without extra commentary:
    {{
    "summary_of_issue": "...",
    "test_description": "...",
    "failed_reason": "...",
    "detailed_failed_logs": "...",
    "failed_at_steps": "...",
    "suggested_fixes": "..."
    }}

    # Test Description:
    {test_description}

    # Full Test Logs:
    {full_test_logs}
    """
    response = model.generate_content(ISSUE_ANALYSIS_PROMPT)

    # Extract JSON from the response
    try:
        json_start = response.text.find("{")
        json_end = response.text.rfind("}") + 1
        json_text = response.text[json_start:json_end]
        result = json.loads(json_text)
    except Exception as e:
        result = {
            "summary_of_issue": "Parsing failed",
            "test_description": test_description,
            "failed_reason": "Unable to parse Gemini response",
            "detailed_failed_logs": str(e) + "\n\nRaw output:\n" + response.text,
            "failed_at_steps": "N/A",
            "suggested_fixes": "N/A",
        }

    return result


def analyze_test_issue_via_openai(
    test_description, full_test_logs, api_key=None, model="gpt-4o-preview"
) -> dict:
    """
    Uses OpenAI API to analyze test description and logs,
    returning structured JSON with:
      - summary_of_issue
      - test_description
      - failed_reason
      - detailed_failed_logs
      - failed_at_steps
      - suggested_fixes
    """
    client = OpenAI(api_key=api_key)

    ISSUE_ANALYSIS_PROMPT = f"""
    You are a senior network engineer. Analyze the test description and logs below and return:

    1. Summary of issue (1 line, maximum 20 words).
    2. Test description (as provided, or refined if necessary).
    3. Failed reason (technical reason why it failed).
    4. Detailed failed logs (relevant failing portion only, max 30 lines if possible).
    5. Failed at steps (based on test description).
    6. Suggested fixes (if applicable).

    Return the result in the following JSON format without extra commentary:
    {{
    "summary_of_issue": "...",
    "test_description": "...",
    "failed_reason": "...",
    "detailed_failed_logs": "...",
    "failed_at_steps": "...",
    "suggested_fixes": "..."
    }}

    # Test Description:
    {test_description}

    # Full Test Logs:
    {full_test_logs}
    """

    response = client.chat.completions.create(
        model=model,
        temperature=0,
        messages=[
            {
                "role": "system",
                "content": "You are a senior network engineer analyzing test logs for structured issue summary.",
            },
            {"role": "user", "content": ISSUE_ANALYSIS_PROMPT},
        ],
    )

    text_response = response.choices[0].message.content.strip()

    # Attempt to parse JSON cleanly
    try:
        result = json.loads(text_response)
    except json.JSONDecodeError:
        print("Warning: Unable to parse structured JSON, returning raw text instead.")
        result = {"raw_output": text_response}

    return result
