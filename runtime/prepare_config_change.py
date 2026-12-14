"""Complete the Homepute settings-change event while Terraria is still serving players."""
import json
import os
from pathlib import Path
import time
from urllib.request import Request, urlopen


def command(line):
    url = "http://127.0.0.1:" + os.environ.get("HOMEPUTE_CHANNEL_PORT", "8080") + "/actions/console"
    request = Request(url, data=json.dumps({"command": line}).encode(), headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + os.environ["HOMEPUTE_API_TOKEN"],
        "X-Homepute-Deployment": os.environ["HOMEPUTE_DEPLOYMENT_ID"],
    })
    with urlopen(request, timeout=5) as response:
        if response.status != 200:
            raise RuntimeError("Terraria console did not accept the command")


def save_stamp(world):
    stat = world.stat()
    return stat.st_ino, stat.st_mtime_ns


def main():
    world = Path("/config/homepute.wld")
    command("say This server will restart in 60 seconds to apply changed settings. Your world will be saved.")
    time.sleep(60)
    before = save_stamp(world)
    command("save")
    deadline = time.monotonic() + 50
    while time.monotonic() < deadline:
        try:
            if save_stamp(world) != before:
                return
        except FileNotFoundError:
            pass  # Terraria is rotating the world file.
        time.sleep(0.25)
    raise RuntimeError("Terraria did not confirm a world save in time")


if __name__ == "__main__":
    main()
