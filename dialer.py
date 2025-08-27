import pjsua as pj
import sys
import threading

# Logging callback
def log_cb(level, str, len):
    print(str)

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

def make_call(number, sip_user, sip_pass, sip_domain):
    lib = pj.Lib()

    try:
        lib.init(log_cfg=pj.LogConfig(level=3, callback=log_cb))
        lib.create_transport(pj.TransportType.UDP, pj.TransportConfig(5060))
        lib.start()

        acc_cfg = pj.AccountConfig(sip_domain, sip_user, sip_pass)
        acc = lib.create_account(acc_cfg)

        print("Registration complete, account:", acc.info().uri)

        call = acc.make_call(f"sip:{number}@{sip_domain}", MyCallCallback())

        # Wait for call to end
        t = threading.Event()
        try:
            t.wait()
        except KeyboardInterrupt:
            print("Hangup")
            call.hangup()

    except pj.Error as e:
        print("Exception:", str(e))
        lib.destroy()
        lib = None

if __name__ == "__main__":
    # Example usage:
    # python dialer.py sip_number my_username my_password sip.linphone.org
    if len(sys.argv) != 5:
        print("Usage: python dialer.py <number> <sip_user> <sip_pass> <sip_domain>")
        sys.exit(1)

    make_call(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
