from pathlib import Path

from portal import app, install_portal

# Mount the Render persistent disk at /var/data.
disk = Path('/var/data')
if not disk.is_dir():
    raise RuntimeError('Attach a Render persistent disk at /var/data first.')

app.instance_path = str(disk / 'job-finder')
install_portal(app)
app.config['SESSION_COOKIE_SECURE'] = True