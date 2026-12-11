import logging
import subprocess
import wave
from pathlib import Path
from typing import Optional

import requests
from PIL import Image, ImageDraw

from affilio_fetcher import Product
from config import (
    GEMINI_API_KEY,
    GEMINI_TEXT_MODEL,
    GEMINI_TTS_MODEL,
    GEMINI_TTS_VOICE,
    OUTPUT_DIR,
    REQUEST_TIMEOUT,
)

logger = logging.getLogger(__name__)


def generate_seo_description(product: Product) -> str:
    """Generate an SEO-friendly Persian product description with Gemini API or fallback template."""
    price_str = f"{product.price_toman:,} تومان" if product.price_toman > 0 else "مشاهده قیمت روز در دیجی‌کالا"

    if GEMINI_API_KEY:
        try:
            from google import genai

            client = genai.Client(api_key=GEMINI_API_KEY)
            prompt = (
                "یک معرفی کوتاه، جذاب و سئوشده به زبان فارسی (حداکثر ۱۲۰ کلمه) برای محصول زیر بنویس.\n"
                f"نام محصول: {product.title}\n"
                f"قیمت: {price_str}\n"
                f"مشخصات: {product.specs}\n"
                "لحن: حرفه‌ای، تبلیغاتی و ترغیب‌کننده برای خرید آنلاین."
            )
            response = client.models.generate_content(
                model=GEMINI_TEXT_MODEL,
                contents=prompt,
            )
            if response and response.text:
                return f"{response.text.strip()}\n\n🔗 خرید مستقیم از دیجی‌کالا:\n{product.affiliate_url}"
        except Exception as exc:
            logger.warning("Gemini text generation failed (%s); using fallback template.", exc)

    return (
        f"🔥 **{product.title}**\n\n"
        f"یکی از پرفروش‌ترین و پرطرفدارترین محصولات دیجی‌کالا با رضایت بالای خریداران.\n"
        f"📌 مشخصات: {product.specs}\n"
        f"💰 قیمت: {price_str}\n\n"
        f"🔗 مشاهده و خرید مستقیم با گارانتی اصالت از دیجی‌کالا:\n{product.affiliate_url}"
    )


def generate_poster_9_16(product: Product) -> Optional[Path]:
    """Download product image and create a 1080x1920 (9:16) vertical poster."""
    if not product.image_url:
        return None

    raw_img_path = OUTPUT_DIR / f"{product.digikala_id}_raw.jpg"
    poster_path = OUTPUT_DIR / f"{product.digikala_id}_poster_9x16.jpg"

    try:
        resp = requests.get(product.image_url, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        raw_img_path.write_bytes(resp.content)

        canvas = Image.new("RGB", (1080, 1920), (15, 23, 42))
        draw = ImageDraw.Draw(canvas)
        draw.rectangle([40, 120, 1040, 1800], outline=(245, 158, 11), width=6)

        with Image.open(raw_img_path) as img:
            img = img.convert("RGB")
            img.thumbnail((900, 900))
            x = (1080 - img.width) // 2
            y = (1920 - img.height) // 2 - 80
            canvas.paste(img, (x, y))

        canvas.save(poster_path, quality=95)
        return poster_path
    except Exception as exc:
        logger.error("Failed to create 9:16 poster for %s: %s", product.digikala_id, exc)
        return None


def generate_tts_narration(product: Product) -> Optional[Path]:
    """Generate studio-quality Persian narration using Gemini Native TTS + FFmpeg mastering."""
    if not GEMINI_API_KEY:
        logger.info("GEMINI_API_KEY not set; skipping TTS narration.")
        return None

    raw_wav = OUTPUT_DIR / f"{product.digikala_id}_raw.wav"
    master_wav = OUTPUT_DIR / f"{product.digikala_id}_master.wav"

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=GEMINI_API_KEY)
        script = (
            f"با لحن پرانرژی و تبلیغاتی بخوان: "
            f"پیشنهاد ویژه امروز! {product.title}. "
            f"یکی از پرفروش‌ترین محصولات دیجی‌کالا. همین حالا از طریق لینک زیر سفارش دهید."
        )
        response = client.models.generate_content(
            model=GEMINI_TTS_MODEL,
            contents=script,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(
                            voice_name=GEMINI_TTS_VOICE
                        )
                    )
                ),
            ),
        )

        audio_bytes = None
        for part in response.candidates[0].content.parts:
            if part.inline_data and part.inline_data.data:
                audio_bytes = part.inline_data.data
                break

        if not audio_bytes:
            return None

        with wave.open(str(raw_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(audio_bytes)

        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(raw_wav),
                "-ar", "48000",
                "-af", "highpass=f=80,equalizer=f=3000:t=q:w=1.2:g=2,acompressor=threshold=-18dB:ratio=3:attack=5:release=60,loudnorm=I=-14:TP=-1.5:LRA=11",
                str(master_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return master_wav
    except Exception as exc:
        logger.warning("TTS narration failed for %s: %s", product.digikala_id, exc)
        return None


def build_promo_video(poster_path: Optional[Path], audio_path: Optional[Path], digikala_id: str) -> Optional[Path]:
    """Combine 9:16 poster and mastered audio into an MP4 video."""
    if not poster_path or not poster_path.exists():
        return None

    video_path = OUTPUT_DIR / f"{digikala_id}_promo.mp4"
    try:
        cmd = ["ffmpeg", "-y", "-loop", "1", "-i", str(poster_path)]
        if audio_path and audio_path.exists():
            cmd.extend(["-i", str(audio_path), "-shortest"])
        else:
            cmd.extend(["-t", "8"])
        cmd.extend([
            "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
            "-vf", "scale=1080:1920",
            str(video_path),
        ])
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return video_path
    except Exception as exc:
        logger.warning("FFmpeg video build failed for %s: %s", digikala_id, exc)
        return None
