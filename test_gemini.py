import os
import json
import urllib.request
import urllib.error
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.environ.get("GEMINI_API_KEY")
MODEL = "gemini-3.5-flash-lite"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={API_KEY}"

print(f"Testing API Key: {API_KEY[:10]}...{API_KEY[-5:] if API_KEY else 'MISSING'}")
print(f"Testing Model: {MODEL}\n")

payload = {
    "contents": [{"role": "user", "parts": [{"text": "Quels documents dois-je préparer pour une carte d'identité en Mauritanie ?"}]}],
    "systemInstruction": {"parts": [{"text": "Tu es Daleel AI, un assistant expert en services publics. Sois concis."}]},
    "generationConfig": {"temperature": 0.6, "maxOutputTokens": 800}
}

req = urllib.request.Request(
    URL,
    data=json.dumps(payload).encode('utf-8'),
    headers={'Content-Type': 'application/json'},
    method='POST'
)

try:
    print("Sending request to Gemini...")
    with urllib.request.urlopen(req, timeout=20) as response:
        result = json.loads(response.read().decode('utf-8'))
        print("\n✅ SUCCESS! Response:\n")
        print(result.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", ""))
        
except urllib.error.HTTPError as e:
    print(f"\n❌ HTTP ERROR {e.code}")
    print("Details from Google:")
    print(e.read().decode('utf-8', errors='ignore'))
except Exception as e:
    print(f"\n❌ ERROR: {e}")