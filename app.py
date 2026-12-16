import os
import requests
from dotenv import load_dotenv
from google import genai
import smtplib
from email.message import EmailMessage

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

# Get AI-related Hacker News headlines
url = "https://hn.algolia.com/api/v1/search?query=AI"

response = requests.get(url)
data = response.json()

headlines = []

for item in data["hits"][:20]:
    title = item.get("title")

    if title:
        headlines.append(title)

news_text = "\n".join(headlines)

prompt = f"""
You are an AI technology analyst.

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
4. Score each item 1-10 for importance

Headlines:

{news_text}
"""

result = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt
)


with open(
    "daily_report.md",
    "w",
    encoding="utf-8"
) as f:
    f.write(result.text)

print("Report saved!")

report = result.text

with open("daily_report.md", "w", encoding="utf-8") as f:
    f.write(report)

msg = EmailMessage()
msg["Subject"] = "Daily AI Brief"
msg["From"] = os.getenv("EMAIL_SENDER")
msg["To"] = os.getenv("EMAIL_RECEIVER")

msg.set_content(report)

with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
    smtp.login(
        os.getenv("EMAIL_SENDER"),
        os.getenv("EMAIL_PASSWORD")
    )
    smtp.send_message(msg)

print("Email sent!")