import asyncio
import os

import edge_tts

SRC = r"E:\ghost\deliverables\man-utd\The-350m-Doomsday-narration.txt"
OUT = r"E:\ghost\deliverables\man-utd\The-350m-Doomsday-voiceover.mp3"
VOICE = "en-GB-RyanNeural"
RATE = "-5%"


async def main():
    with open(SRC, encoding="utf-8") as f:
        text = f.read().strip()
    communicate = edge_tts.Communicate(text, VOICE, rate=RATE)
    await communicate.save(OUT)
    print("saved:", OUT)
    print("bytes:", os.path.getsize(OUT))


if __name__ == "__main__":
    asyncio.run(main())
