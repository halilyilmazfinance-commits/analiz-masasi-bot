"""Resolve only the owner's named private recipient. Never change webhook or consume updates."""
import os
import requests

TARGET="kazanankl"


def notify(message):
    token=os.environ.get("TELEGRAM_BOT_TOKEN","").strip()
    configured=os.environ.get("TELEGRAM_CHAT_ID","").strip()
    if not token: return False
    def api(method,**payload):
        reply=requests.post("https://api.telegram.org/bot"+token+"/"+method,json=payload,timeout=10)
        return reply.json().get("result") if reply.ok else None
    try:
        chat=api("getChat",chat_id=configured) if configured else None
        user=None
        if chat and chat.get("type")=="private" and chat.get("username","").casefold()==TARGET:
            user=chat["id"]
        elif chat and chat.get("type") in ("group","supergroup","channel"):
            for member in api("getChatAdministrators",chat_id=chat["id"]) or []:
                u=member["user"]
                if not u.get("is_bot") and u.get("username","").casefold()==TARGET:
                    user=u["id"]
                    break
        if not user:
            identity=api("getMe") or {}
            print("Özel rapor hedefi eşleştirilemedi. Yönetici botu:",identity.get("username","erişilemedi"))
            return False
        delivered=api("sendMessage",chat_id=user,text=message[:4000])
        if not delivered:
            identity=api("getMe") or {}
            print("Özel rapor teslim edilemedi. Yönetici botu:",identity.get("username","erişilemedi"))
        return bool(delivered and delivered.get("chat",{}).get("type")=="private" and delivered["chat"]["id"]==user)
    except (requests.RequestException,ValueError,KeyError):
        return False
