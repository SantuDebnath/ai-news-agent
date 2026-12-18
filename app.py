import os
import requests
import smtplib
import time
import random

from datetime import datetime
from email.message import EmailMessage
from dotenv import load_dotenv
from google import genai
from google.genai import errors


# ==========================================
# STEP 1: LOAD ENVIRONMENT VARIABLES
# ==========================================

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
EMAIL_SENDER = os.getenv("EMAIL_SENDER")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
EMAIL_RECEIVER = os.getenv("EMAIL_RECEIVER")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY is missing")

if not all([
    EMAIL_SENDER,
    EMAIL_PASSWORD,
    EMAIL_RECEIVER
]):
    raise ValueError("Email configuration is incomplete")


# ==========================================
# STEP 2: CONFIGURE GEMINI
# ==========================================

client = genai.Client(api_key=API_KEY)

# Primary and backup models
MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash"
]

# Retry delays in seconds
RETRY_DELAYS = [30, 60, 120]

# Temporary API errors
RETRYABLE_CODES = {429, 500, 502, 503, 504}


# ==========================================
# STEP 3: FETCH AI NEWS
# ==========================================

def fetch_news():

    print("Fetching AI news...")

    url = "https://hn.algolia.com/api/v1/search_by_date"

    params = {
        "query": "AI",
        "tags": "story",
        "hitsPerPage": 30
    }

    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    headlines = []

    for item in data.get("hits", []):

        title = item.get("title")
        link = item.get("url")

        if title:
            headlines.append({
                "title": title,
                "url": link or ""
            })

    if not headlines:
        raise ValueError(
            "No AI headlines were found"
        )

    print(
        f"Successfully fetched {len(headlines)} headlines"
    )

    return headlines


# ==========================================
# STEP 4: CREATE AI PROMPT
# ==========================================

def create_prompt(headlines):

    news_text = "\n".join(
        f"- {item['title']} | {item['url']}"
        for item in headlines
    )

    prompt = f"""
You are an AI technology analyst.

Your task is to analyze AI news headlines
and identify the most important developments.

ONLY include:

- New AI products
- New AI models
- New AI agents
- Major company announcements
- New developer tools
- Important open-source releases

IGNORE:

- Personal opinions
- Rants
- General discussions
- Culture wars
- AI ethics debates unless tied to a major release

Provide:

1. Top 5 News Items
2. New Tools Worth Trying
3. Developer Impact
4. Importance Score (1-10)

IMPORTANT RULES:

- Do not invent news.
- Only summarize information supported
  by the provided headlines.
- Include source URLs where available.
- If information is insufficient, say so.
- Keep the report concise and readable.

HEADLINES:

{news_text}
"""

    return prompt


# ==========================================
# STEP 5: GEMINI RETRY AND FALLBACK
# ==========================================

def generate_with_fallback(prompt):

    last_error = None

    for model_name in MODELS:

        print(f"\nTrying model: {model_name}")

        for attempt in range(len(RETRY_DELAYS) + 1):

            try:

                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt
                )

                if not response.text:
                    raise ValueError(
                        "Gemini returned an empty response"
                    )

                print(
                    f"Success using model: {model_name}"
                )

                return response.text

            except errors.APIError as e:

                last_error = e

                status_code = getattr(
                    e,
                    "code",
                    None
                )

                print(
                    f"Gemini error: {status_code}"
                )

                # Switch models if this one is unavailable
                if status_code in (404, 429, 503):
                    if status_code == 404:
                        print("Model unavailable. Switching...")
                        break

                # Stop for authentication or invalid requests
                if status_code not in RETRYABLE_CODES:
                    raise

                # Retry temporary failures
                if attempt < len(RETRY_DELAYS):

                    delay = RETRY_DELAYS[attempt]

                    # Add small random delay
                    delay += random.uniform(0, 5)

                    print(
                        f"Retrying in {delay:.0f} seconds..."
                    )

                    time.sleep(delay)

                else:

                    print(
                        f"Maximum retries reached for {model_name}"
                    )

            except ValueError as e:

                print(f"Invalid response: {e}")
                last_error = e
                break

        print(
            f"Switching to next model..."
        )

    raise RuntimeError(
        "All Gemini models failed. No email sent."
    ) from last_error


# ==========================================
# STEP 6: SAVE DAILY REPORT
# ==========================================

def save_report(report):

    with open(
        "daily_report.md",
        "w",
        encoding="utf-8"
    ) as file:

        file.write(report)

    print("Report saved successfully!")


# ==========================================
# STEP 7: SEND EMAIL
# ==========================================

def send_email(report):

    print("Preparing email...")

    today = datetime.now().strftime("%Y-%m-%d")

    msg = EmailMessage()

    msg["Subject"] = f"Daily AI Brief - {today}"
    msg["From"] = EMAIL_SENDER
    msg["To"] = EMAIL_RECEIVER

    msg.set_content(report)

    with smtplib.SMTP_SSL(
        "smtp.gmail.com",
        465,
        timeout=30
    ) as smtp:

        smtp.login(
            EMAIL_SENDER,
            EMAIL_PASSWORD
        )

        smtp.send_message(msg)

    print("Email sent successfully!")


# ==========================================
# STEP 8: MAIN AGENT WORKFLOW
# ==========================================

def main():

    print("================================")
    print("Starting Daily AI News Agent")
    print("================================")

    # Fetch news
    headlines = fetch_news()

    # Create prompt
    prompt = create_prompt(headlines)

    # Generate report with retry and fallback
    report = generate_with_fallback(prompt)

    # Save report
    save_report(report)

    # Send email
    send_email(report)

    print("================================")
    print("AI News Agent completed!")
    print("================================")


# ==========================================
# STEP 9: RUN AGENT
# ==========================================

if __name__ == "__main__":
    main()