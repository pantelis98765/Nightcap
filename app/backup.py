import os
import shutil
import glob
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler


def run_backup(db_path):
    if not os.path.exists(db_path):
        return
    backup_dir = os.path.join(os.path.dirname(db_path), 'backups')
    os.makedirs(backup_dir, exist_ok=True)
    stamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    dest = os.path.join(backup_dir, f'nightcap_{stamp}.db')
    shutil.copy2(db_path, dest)
    # Keep last 7 backups
    backups = sorted(glob.glob(os.path.join(backup_dir, 'nightcap_*.db')))
    for old in backups[:-7]:
        os.remove(old)


def start_backup_scheduler(app):
    db_path = app.config['DATABASE_PATH']
    scheduler = BackgroundScheduler(daemon=True)
    scheduler.add_job(lambda: run_backup(db_path), 'cron', hour=2, minute=0)
    scheduler.start()
