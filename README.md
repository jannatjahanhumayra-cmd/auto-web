# AutoPilot Browser

বাংলা নির্দেশনাসহ একটি নিরাপদ Starter Browser Automation Dashboard।

## অন্তর্ভুক্ত
- Admin login
- Website allowlist manager (public HTTP/HTTPS URL)
- Open, scroll, wait, screenshot automation actions
- Browser session screenshot preview (প্রতি ২ সেকেন্ডে refresh)
- Task history
- Proxy profile সংরক্ষণ (এই Starter-এ Browser-এ proxy প্রয়োগ করা হয় না)

## গুরুত্বপূর্ণ সীমাবদ্ধতা
এটি সম্পূর্ণ production-grade multi-worker streaming system নয়। Live Browser অংশটি periodic screenshot preview, live video stream নয়। Proxy profile সংরক্ষণ করা হয়, কিন্তু proxy দিয়ে Browser চালানো এই সংস্করণে সক্রিয় নয়। Production-এ আলাদা worker, Redis queue, PostgreSQL, authentication hardening এবং monitoring যোগ করতে হবে।

শুধু নিজের বা অনুমোদিত ওয়েবসাইটে পরীক্ষা করুন। CAPTCHA bypass, fake traffic/ad clicks বা security restrictions এড়িয়ে যাওয়ার জন্য ব্যবহার করবেন না।

## Local setup
Python 3.11 ব্যবহার করুন:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

Environment variables সেট করুন:
- `SECRET_KEY`: দীর্ঘ random secret
- `ADMIN_USER`: admin username
- `ADMIN_PASSWORD`: শক্তিশালী password
- `DATABASE_PATH`: database file path

তারপর:
```bash
python app.py
```
খুলুন `http://127.0.0.1:10000`

## Render deployment
1. ZIP extract করে GitHub repository-তে push করুন।
2. Render-এ New Blueprint নির্বাচন করুন।
3. Repository connect করুন।
4. `ADMIN_PASSWORD` environment variable-এ শক্তিশালী password দিন।
5. Deploy করুন।

`render.yaml` persistent disk ব্যবহার করে। Render plan অনুযায়ী disk availability ও billing যাচাই করুন।

## Production checklist
- `SECRET_KEY` পরিবর্তন
- `ADMIN_PASSWORD` শক্তিশালী করা
- HTTPS নিশ্চিত করা
- Database backup
- Worker concurrency limit
- Reverse proxy / network egress policy
- Logs এবং health monitoring
- Live preview access control
