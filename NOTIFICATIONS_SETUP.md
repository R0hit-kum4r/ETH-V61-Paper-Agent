# ETH V62 trade notifications and reaction logging

## What happens on a new paper entry

- The 15-minute paper workflow detects a newly journaled OPEN trade.
- Telegram receives a chart snapshot of the same ETH-USD 15-minute candles used for the signal, with EMA20/EMA50 and the paper entry, stop-loss and take-profit levels.
- Email receives the same setup details and the chart as a PNG attachment.
- Telegram reaction buttons record AGREE, DISAGREE, HESITATED or MISSED. You can also reply to the alert with a free-text note.
- Your reaction is acknowledged in the same Telegram chat and linked to the trade ID. Reply to the chart alert with a note to keep your observation beside that setup.
- The feedback offset is stored only to prevent old Telegram updates from being processed repeatedly.

## Add GitHub Actions secrets

Open repository **Settings → Secrets and variables → Actions → New repository secret**.

### Telegram (recommended)

1. In Telegram, open **@BotFather**, create a bot with `/newbot`, and copy its token.
2. Open your new bot and press **Start** (or send `/start`).
3. Add these repository secrets:
   - `TELEGRAM_BOT_TOKEN`: token from BotFather.
   - `TELEGRAM_CHAT_ID`: your personal Telegram chat ID (numeric; for a private chat it is usually a positive number).

Never commit the bot token to the repository or paste it into a public issue.

### Email (optional, Gmail example)

For Gmail, create a Google App Password (requires 2-Step Verification). Do not use your normal Gmail password.

Add these repository secrets:
- `SMTP_HOST`: `smtp.gmail.com`
- `SMTP_PORT`: `587`
- `SMTP_USER`: your Gmail address
- `SMTP_PASSWORD`: Google App Password
- `EMAIL_FROM`: same Gmail address
- `EMAIL_TO`: address where alerts should arrive

If email secrets are not configured, Telegram alerts continue to work independently.

## Enable and test

1. Save the secrets.
2. Open **Actions → ETH Adaptive V62 Paper Agent → Run workflow**.
3. The run validates the updated notification code. A notification is sent only when the agent opens a NEW paper trade; a test run with no new setup will not send a fake trade alert.
4. The scheduled workflow runs every 15 minutes. Telegram reactions are collected on the next cycle.

All notifications describe simulated paper trades. No real exchange order is placed.
