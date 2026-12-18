import os
import time
import random
import smtplib
import requests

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

if not all([EMAIL_SENDER, EMAIL_PASSWORD, EMAIL_RECEIVER]):
    raise ValueError("Email configuration is incomplete")


# ==========================================
# STEP 2: CONFIGURE GEMINI
# ==========================================

MODELS = [
    "gemini-3.5-flash-lite",  # Primary
    "gemini-3.8-flash"        # Backup
]

RETRYABLE_CODES = {429, 500, 502, 503, 504}

# Two attempts per model
MAX_ATTEMPTS = 2
RETRY_DELAY = 10

client = genai.Client(api_key=API_KEY)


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
        raise ValueError("No AI headlines were found")

    print(f"Successfully fetched {len(headlines)} headlines")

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

Analyze the following AI-related headlines.

ONLY include:

- New AI products
- New AI models
- New AI agents
- Major AI company announcements
- New developer tools
- Important open-source releases

IGNORE:

- Personal opinions
- Rants
- General discussions
- Culture wars
- Unrelated news

Generate a daily AI briefing with:

1. TOP 5 AI NEWS STORIES
2. NEW AI TOOLS WORTH TRYING
3. IMPACT ON SOFTWARE ENGINEERS
4. IMPORTANCE SCORE (1-10)

IMPORTANT RULES:

- Do not invent news.
- Only use the supplied headlines.
- Include source URLs where available.
- Do not claim a development is new unless
  the headline supports that conclusion.
- If there are fewer than five relevant
  stories, include fewer.
- Keep the report under 500 words.

HEADLINES:

{news_text}
"""

    return prompt


# ==========================================
# STEP 5: GEMINI RETRY AND MODEL FALLBACK
# ==========================================

def generate_with_fallback(prompt):

    last_error = None

    for model_name in MODELS:

        print(f"\nTrying model: {model_name}")

        for attempt in range(MAX_ATTEMPTS):

            try:

                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt
                )

                if not response.text:
                    print("Empty response. Switching models.")
                    break

                print(f"Success using model: {model_name}")

                return response.text

            except errors.APIError as e:

                last_error = e
                status_code = getattr(e, "code", None)

                print(
                    f"Model {model_name} failed "
                    f"with error {status_code}"
                )

                # Invalid model: try the next model
                if status_code == 404:
                    print("Model unavailable. Switching...")
                    break

                # Authentication or invalid request
                if status_code in (400, 401, 403):
                    raise

                # Unexpected errors should not be retried
                if status_code not in RETRYABLE_CODES:
                    raise

                # Retry once before switching
                if attempt < MAX_ATTEMPTS - 1:

                    delay = RETRY_DELAY + random.uniform(0, 3)

                    print(
                        f"Retrying in {delay:.0f} seconds..."
                    )

                    time.sleep(delay)

                else:

                    print(
                        "Retry failed. Switching to backup model..."
                    )

        print(f"Finished attempts for {model_name}")

    raise RuntimeError(
        "All Gemini models failed. No email sent."
    ) from last_error


# ==========================================
# STEP 6: SAVE REPORT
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
# STEP 8: MAIN WORKFLOW
# ==========================================

def main():

    print("================================")
    print("Starting Daily AI News Agent")
    print("================================")

    # Fetch headlines
    headlines = fetch_news()

    # Create prompt
    prompt = create_prompt(headlines)

    # Generate AI summary with fallback
    report = generate_with_fallback(prompt)

    # Save report
    save_report(report)

    # Email report
    send_email(report)

    print("================================")
    print("AI News Agent completed!")
    print("================================")


# ==========================================
# STEP 9: RUN APPLICATION
# ==========================================

if __name__ == "__main__":
    main()