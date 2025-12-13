# Deployment Guide

## 🚀 Production Deployment

### Prerequisites
- Ubuntu 20.04+ or CentOS 8+
- Docker & Docker Compose
- SSL Certificate (for HTTPS)
- Domain name (optional)

### 1. Server Setup

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/download/v2.20.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
```

### 2. Application Deployment

```bash
# Clone repository
git clone <your-repo-url>
cd TradingBot

# Set up environment
cp .env.example .env
nano .env  # Configure your settings

# Create required directories
mkdir -p logs models data

# Set permissions
chmod 755 logs models data

# Deploy with Docker Compose
cd docker
docker-compose up -d

# Check status
docker-compose ps
docker-compose logs -f app
```

### 3. SSL Configuration (Nginx)

```nginx
# /etc/nginx/sites-available/tradingbot
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /path/to/certificate.crt;
    ssl_certificate_key /path/to/private.key;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /ws {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }
}
```

### 4. Database Backup

```bash
# Create backup script
cat > backup_db.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/backup/tradingbot"
DATE=$(date +%Y%m%d_%H%M%S)
mkdir -p $BACKUP_DIR

docker exec tradingbot_db_1 pg_dump -U postgres tradingbot > $BACKUP_DIR/backup_$DATE.sql
gzip $BACKUP_DIR/backup_$DATE.sql

# Keep only last 7 days
find $BACKUP_DIR -name "backup_*.sql.gz" -mtime +7 -delete
EOF

chmod +x backup_db.sh

# Add to crontab
echo "0 2 * * * /path/to/backup_db.sh" | crontab -
```

### 5. Monitoring Setup

```bash
# Install monitoring tools
docker run -d \
  --name=grafana \
  -p 3000:3000 \
  -v grafana-storage:/var/lib/grafana \
  grafana/grafana

docker run -d \
  --name=prometheus \
  -p 9090:9090 \
  -v prometheus-config:/etc/prometheus \
  prom/prometheus
```

### 6. Log Management

```bash
# Configure log rotation
cat > /etc/logrotate.d/tradingbot << 'EOF'
/path/to/TradingBot/logs/*.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
    create 644 root root
}
EOF
```

## 🔧 Configuration Management

### Environment Variables

```bash
# Production .env
KITE_API_KEY=your_production_api_key
KITE_API_SECRET=your_production_api_secret
DATABASE_URL=postgresql://user:password@db:5432/tradingbot
REDIS_URL=redis://redis:6379/0
SECRET_KEY=your-super-secure-secret-key
TRADING_MODE=live  # Change to live for production
ENVIRONMENT=production
```

### Security Hardening

```bash
# Firewall setup
sudo ufw enable
sudo ufw allow ssh
sudo ufw allow 80
sudo ufw allow 443
sudo ufw deny 8000  # Block direct API access

# Docker security
echo '{"log-driver": "json-file", "log-opts": {"max-size": "10m", "max-file": "3"}}' | sudo tee /etc/docker/daemon.json
sudo systemctl restart docker
```

## 📊 Monitoring & Alerts

### Health Checks

```python
# health_check.py
import requests
import smtplib
from email.mime.text import MIMEText

def check_api_health():
    try:
        response = requests.get('http://localhost:8000/', timeout=10)
        return response.status_code == 200
    except:
        return False

def send_alert(message):
    msg = MIMEText(message)
    msg['Subject'] = 'Trading Bot Alert'
    msg['From'] = 'alerts@yourdomain.com'
    msg['To'] = 'admin@yourdomain.com'
    
    server = smtplib.SMTP('localhost')
    server.send_message(msg)
    server.quit()

if not check_api_health():
    send_alert('Trading Bot API is down!')
```

### System Monitoring

```bash
# Add to crontab for monitoring
*/5 * * * * python3 /path/to/health_check.py
```

## 🔄 Updates & Maintenance

### Rolling Updates

```bash
# Update application
git pull origin main

# Rebuild and deploy
docker-compose build app
docker-compose up -d app

# Check logs
docker-compose logs -f app
```

### Database Migrations

```bash
# Run migrations
docker-compose exec app alembic upgrade head
```

## 🚨 Disaster Recovery

### Backup Strategy
1. **Database**: Daily automated backups
2. **Models**: Version-controlled model files
3. **Configuration**: Environment files in secure storage
4. **Logs**: Centralized logging with retention

### Recovery Procedure
1. Restore database from latest backup
2. Deploy application from Git repository
3. Restore model files
4. Verify system functionality
5. Resume trading operations

## 📈 Performance Optimization

### Database Optimization

```sql
-- Add indexes for better performance
CREATE INDEX idx_trades_symbol_time ON trades(symbol, entry_time);
CREATE INDEX idx_market_data_symbol_time ON market_data(symbol, timestamp);
CREATE INDEX idx_signals_symbol_time ON signals(symbol, timestamp);
```

### Redis Configuration

```redis
# redis.conf optimizations
maxmemory 1gb
maxmemory-policy allkeys-lru
save 900 1
save 300 10
save 60 10000
```

### Application Tuning

```python
# FastAPI optimizations
app = FastAPI(
    title="Trading Bot API",
    docs_url="/docs" if settings.environment == "development" else None,
    redoc_url=None
)

# Database connection pooling
engine = create_engine(
    settings.database_url,
    pool_size=20,
    max_overflow=30,
    pool_pre_ping=True
)
```

## 🔐 Security Checklist

- [ ] API keys encrypted at rest
- [ ] HTTPS enabled with valid SSL certificate
- [ ] Database access restricted to application only
- [ ] Regular security updates applied
- [ ] Audit logging enabled
- [ ] Rate limiting configured
- [ ] Input validation implemented
- [ ] Error messages don't expose sensitive information

## 📞 Support & Troubleshooting

### Common Issues

1. **API Connection Errors**
   - Check Zerodha API credentials
   - Verify network connectivity
   - Check rate limits

2. **Database Connection Issues**
   - Verify PostgreSQL is running
   - Check connection string
   - Ensure database exists

3. **High Memory Usage**
   - Monitor ML model memory usage
   - Implement model cleanup
   - Optimize feature engineering

### Log Analysis

```bash
# Check application logs
docker-compose logs app | grep ERROR

# Monitor system resources
docker stats

# Database performance
docker-compose exec db psql -U postgres -d tradingbot -c "SELECT * FROM pg_stat_activity;"
```

---

**Remember**: Always test thoroughly in paper trading mode before deploying to live trading!