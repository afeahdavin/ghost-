import asyncio
import os
import subprocess
import sys
import tempfile

import edge_tts

DEFAULT_VOICE = os.environ.get("GHOST_VOICE", "en-GB-RyanNeural")
RATE = os.environ.get("GHOST_RATE", "+0%")
PITCH = os.environ.get("GHOST_PITCH", "+0Hz")


def get_text():
    if len(sys.argv) > 1:
        return " ".join(sys.argv[1:]).strip()
    return sys.stdin.read().strip()


async def synth(text, path, voice):
    communicate = edge_tts.Communicate(text, voice, rate=RATE, pitch=PITCH)
    await communicate.save(path)


def main():
    text = get_text()
    if not text:
        return
    fd, path = tempfile.mkstemp(suffix=".mp3")
    os.close(fd)
    try:
        asyncio.run(synth(text, path, DEFAULT_VOICE))
        subprocess.run(
            ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", path],
            check=False,
        )
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


if __name__ == "__main__":
    main()
