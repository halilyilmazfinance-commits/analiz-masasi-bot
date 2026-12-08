"""Read publisher feeds or dated articles from configured official newsrooms."""
import calendar
import hashlib
import json
import re
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit

import feedparser
import requests

from newsroom import cooldown, parse_entry


def same_host(url,host):
    p=urlsplit(url)
    return p.scheme=="https" and (p.hostname==host or (p.hostname or "").endswith("."+host))


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
        self.meta={}
        self.scripts=[]
        self.ld=False

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="a" and a.get("href"): self.links.append(a["href"])
        if tag=="meta" and a.get("content"):
            self.meta[a.get("property") or a.get("name")]=a["content"]
        if tag=="script":
            self.ld=a.get("type")=="application/ld+json"
            if self.ld: self.scripts.append("")

    def handle_data(self,data):
        if self.ld: self.scripts[-1]+=data

    def handle_endtag(self,tag):
        if tag=="script": self.ld=False


def article(html,url):
    page=Page()
    page.feed(html)
    title=page.meta.get("og:title")
    date=page.meta.get("article:published_time")
    summary=page.meta.get("og:description","")
    for raw in page.scripts:
        try: data=json.loads(raw)
        except ValueError: continue
        stack=data[:] if isinstance(data,list) else [data]
        while stack:
            node=stack.pop()
            if not isinstance(node,dict): continue
            stack.extend(node.get("@graph",[]) if isinstance(node.get("@graph"),list) else [])
            if node.get("@type") not in ("Article","NewsArticle","BlogPosting","Report"): continue
            title=title or node.get("headline")
            date=date or node.get("datePublished")
    if not isinstance(date,str) or "T" not in date or not isinstance(title,str): return None
    try: dt=datetime.fromisoformat(date.replace("Z","+00:00"))
    except ValueError: return None
    if dt.utcoffset() is None: return None
    return dict(title=title,summary=summary,link=url,published_parsed=dt.utctimetuple())


def read(source,prev,now):
    name=source["name"]
    fingerprint=hashlib.sha256(json.dumps(source,sort_keys=True).encode()).hexdigest()[:16]
    if prev.get("fingerprint")==fingerprint and now<prev.get("after",0):
        return name,[],prev,0,0
    def fetch(url):
        r=requests.get(url,timeout=(5,15),headers={"User-Agent":"AnalizMasasi/2 public economic news reader"})
        r.raise_for_status()
        if not same_host(r.url,source["host"]): raise ValueError("Beklenmeyen yayıncı alan adı")
        return r
    try:
        resp=fetch(source["url"])
        if source.get("list_pattern"):
            page=Page()
            page.feed(resp.text)
            urls=dict.fromkeys(urljoin(resp.url,href).split("#")[0] for href in page.links)
            selected=[u for u in urls if same_host(u,source["host"]) and re.search(source["list_pattern"],urlsplit(u).path,re.I)]
            entries=[]
            for url in selected[:4]:
                r=fetch(url)
                entry=article(r.text,r.url)
                if entry: entries.append(entry)
        else: entries=feedparser.parse(resp.content).entries[:60]
        valid=[e for e in entries if same_host(e.get("link",""),source["host"]) and e.get("title") and (e.get("published_parsed") or e.get("updated_parsed"))]
        if not valid: raise ValueError("Tarihli yayıncı kaydı yok")
        dated=[e for e in valid if not source.get("filter") or re.search(source["filter"],e["title"]+" "+e.get("link",""),re.I)]
        rows=[parse_entry(e,source,now) for e in dated]
        rows=[r for r in rows if r]
        latest=max(calendar.timegm(e.get("published_parsed") or e["updated_parsed"]) for e in valid)
        status=dict(status="ok",after=now+1800 if source.get("list_pattern") else 0,eligible=len(rows),dated=len(valid),latest=latest)
        stale=sum(now-calendar.timegm(e.get("published_parsed") or e["updated_parsed"])>21600 for e in dated)
        total=len(dated)
    except (ValueError,requests.RequestException) as exc:
        response=getattr(exc,"response",None)
        reason="HTTP "+str(response.status_code) if response is not None else (str(exc) if isinstance(exc,ValueError) else type(exc).__name__)
        status=dict(status=reason,eligible=0,after=cooldown(response) if response is not None else now+3600)
        rows,total,stale=[],0,0
    status.update(fingerprint=fingerprint,checked=now)
    return name,rows,status,total,stale
