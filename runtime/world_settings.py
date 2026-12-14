"""Vanilla server configuration and offline desktop world difficulty changes."""
import hashlib
import os
from pathlib import Path
import secrets
import struct
import tempfile


def _string(data, pos):
    length = 0
    for shift in range(0, 35, 7):
        byte = data[pos]
        pos += 1
        length |= (byte & 127) << shift
        if byte < 128:
            if length > 4096 or pos + length > len(data):
                break
            return data[pos:pos + length].decode("utf-8"), pos + length
    raise ValueError("Invalid world string")


class UnsupportedDifficultyVersion(ValueError):
    """The game may still open this world without changing its difficulty."""


def difficulty_field(data):
    """Locate the game mode using the section directory and validate the world footer."""
    version, = struct.unpack_from("<i", data)
    if data[4:12] != b"relogic\x02":
        raise ValueError("Invalid Terraria world signature")
    if not (209 <= version <= 326 or version == 329):
        raise UnsupportedDifficultyVersion(f"Difficulty was kept. World format {version} is unsupported for editing.")
    count, = struct.unpack_from("<H", data, 24)
    if not 7 <= count <= 32:
        raise ValueError("Invalid world section directory")
    sections = struct.unpack_from(f"<{count}i", data, 26)
    if not (26 + count * 4 < sections[0] and sections[-1] < len(data)
            and all(a <= b for a, b in zip(sections, sections[1:]))):
        raise ValueError("Invalid world sections")
    name, pos = _string(data, sections[0])
    _, pos = _string(data, pos)  # Seed
    pos += 8 + 16  # Generator version and world GUID
    world_id, _, _, _, _, height, width, mode = struct.unpack_from("<8i", data, pos)
    footer = sections[-1]
    footer_name, end = _string(data, footer + 1)
    if (pos + 32 > sections[1] or height <= 0 or width <= 0 or mode not in range(4)
            or data[footer] != 1 or name != footer_name or end + 4 != len(data)
            or struct.unpack_from("<i", data, end)[0] != world_id):
        raise ValueError("World header and footer could not be verified")
    return pos + 28, mode


def _write_atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            out.close()
            os.replace(out.name, path)
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            Path(out.name).unlink(missing_ok=True)


def apply_difficulty(path, choice):
    """Called while the game is stopped. Keep the original and change only GameMode."""
    if choice == "keep":
        return
    if choice not in ("0", "1", "2", "3"):
        raise ValueError("Invalid Terraria world difficulty")
    if not path.exists():
        return  # The server's difficulty= setting applies during world generation.
    data = path.read_bytes()
    offset, current = difficulty_field(data)
    if current == int(choice):
        return
    folder = path.parent / "difficulty-backups"
    folder.mkdir(mode=0o700, exist_ok=True)
    backup = folder / (hashlib.sha256(data).hexdigest() + ".wld")
    if not backup.exists():
        _write_atomic(backup, data)
    if backup.read_bytes() != data:
        raise ValueError("Difficulty backup failed verification")
    changed = data[:offset] + struct.pack("<i", int(choice)) + data[offset + 4:]
    if difficulty_field(changed) != (offset, int(choice)):
        raise ValueError("Difficulty failed verification")
    _write_atomic(path, changed)


SPECIAL_SEEDS = ("celebration", "theconstant", "notthebees", "notraps", "fortheworthy", "remix", "drunk", "zenith")
JOURNEY_POWERS = (
    "time_setfrozen", "time_setdawn", "time_setnoon", "time_setdusk", "time_setmidnight", "godmode",
    "wind_setstrength", "rain_setstrength", "time_setspeed", "rain_setfrozen", "wind_setfrozen",
    "increaseplacementrange", "setdifficulty", "biomespread_setfrozen", "setspawnrate",
)


def world_config(env, size, difficulty):
    def flag(key, default="false"):
        value = env.get(key, default).lower()
        if value not in ("true", "false", "1", "0"):
            raise ValueError("Invalid boolean for " + key)
        return value in ("true", "1")

    def integer(key, default, low, high):
        value = int(env.get(key, default))
        if not low <= value <= high:
            raise ValueError("Invalid number for " + key)
        return value

    if difficulty not in ("keep", "0", "1", "2", "3"):
        raise ValueError("Invalid Terraria world difficulty")
    mode = "0" if difficulty == "keep" else difficulty
    seed = env.get("TERRARIA_SEED", "").strip()
    if len(seed) > 128 or any(ord(c) < 32 for c in seed):
        raise ValueError("Use a single-line world seed of at most 128 characters")
    evil = integer("TERRARIA_EVIL", "0", 0, 2)
    # A full Terraria seed also encodes size, difficulty (one-based) and evil.
    # Preserve pasted seed presets unless the user selected a field explicitly.
    parts = seed.split(".", 3)
    preset = (len(parts) == 4 and parts[0] in ("1", "2", "3") and parts[1] in ("1", "2", "3", "4")
              and parts[2] in ("1", "2") and bool(parts[3]))
    if preset:
        chosen_mode = parts[1] if difficulty == "keep" else str(int(mode) + 1)
        seed = f"{parts[0]}.{chosen_mode}.{evil or parts[2]}.{parts[3]}"
    elif evil:
        seed = f"{size}.{int(mode) + 1}.{evil}.{seed or secrets.randbelow(2147483647)}"
    lines = [f"difficulty={mode}"]
    if seed:
        lines.append("seed=" + seed)
    for key in SPECIAL_SEEDS:
        if flag("TERRARIA_SEED_" + key.upper()):
            lines.append("seed_" + key + "=1")
    for key in JOURNEY_POWERS:
        permission = integer("TERRARIA_JOURNEY_" + key.upper(), "2", 0, 2)
        lines.append(f"journeypermission_{key}={permission}")
    lines.extend([
        f"worldrollbackstokeep={integer('TERRARIA_ROLLBACKS', '2', 1, 99)}",
        f"npcstream={integer('TERRARIA_NPC_STREAM', '60', 0, 255)}",
        f"secure={int(flag('TERRARIA_SECURE', 'true'))}",
    ])
    if flag("TERRARIA_SLOW_LIQUIDS"):
        lines.append("slowliquids=1")
    return lines


def announcement_args(env):
    enabled = env.get("TERRARIA_ANNOUNCEMENTS", "true").lower()
    if enabled in ("false", "0"):
        return ["-disableannouncementbox"]
    if enabled not in ("true", "1"):
        raise ValueError("Invalid announcement box setting")
    distance = int(env.get("TERRARIA_ANNOUNCEMENT_RANGE", "-1"))
    if not -1 <= distance <= 1000000:
        raise ValueError("Invalid announcement range")
    return ["-announcementboxrange", str(distance)] if distance != -1 else []
