#!/usr/bin/env python3
"""
PrivChat desktop test peer — speaks the exact wire protocol of the mobile app.
Use it to debug a phone from a laptop on the same Wi-Fi/hotspot (no internet needed).

  python3 tools/peer_cli.py --name Laptop            # announce + accept connections
  python3 tools/peer_cli.py --name Laptop --dial 192.168.1.23:40123

Type a line + Enter to send it to every connected peer. Ctrl+C to quit.
Identity is kept in ~/.privchat_cli_seed (delete it for a fresh identity).
"""
import argparse, json, os, socket, sys, threading, time, uuid
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from privchat_protocol import Identity, Session, encode_frame, FrameDecoder, KIND_HELLO, KIND_ENC, safety_number

UDP_PORT = 47474

class Peer:
    def __init__(self, ident, name, sock, log):
        self.s, self.sess, self.log = sock, Session(ident, name), log
        self.lock = threading.Lock()
        self.ready = threading.Event()

    def run(self, on_env):
        dec = FrameDecoder()
        try:
            self.s.sendall(encode_frame(KIND_HELLO, self.sess.hello()))
            while True:
                d = self.s.recv(65536)
                if not d: break
                dec.feed(d)
                for f in dec.frames():
                    if f.kind == KIND_HELLO:
                        if self.ready.is_set(): raise ValueError("duplicate HELLO")
                        h = self.sess.accept(f.payload)
                        self.log(f"✔ secure session with {h.name} ({h.user_id[:8]}…)\n  safety number: "
                                 f"{safety_number(self.sess.ident.ed_pk, h.ed_pk)}")
                        self.ready.set()
                    elif f.kind == KIND_ENC and self.ready.is_set():
                        pt, body = self.sess.decrypt(f.payload)
                        if pt == 1: on_env(self, json.loads(body))
                    else: raise ValueError("unexpected frame")
        except Exception as e:
            self.log(f"connection closed: {e}")
        finally:
            self.ready.clear()
            self.s.close()

    def send(self, env):
        with self.lock:
            self.s.sendall(encode_frame(KIND_ENC, self.sess.encrypt_json(env)))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="Desktop")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--bind", default="0.0.0.0", help="bind address (127.0.0.1 for local tests)")
    ap.add_argument("--dial")
    ap.add_argument("--seed-file", default=os.path.expanduser("~/.privchat_cli_seed"))
    ap.add_argument("--no-beacon", action="store_true")
    ap.add_argument("--script", help="send these ';'-separated lines after connecting, then exit")
    ap.add_argument("--script-timeout", type=float, default=10, help="seconds to wait for a peer or delivery acknowledgement")
    a = ap.parse_args()
    if not 0.1 <= a.script_timeout <= 30: ap.error("script timeout must be between 0.1 and 30 seconds")
    if a.bind == "127.0.0.1" and not a.no_beacon: ap.error("loopback tests require --no-beacon")

    if os.path.exists(a.seed_file): seed = open(a.seed_file, "rb").read()
    else:
        seed = os.urandom(32)
        fd = os.open(a.seed_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as seed_out: seed_out.write(seed)
    ident = Identity.from_seed(seed)
    peers, plock = [], threading.Lock()
    deliveries, delivery_lock = set(), threading.Condition()
    log = lambda m: print(m, flush=True)

    def on_env(p, env):
        t = env.get("type")
        who = p.sess.peer.name
        if t == "chat":
            body = env.get("body", {})
            log(f"[{who}] {body.get('text') or env.get('kind')}")
            p.send({"type": "ack", "ids": [env["id"]], "state": "delivered"})
        elif t == "ack":
            if a.script and env.get("state") == "delivered":
                with delivery_lock:
                    for mid in env.get("ids", []):
                        if isinstance(mid, str): deliveries.add((p, mid))
                    delivery_lock.notify_all()
            log(f"  ✓ {env.get('state', 'unknown')}")
        elif t == "typing": pass
        else: log(f"  ({who} sent {t})")

    def adopt(sock):
        p = Peer(ident, a.name, sock, log)
        with plock: peers.append(p)
        def run_peer():
            try: p.run(on_env)
            finally:
                with plock:
                    if p in peers: peers.remove(p)
        threading.Thread(target=run_peer, daemon=True).start()
        return p

    srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((a.bind, a.port)); srv.listen(8)
    port = srv.getsockname()[1]
    log(f"PrivChat CLI  user_id={ident.user_id}  listening tcp/{port}")
    def accept_peers():
        while True: adopt(srv.accept()[0])
    threading.Thread(target=accept_peers, daemon=True).start()

    if not a.no_beacon:
        def beacon():
            u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            msg = json.dumps({"app": "privchat", "v": 1, "uid": ident.user_id, "name": a.name, "port": port}).encode()
            while True:
                try: u.sendto(msg, ("255.255.255.255", UDP_PORT))
                except OSError: pass
                time.sleep(4)
        threading.Thread(target=beacon, daemon=True).start()

    if a.dial:
        h, pt = a.dial.rsplit(":", 1)
        sock = socket.create_connection((h, int(pt)), timeout=6)
        sock.settimeout(None)
        adopt(sock)

    def send_text(text):
        env = {"type": "chat", "id": str(uuid.uuid4()), "ts": int(time.time() * 1000), "kind": "text", "body": {"text": text}}
        sent = set()
        with plock:
            ready = [p for p in peers if p.ready.is_set()]
        for p in ready:
            try:
                p.send(env)
                sent.add((p, env["id"]))
            except OSError: pass
        return sent

    if a.script:
        deadline = time.monotonic() + a.script_timeout
        while time.monotonic() < deadline:
            with plock:
                if any(p.ready.is_set() for p in peers): break
            time.sleep(0.05)
        expected = set()
        for line in a.script.split(";"):
            sent = send_text(line)
            if not sent:
                log("No connected peer; script not delivered.")
                return 1
            expected.update(sent)
        with delivery_lock:
            delivered = delivery_lock.wait_for(lambda: expected <= deliveries, timeout=a.script_timeout)
        if not delivered:
            log("Delivery confirmation timed out.")
            return 1
        log(f"Verified {len(expected)} delivery acknowledgements.")
        return 0
    try:
        for line in sys.stdin:
            if line.strip(): send_text(line.rstrip("\n"))
        while True: time.sleep(1)
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    sys.exit(main())
