import secrets,getpass
from werkzeug.security import generate_password_hash
p=getpass.getpass('Choose a strong unique password: ')
if len(p)<16:raise SystemExit('Use at least 16 characters')
if p!=getpass.getpass('Repeat password: '):raise SystemExit('Passwords differ')
print('SECRET_KEY='+secrets.token_hex(32));print('ADMIN_PASSWORD_HASH='+generate_password_hash(p))
