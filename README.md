# Anime hikaye videoları (ücretsiz)
Kurulum: repoyu GitHub'a yükle (public repo = Actions ücretsiz) → Settings > Secrets > Actions:
GEMINI_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID → Actions > daily-anime-videos > Run workflow.
Yerelde: pip install -r requirements.txt; ffmpeg + fonts-noto kurulu olsun; .env değerlerini export et; python pipeline.py 2
Araçlar: Gemini (senaryo), edge-tts (ses), Pollinations (görsel), ffmpeg (montaj), GitHub Actions (zamanlama).
