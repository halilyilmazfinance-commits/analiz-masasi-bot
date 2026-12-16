"""Offline privacy guard. Do not print matching text or filenames."""
import re
import subprocess as sp
import sys

def git(*args):
    return sp.check_output(["git", *args])

patterns = [
    rb"AIza[\w-]{35}|gh[pousr]_\w{30,}|github_pat_\w{40,}",
    rb"\b\d{7,12}:[\w-]{33,}|-----BEGIN [A-Z ]*PRIVATE KEY",
    rb"cloudinary://[^ \n]+@|Bearer [\w.-]{25,}|eyJ[\w-]{12,}\.[\w-]{12,}\.[\w-]{12,}",
    rb"""(?i)\b(?:buffer_api_key|gemini_api_key|cloudinary_api_secret|telegram_bot_token|telegram_chat_id|cloudinary_api_key|api_secret|access_token|password)["']?\s*[:=]\s*["']?[\w-]{9,}""",
    rb"(?i)[\w.+-]+@(?:gmail|hotmail|outlook)\.com\b",
]
def check(data):
    for idx,rule in enumerate(patterns):
        if re.search(rule,data):
            sys.exit("Privacy check blocked a possible disclosure. Rule %d" % (idx+1))

if __name__=="__main__":
    staged="--staged" in sys.argv
    if not staged:
        check(git("log","-1","--format=%ae%n%ce%n%B"))
    for path in git("ls-files","-z").decode().split("\0"):
        if not path or (staged and path!="state.json"):
            continue
        if re.search(r"(?i)(^|/)(\.env($|\.)|id_rsa$|credentials\.json$)|\.(pem|p12|key)$",path):
            sys.exit("Private file type blocked")
        if not path.lower().endswith((".jpg",".png",".ttf",".woff2")):
            check(git("show",":"+path))
    print("Privacy check passed")
