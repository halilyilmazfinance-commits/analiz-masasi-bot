import math
import os
import requests

def upload_limit(state, now):
    if now < state.get("uploads_after",0):
        return 0
    meter=state.get("media_meter",{})
    if now>=meter.get("after",0):
        limit=40
        try:
            host=os.environ["CLOUDINARY_CLOUD_NAME"]
            auth=(os.environ["CLOUDINARY_API_KEY"],os.environ["CLOUDINARY_API_SECRET"])
            r=requests.get(f"https://api.cloudinary.com/v1_1/{host}/usage",auth=auth,timeout=6)
            r.raise_for_status()
            usage=r.json()
            if str(usage.get("plan","")).casefold()=="free":
                used=float(usage["credits"]["usage"])
                total=float(usage["credits"]["limit"])
                if math.isfinite(used) and 0<=used and total>0:
                    limit=360 if used/total<0.7 else 0
        except (requests.RequestException,KeyError,ValueError,TypeError):
            pass
        meter=state["media_meter"]={"limit":limit,"after":now+3600}
    return meter["limit"]
