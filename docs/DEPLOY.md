# Deploy on Oracle Always Free ($0)

1. Create an Always Free Ampere A1 VM (Ubuntu 24.04). In the VCN security list open only TCP 22 (your IP), 80, 443.
2. `sudo apt install -y docker.io docker-compose-v2 git`; `sudo usermod -aG docker $USER`; re-login.
3. Point your domain's A record at the VM's public IP (Caddy needs it before it can get a certificate).
4. `git clone <repo> /opt/lumen && cd /opt/lumen`.
5. `cp .env.example .env`, fill the four secrets, then add `DOMAIN`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`. Use a free relay (Brevo free tier) and add its SPF/DKIM records to the domain. Fill `research-agent/.env` (`OPENROUTER_API_KEY`, `TAVILY_API_KEY`).
6. `docker compose -f docker-compose.prod.yml up -d --build`
7. Check: `curl -I https://$DOMAIN` (HSTS present), then run SSL Labs and securityheaders.com.
8. Backups: `crontab -e` → `15 3 * * * /opt/lumen/deploy/backup.sh` (keeps 30 days).
9. Restore test (do once before launch): start a scratch Postgres, `gunzip -c ~/lumen-backups/lumen-DATE.sql.gz | docker compose -f docker-compose.prod.yml exec -T postgres psql -U lumen -d lumen`, then sign in.
