import subprocess
import threading


def _run(cmd, timeout=15):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", "Command timed out"
    except FileNotFoundError:
        return -1, "", f"Command not found: {cmd[0]}"


class WifiManager:

    def scan_networks(self):
        _run(["sudo", "nmcli", "device", "wifi", "rescan"], timeout=8)
        code, out, _ = _run([
            "sudo", "nmcli", "-t", "-f",
            "SSID,SIGNAL,SECURITY,FREQ,IN-USE",
            "device", "wifi", "list"
        ])
        networks = []
        seen = set()
        if code == 0:
            for line in out.splitlines():
                parts = line.split(":")
                if len(parts) < 4:
                    continue
                ssid = parts[0].strip()
                if not ssid or ssid in seen:
                    continue
                seen.add(ssid)
                try:
                    signal = int(parts[1])
                except ValueError:
                    signal = 0
                security = parts[2].strip()
                freq = parts[3].strip()
                in_use = len(parts) > 4 and parts[4].strip() == "*"
                networks.append({
                    "ssid": ssid,
                    "signal": signal,
                    "security": security,
                    "frequency": freq,
                    "in_use": in_use,
                    "secured": bool(security and security != "--"),
                })
        networks.sort(key=lambda n: (-n["in_use"], -n["signal"]))
        return networks

    def is_saved(self, ssid):
        """Check if NetworkManager already has a saved profile for this SSID."""
        code, out, _ = _run(["sudo", "nmcli", "-t", "-f",
                              "NAME", "connection", "show"])
        if code == 0:
            for name in out.splitlines():
                if ssid.lower() in name.lower():
                    return True
        return False

    def _delete_stale_profile(self, ssid):
        """Delete any saved NetworkManager profile for this SSID."""
        code, out, _ = _run(["sudo", "nmcli", "-t", "-f",
                              "NAME", "connection", "show"])
        if code == 0:
            for name in out.splitlines():
                if ssid.lower() in name.lower():
                    _run(["sudo", "nmcli", "connection",
                          "delete", name], timeout=10)

    def connect(self, ssid, password, on_success, on_error):
        def _worker():
            cmd = ["sudo", "nmcli", "device", "wifi", "connect", ssid]
            if password:
                cmd += ["password", password]
            code, out, err = _run(cmd, timeout=30)

            # If failed due to stale profile, delete and retry
            if code != 0 and ("property is missing" in err or
                              "profile" in err.lower() or
                              "802-11" in err):
                self._delete_stale_profile(ssid)
                code, out, err = _run(cmd, timeout=30)

            if code == 0:
                on_success(ssid)
            else:
                msg = err or out or "Connection failed"
                if "Secrets were required" in msg or "No suitable" in msg:
                    msg = "Wrong password"
                elif "not found" in msg.lower():
                    msg = f"Network '{ssid}' not found"
                elif "property is missing" in msg:
                    msg = "Profile error — try again"
                on_error(msg)

        threading.Thread(target=_worker, daemon=True).start()

    def current_ssid(self):
        code, out, _ = _run(["sudo", "nmcli", "-t", "-f",
                              "ACTIVE,SSID", "device", "wifi"])
        if code == 0:
            for line in out.splitlines():
                parts = line.split(":")
                if len(parts) >= 2 and parts[0] == "yes":
                    return parts[1]
        return ""
