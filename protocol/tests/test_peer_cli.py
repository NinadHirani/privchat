"""Run two actual desktop peers using loopback only and temporary identities."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CLI=Path(__file__).resolve().parents[1]/"tools"/"peer_cli.py"

def test_two_cli_peers_confirm_delivery():
    with tempfile.TemporaryDirectory() as folder:
        log=Path(folder)/"server.log"
        server_seed=Path(folder)/"server.seed"
        client_seed=Path(folder)/"client.seed"
        common=[sys.executable,str(CLI),"--bind","127.0.0.1","--no-beacon"]
        with log.open("w+") as output:
            server=subprocess.Popen(common+["--name","FixtureReceiver","--seed-file",str(server_seed)],stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT)
            try:
                import time
                for _ in range(100):
                    output.seek(0); text=output.read()
                    match=re.search(r"listening tcp/(\d+)",text)
                    if match: break
                    assert server.poll() is None,text
                    time.sleep(.05)
                else: raise AssertionError("Server failed to listen")
                result=subprocess.run(common+["--name","FixtureSender","--seed-file",str(client_seed),"--dial","127.0.0.1:"+match.group(1),"--script","synthetic one;synthetic two"],capture_output=True,text=True,timeout=25)
                assert result.returncode==0,result.stdout+result.stderr
                assert "Verified 2 delivery acknowledgements." in result.stdout
                output.seek(0); text=output.read()
                assert "[FixtureSender] synthetic one" in text
                assert "[FixtureSender] synthetic two" in text
                if os.name=="posix":
                    assert server_seed.stat().st_mode & 0o777 == 0o600
                    assert client_seed.stat().st_mode & 0o777 == 0o600
            finally:
                server.terminate();server.wait(timeout=5)

def test_script_without_peer_fails():
    with tempfile.TemporaryDirectory() as folder:
        result=subprocess.run([sys.executable,str(CLI),"--bind","127.0.0.1","--no-beacon","--seed-file",str(Path(folder)/"test.seed"),"--script","synthetic unsent","--script-timeout","0.2"],capture_output=True,text=True,timeout=5)
        assert result.returncode==1,result.stdout
        assert "not delivered" in result.stdout
        assert "Verified" not in result.stdout
