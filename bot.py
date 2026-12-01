import os
import re
import tempfile
from urllib import request as urlrequest
import edge_tts
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatAction
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

TOKEN = os.environ.get("9027680616:AAEdiSVke3-sM1Pb4812DRA0vkY4CVRr50c", "").strip()
ELEVENLABS_API_KEY = os.environ.get("ELEVENLABS_API_KEY", "").strip()

# Solo voci femminili (puoi personalizzare anche eventuali voice_id ElevenLabs se usi il motore opzionale)
FEMALE_VOICES = {
    "elsa": {
        "label": "Elsa (IT)",
        "edge": "it-IT-ElsaNeural",
        "elevenlabs_id": os.environ.get("EL_VOICE_ELSA", "").strip(),
    },
    "fabiola": {
        "label": "Fabiola (IT)",
        "edge": "it-IT-FabiolaNeural",
        "elevenlabs_id": os.environ.get("EL_VOICE_FABIOLA", "").strip(),
    },
    "isabella": {
        "label": "Isabella (IT)",
        "edge": "it-IT-IsabellaNeural",
        "elevenlabs_id": os.environ.get("EL_VOICE_ISABELLA", "").strip(),
    },
    "sonia": {
        "label": "Sonia (EN-UK)",
        "edge": "en-GB-SoniaNeural",
        "elevenlabs_id": os.environ.get("EL_VOICE_SONIA", "").strip(),
    },
    "libby": {
        "label": "Libby (EN-UK)",
        "edge": "en-GB-LibbyNeural",
        "elevenlabs_id": os.environ.get("EL_VOICE_LIBBY", "").strip(),
    },
    "aria": {
        "label": "Aria (EN-US)",
        "edge": "en-US-AriaNeural",
        "elevenlabs_id": os.environ.get("EL_VOICE_ARIA", "").strip(),
    },
    "jenny": {
        "label": "Jenny (EN-US)",
        "edge": "en-US-JennyNeural",
        "elevenlabs_id": os.environ.get("EL_VOICE_JENNY", "").strip(),
    },
}

EMOTION_PROFILES = {
    "calma": {
        "label": "Calma",
        "rate": "-6%",
        "pitch": "-2Hz",
        "pause_dots": True,
        "stability": 0.62,
        "similarity_boost": 0.78,
        "style": 0.35,
        "desc": "più lenta, morbida e con pause naturali",
    },
    "veloce": {
        "label": "Veloce",
        "rate": "+7%",
        "pitch": "+2Hz",
        "pause_dots": False,
        "stability": 0.42,
        "similarity_boost": 0.75,
        "style": 0.55,
        "desc": "più rapida e sciolta",
    },
    "decisa": {
        "label": "Decisa",
        "rate": "+2%",
        "pitch": "-1Hz",
        "pause_dots": False,
        "stability": 0.52,
        "similarity_boost": 0.80,
        "style": 0.50,
        "desc": "più ferma e diretta",
    },
    "curiosa": {
        "label": "Curiosa",
        "rate": "+3%",
        "pitch": "+3Hz",
        "pause_dots": True,
        "stability": 0.38,
        "similarity_boost": 0.76,
        "style": 0.65,
        "desc": "intonazione più vivace e interrogativa",
    },
    "fredda": {
        "label": "Fredda",
        "rate": "-3%",
        "pitch": "-3Hz",
        "pause_dots": False,
        "stability": 0.70,
        "similarity_boost": 0.72,
        "style": 0.20,
        "desc": "più asciutta e con tono più basso",
    },
}

DEFAULT_VOICE = "elsa"
DEFAULT_EMOTION = "calma"

user_voices: dict[int, str] = {}
user_emotions: dict[int, str] = {}


def get_user_voice(user_id: int) -> str:
    return user_voices.get(user_id, DEFAULT_VOICE)


def get_user_emotion(user_id: int) -> str:
    return user_emotions.get(user_id, DEFAULT_EMOTION)


def shape_text_for_emotion(text: str, emotion: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    profile = EMOTION_PROFILES.get(emotion, EMOTION_PROFILES[DEFAULT_EMOTION])

    if profile["pause_dots"] and len(cleaned) > 12:
        cleaned = re.sub(r",\s+", "... ", cleaned)

    if emotion == "curiosa" and not cleaned.endswith("?"):
        cleaned = f"{cleaned}?"

    return cleaned


def build_control_keyboard(user_id: int) -> InlineKeyboardMarkup:
    current_voice = get_user_voice(user_id)
    current_emotion = get_user_emotion(user_id)

    voice_buttons: list[InlineKeyboardButton] = []
    for key, info in FEMALE_VOICES.items():
        prefix = "✅ " if key == current_voice else ""
        voice_buttons.append(
            InlineKeyboardButton(text=f"{prefix}{info['label']}", callback_data=f"set_voice:{key}")
        )

    voice_rows = [voice_buttons[i : i + 2] for i in range(0, len(voice_buttons), 2)]

    emotion_buttons: list[InlineKeyboardButton] = []
    for key, info in EMOTION_PROFILES.items():
        prefix = "✅ " if key == current_emotion else ""
        emotion_buttons.append(
            InlineKeyboardButton(text=f"{prefix}{info['label']}", callback_data=f"set_emotion:{key}")
        )

    emotion_rows = [emotion_buttons[i : i + 2] for i in range(0, len(emotion_buttons), 2)]

    return InlineKeyboardMarkup(voice_rows + emotion_rows)


def build_status_message(user_id: int) -> str:
    voice_key = get_user_voice(user_id)
    emotion_key = get_user_emotion(user_id)
    voice_label = FEMALE_VOICES[voice_key]["label"]
    emotion_label = EMOTION_PROFILES[emotion_key]["label"]
    engine_name = "ElevenLabs (se configurato per la voce)" if ELEVENLABS_API_KEY else "Edge-TTS (gratuito)"

    return (
        "🎙️ *Pannello Vocale Femminile*\n\n"
        f"• Voce attiva: *{voice_label}* (`{voice_key}`)\n"
        f"• Emozione attiva: *{emotion_label}* (`{emotion_key}`)\n"
        f"• Motore: *{engine_name}*\n\n"
        "Tocca un pulsante qui sotto per cambiare voce o emozione al volo, oppure scrivimi direttamente una frase breve per ricevere il vocale."
    )


async def synthesize_with_edge(text: str, voice_code: str, rate: str, pitch: str, output_path: str) -> None:
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice_code,
        rate=rate,
        pitch=pitch,
    )
    await communicate.save(output_path)


def _elevenlabs_request(text: str, voice_id: str, profile: dict, output_path: str) -> None:
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    payload = (
        '{"text": '
        + repr(text).replace("'", '"')
        + ', "model_id": "eleven_multilingual_v2", "voice_settings": {"stability": '
        + str(profile["stability"])
        + ', "similarity_boost": '
        + str(profile["similarity_boost"])
        + ', "style": '
        + str(profile["style"])
        + ', "use_speaker_boost": true}}'
    ).encode("utf-8")

    req = urlrequest.Request(
        url,
        data=payload,
        method="POST",
        headers={
            "xi-api-key": ELEVENLABS_API_KEY,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
    )
    with urlrequest.urlopen(req, timeout=25) as resp:
        audio_bytes = resp.read()

    with open(output_path, "wb") as f:
        f.write(audio_bytes)


async def generate_voice_file(text: str, voice_key: str, emotion_key: str, output_path: str) -> None:
    voice_info = FEMALE_VOICES.get(voice_key, FEMALE_VOICES[DEFAULT_VOICE])
    profile = EMOTION_PROFILES.get(emotion_key, EMOTION_PROFILES[DEFAULT_EMOTION])
    shaped_text = shape_text_for_emotion(text, emotion_key)

    if ELEVENLABS_API_KEY and voice_info.get("elevenlabs_id"):
        try:
            _elevenlabs_request(shaped_text, voice_info["elevenlabs_id"], profile, output_path)
            return
        except Exception:
            # Se ElevenLabs fallisce o finisce i crediti, ripiega su edge-tts senza bloccare il bot
            pass

    await synthesize_with_edge(
        text=shaped_text,
        voice_code=voice_info["edge"],
        rate=profile["rate"],
        pitch=profile["pitch"],
        output_path=output_path,
    )


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return

    user_id = update.effective_user.id
    await update.message.reply_text(
        build_status_message(user_id),
        parse_mode="Markdown",
        reply_markup=build_control_keyboard(user_id),
    )


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.from_user or not query.data:
        return

    user_id = query.from_user.id
    data = query.data

    if data.startswith("set_voice:"):
        chosen_voice = data.split(":", 1)[1]
        if chosen_voice in FEMALE_VOICES:
            user_voices[user_id] = chosen_voice
            await query.answer(f"Voce: {FEMALE_VOICES[chosen_voice]['label']}")
    elif data.startswith("set_emotion:"):
        chosen_emotion = data.split(":", 1)[1]
        if chosen_emotion in EMOTION_PROFILES:
            user_emotions[user_id] = chosen_emotion
            await query.answer(f"Emozione: {EMOTION_PROFILES[chosen_emotion]['label']}")

    try:
        await query.edit_message_text(
            text=build_status_message(user_id),
            parse_mode="Markdown",
            reply_markup=build_control_keyboard(user_id),
        )
    except Exception:
        pass


async def voce_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return

    user_id = update.effective_user.id
    if context.args:
        chosen = context.args[0].lower().strip()
        if chosen in FEMALE_VOICES:
            user_voices[user_id] = chosen
            await update.message.reply_text(
                f"Voce impostata su *{FEMALE_VOICES[chosen]['label']}*.",
                parse_mode="Markdown",
                reply_markup=build_control_keyboard(user_id),
            )
            return

    await update.message.reply_text(
        "Scegli la voce femminile dai pulsanti qui sotto:",
        reply_markup=build_control_keyboard(user_id),
    )


async def stile_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return

    user_id = update.effective_user.id
    if context.args:
        chosen = context.args[0].lower().strip()
        if chosen in EMOTION_PROFILES:
            user_emotions[user_id] = chosen
            await update.message.reply_text(
                f"Emozione impostata su *{EMOTION_PROFILES[chosen]['label']}*.",
                parse_mode="Markdown",
                reply_markup=build_control_keyboard(user_id),
            )
            return

    dettagli = "\n".join(f"• *{info['label']}* (`{k}`): {info['desc']}" for k, info in EMOTION_PROFILES.items())
    await update.message.reply_text(
        f"Scegli l'emozione dai pulsanti o con `/stile <nome>`:\n\n{dettagli}",
        parse_mode="Markdown",
        reply_markup=build_control_keyboard(user_id),
    )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text or not update.effective_user:
        return

    user_id = update.effective_user.id
    raw_text = update.message.text.strip()
    if not raw_text:
        return

    voice_key = get_user_voice(user_id)
    emotion_key = get_user_emotion(user_id)

    await update.message.chat.send_action(action=ChatAction.RECORD_VOICE)

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp_file:
            tmp_path = tmp_file.name

        await generate_voice_file(
            text=raw_text,
            voice_key=voice_key,
            emotion_key=emotion_key,
            output_path=tmp_path,
        )

        with open(tmp_path, "rb") as audio_file:
            await update.message.reply_voice(voice=audio_file)

    except Exception as exc:
        await update.message.reply_text(
            f"Errore durante la generazione del vocale: `{exc}`",
            parse_mode="Markdown",
        )
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def main() -> None:
    if not TOKEN:
        raise RuntimeError("Variabile d'ambiente BOT_TOKEN non impostata.")

    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("voce", voce_command))
    app.add_handler(CommandHandler("stile", stile_command))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("Bot attivo!", flush=True)
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
