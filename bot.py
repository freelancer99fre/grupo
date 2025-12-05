import asyncio
import re
import os
import random
import requests
import urllib.parse
from telethon import TelegramClient, events


# ========================================================
# CONFIGURAÇÕES TELEGRAM
# ========================================================
api_id = 29364301
api_hash = "baea396d01518b26564b436b282619fe"
phone = "+5524998821104"

grupos_origem = [
    -5006138150,
    -1001871052396,
    -1001987091586,
    -1001836277485,
    -1001587852524,
]

grupo_destino = -5088945985


# ========================================================
# CONFIGURAÇÕES WHATSAPP EVOLUTION
# ========================================================
EVOLUTION_TEXT_URL  = "https://grupo-promo-evolution-api.sxprlh.easypanel.host/message/sendText/mayck"
EVOLUTION_MEDIA_URL = "https://grupo-promo-evolution-api.sxprlh.easypanel.host/message/sendMedia/mayck"

WHATSAPP_GRUPO_ID = "120363400583013209@g.us"
EVOLUTION_HEADERS = {"apikey": "3i2BDX1oURTOgdXXiEvQTLpbYqop2mP6"}


# ========================================================
# AFILIADOS — MERCADO LIVRE
# ========================================================
MELI_CLIENT_ID = "6968328651205585"
MELI_API_KEY = "YONIKVISONPRv2GEvMbITADtVLy2aPnD"


# ========================================================
# FILA GLOBAL
# ========================================================
fila_mensagens = []


# ========================================================
# DETECTAR TIPO DE MÍDIA
# ========================================================
def detectar_mediatype(filepath):
    f = filepath.lower()
    if f.endswith((".jpg", ".jpeg", ".png", ".webp")):
        return "image"
    if f.endswith((".mp4", ".mov", ".mkv", ".avi")):
        return "video"
    if f.endswith((".mp3", ".wav", ".ogg")):
        return "audio"
    return "document"


# ========================================================
# ENVIAR TEXTO PARA WHATSAPP
# ========================================================
def enviar_whatsapp_texto(texto):
    try:
        payload = {"number": WHATSAPP_GRUPO_ID, "text": texto}
        r = requests.post(EVOLUTION_TEXT_URL, json=payload, headers=EVOLUTION_HEADERS, timeout=15)
        print("📤 Evolution texto:", r.text)
    except Exception as e:
        print("❌ Erro Evolution texto:", e)


# ========================================================
# ENVIAR MÍDIA PARA WHATSAPP
# ========================================================
def enviar_whatsapp_midias(filepath, legenda):
    try:
        mediatype = detectar_mediatype(filepath)
        with open(filepath, "rb") as f:
            files = {"file": f}
            payload = {"number": WHATSAPP_GRUPO_ID, "caption": legenda, "mediatype": mediatype}

            r = requests.post(EVOLUTION_MEDIA_URL, data=payload, files=files,
                              headers=EVOLUTION_HEADERS, timeout=40)
            print("📤 Evolution mídia:", r.text)

    except Exception as e:
        print("❌ Erro Evolution mídia:", e)


# ========================================================
# LIMPAR LINKS
# ========================================================
def limpar_parametros(url):
    url = re.sub(
        r"(\?|&)(utm_[^=]+|aff_[^=]+|tag=[^&]+|sp_atk|mobile|mmp_pid|uls_trackid|gads_[^=]+)=[^&]+",
        "",
        url, flags=re.IGNORECASE
    )
    return url.replace("?&", "?").rstrip("?&")


# ========================================================
# CONVERTER MERCADO LIVRE
# ========================================================
def converter_mercado_livre(texto):
    links = re.findall(r"(https?://[^\s]*mercadolivre[^\s]*)", texto)
    if not links:
        return None

    for link in links:
        clean = limpar_parametros(link)

        api_url = (
            f"https://api.mercadolibre.com/publisher/promotions/link?"
            f"client_id={MELI_CLIENT_ID}&api_key={MELI_API_KEY}&url={urllib.parse.quote(clean)}"
        )

        try:
            r = requests.get(api_url, timeout=10)
            data = r.json()
            if "promotion_link" in data:
                texto = texto.replace(link, data["promotion_link"])
                continue

        except:
            pass

        texto = texto.replace(link, f"{clean}?_xcmlm=client-{MELI_CLIENT_ID}")

    return texto


# ========================================================
# ORGANIZAR TEXTO (TELEGRAM E WHATSAPP)
# ========================================================
def organizar_oferta(texto):
    linhas = [l.strip() for l in texto.split("\n") if l.strip()]
    titulo = next((l for l in linhas if len(l) > 8 and not l.startswith("http")), "Oferta Mercado Livre")
    preco = re.search(r"(R\$\s?\d+[\.,]?\d*)", texto)
    link  = re.search(r"(https?://[^\s]+)", texto)

    # Telegram — SEM negrito, COM emojis
    telegram = f"""
🛒 Oferta Mercado Livre
⭐ {titulo}
💰 Preço: {preco.group(1) if preco else "Não informado"}
🔗 Link: {link.group(1) if link else "Nenhum link encontrado"}
""".strip()

    # WhatsApp — COM formatação
    whatsapp = f"""
🛒 *Oferta Mercado Livre*
⭐ *{titulo}*
💰 *Preço:* {preco.group(1) if preco else "Não informado"}
🔗 *Link:* {link.group(1) if link else "Nenhum link encontrado"}
""".strip()

    return telegram, whatsapp


# ========================================================
# PROCESSAMENTOS
# ========================================================
def processar_mensagem(texto):
    convertido = converter_mercado_livre(texto)
    if not convertido:
        return None
    return organizar_oferta(convertido)


# ========================================================
# TEMPORIZADOR — A CADA 10 MINUTOS ENVIA 1 MENSAGEM RANDOM
# ========================================================
async def temporizador(client):
    while True:
        await asyncio.sleep(600)  # 10 minutos

        if not fila_mensagens:
            print("⏳ Nenhuma mensagem na fila.")
            continue

        # Escolher 1 mensagem aleatória
        item = random.choice(fila_mensagens)
        fila_mensagens.remove(item)

        print("🔥 Enviando mensagem sorteada...")

        try:
            # SEM mídia
            if not item["arquivo"]:
                await client.send_message(grupo_destino, item["telegram"])
                enviar_whatsapp_texto(item["whatsapp"])
            else:
                await client.send_file(grupo_destino, item["arquivo"], caption=item["telegram"])
                enviar_whatsapp_midias(item["arquivo"], item["whatsapp"])

                # deletar arquivo local
                if os.path.exists(item["arquivo"]):
                    os.remove(item["arquivo"])
                    print("🗑 Arquivo deletado:", item["arquivo"])

        except Exception as e:
            print("❌ Erro ao enviar sorteada:", e)


# ========================================================
# BOT PRINCIPAL — RECEBE → SALVA NA FILA
# ========================================================
async def main():
    client = TelegramClient("session_ofertas_auto", api_id, api_hash)
    await client.start(phone)

    print("\n🟢 BOT INICIADO — FILA + TEMPORIZADOR + MERCADO LIVRE 🔥\n")

    @client.on(events.NewMessage(chats=grupos_origem))
    async def handler(event):
        msg = event.message
        texto = msg.message or ""

        resultado = processar_mensagem(texto)
        if not resultado:
            print("⚠ Ignorado (não é Mercado Livre)")
            return

        telegram_texto, whatsapp_texto = resultado

        arquivo = None
        if msg.media:
            arquivo = await msg.download_media()

        fila_mensagens.append({
            "telegram": telegram_texto,
            "whatsapp": whatsapp_texto,
            "arquivo": arquivo
        })

        print("📥 Mensagem adicionada na fila. Total:", len(fila_mensagens))

    await asyncio.gather(
        client.run_until_disconnected(),
        temporizador(client)
    )


if __name__ == "__main__":
    asyncio.run(main())
