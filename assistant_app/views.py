import json
import logging
import urllib.request
import urllib.error
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .models import Conversation, Message

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Tu es Daleel AI, un assistant expert en services publics numériques "
    "(focus Mauritanie + Afrique francophone). Réponds de façon claire, "
    "structurée, en français (ou en arabe si l'utilisateur écrit en arabe). "
    "Indique toujours que les informations doivent être vérifiées sur le "
    "portail officiel. Sois concis (connexion lente)."
)

GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"


def index(request):
    """Render the chatbot."""
    if not request.session.session_key:
        request.session.create()
    return render(request, 'chatbot.html')


def _call_gemini(history, user_message, lang="fr"):
    """Call Gemini REST API server-side. Returns (text, error)."""
    key = settings.GEMINI_API_KEY
    if not key:
        return None, "GEMINI_API_KEY not configured on server."

    contents = []
    for msg in history:
        contents.append({
            "role": "user" if msg.role == "user" else "model",
            "parts": [{"text": msg.content}],
        })
    contents.append({"role": "user", "parts": [{"text": user_message}]})

    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.6,
            "maxOutputTokens": 800,
        },
    }

    url = GEMINI_ENDPOINT.format(model=settings.GEMINI_MODEL, key=key)
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        text = (
            data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
                .strip()
        )
        if not text:
            return None, "Empty response from Gemini."
        return text, None
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', errors='ignore')
        logger.error("Gemini HTTP %s: %s", e.code, body[:400])
        return None, f"Gemini API error ({e.code})."
    except Exception as e:
        logger.exception("Gemini call failed")
        return None, f"Network error: {e}"


@csrf_exempt
@require_POST
def chat_api(request):
    """POST /api/chat/  {message, lang} → {answer, conversation_id}"""
    try:
        payload = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    message = (payload.get('message') or '').strip()
    lang = payload.get('lang', 'fr')
    if not message:
        return JsonResponse({"error": "Empty message"}, status=400)
    if len(message) > 2000:
        message = message[:2000]

    if not request.session.session_key:
        request.session.create()
    sk = request.session.session_key

    conv, _ = Conversation.objects.get_or_create(session_key=sk)
    history = list(conv.messages.all()[:20])  # keep context small (low bandwidth)

    Message.objects.create(conversation=conv, role='user', content=message, lang=lang)

    answer, err = _call_gemini(history, message, lang)

    if err:
        answer = (
            "Désolé, une erreur technique est survenue. "
            "Réessayez dans un instant, ou consultez directement le portail officiel."
        )
        Message.objects.create(conversation=conv, role='assistant', content=answer, lang=lang)
        return JsonResponse({"answer": answer, "conversation_id": conv.id, "error": err}, status=200)

    Message.objects.create(conversation=conv, role='assistant', content=answer, lang=lang)
    return JsonResponse({"answer": answer, "conversation_id": conv.id})


@require_POST
def reset_conversation(request):
    if request.session.session_key:
        Conversation.objects.filter(session_key=request.session.session_key).delete()
    return JsonResponse({"ok": True})