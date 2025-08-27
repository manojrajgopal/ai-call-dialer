from fastapi import FastAPI
import pjsua as pj
import threading

app = FastAPI()

# ========== SIP CONFIG ==========
SIP_USER = "manojrajgopalachar"        # replace with your Linphone username
SIP_PASS = "Manoj@2002"        # replace with your Linphone password
SIP_DOMAIN = "sip.linphone.org"   # Linphone SIP server
# ================================

# Logging
def log_cb(level, msg, length):
    print(msg)

# Call callback
class MyCallCallback(pj.CallCallback):
    def __init__(self, call=None):
        pj.CallCallback.__init__(self, call)

    def on_state(self):
        print("Call with", self.call.info().remote_uri)
        print("Call state:", self.call.info().state_text)

    def on_media_state(self):
        if self.call.info().media_state == pj.MediaState.ACTIVE:
            call_slot = self.call.info().conf_slot
            pj.Lib.instance().conf_connect(call_slot, 0)
            pj.Lib.instance().conf_connect(0, call_slot)
            print("Media is active")

# Initialize SIP lib
lib = pj.Lib()
try:
    lib.init(log_cfg=pj.LogConfig(level=3, callback=log_cb))
    lib.create_transport(pj.TransportType.UDP, pj.TransportConfig(5060))
    lib.start()

    acc_cfg = pj.AccountConfig(SIP_DOMAIN, SIP_USER, SIP_PASS)
    acc = lib.create_account(acc_cfg)
    print("✅ Registered with SIP server:", acc.info().uri)

except pj.Error as e:
    print("❌ SIP Init Error:", str(e))

@app.get("/")
def root():
    return {"status": "AI Call Dialer Backend Running"}

@app.get("/call")
def make_call(number: str):
    try:
        uri = f"sip:{number}@{SIP_DOMAIN}"
        acc.make_call(uri, MyCallCallback())
        return {"message": f"Calling {number} via SIP..."}
    except Exception as e:
        return {"error": str(e)}
