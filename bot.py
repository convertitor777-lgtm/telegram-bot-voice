import os
import tempfile
import edge_tts
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

BOT_TOKEN = "9027680616:AAGAKkJTap2Ahz4KXp2hvuB8SJfvrwu-VEM"

VOICES = {
    "elsa": "it-IT-ElsaNeural",
    "fabiola": "it-IT-FabiolaNeural",
    "isabella": "it-IT-IsabellaNeural"
}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.setdefault("voice", "elsa")
    await update.message.reply_text(
        "Inviami un testo e lo trasformerò in un vocale!\n\n"
        "Cambia voce con:\n"
        "/voce elsa\n"
        "/voce fabiola\n"
        "/voce isabella"
    )

async def set_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args or context.args[0].lower() not in VOICES:
        await update.message.reply_text("Scrivi: /voce elsa, /voce fabiola oppure /voce isabella")
        return
    scelta = context.args[0].lower()
    context.user_data["voice"] = scelta
    await update.message.reply_text(f"Voce impostata su: {scelta.capitalize()}")

async def text_to_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    testo = update.message.text.strip()
    if not testo:
        return

    voce_scelta = VOICES[context.user_data.get("voice", "elsa")]
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="record_voice")

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        communicate = edge_tts.Communicate(text=testo, voice=voce_scelta)
        await communicate.save(tmp_path)
        with open(tmp_path, "rb") as audio:
            await update.message.reply_voice(voice=audio)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

app = ApplicationBuilder().token(BOT_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("voce", set_voice))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_to_voice))

print("Bot attivo!")
app.run_polling()
