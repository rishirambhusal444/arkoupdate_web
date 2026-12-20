"""Local manual board, separate from scheduled imports."""
import getpass, subprocess
import local

if __name__ == '__main__':
    key=getpass.getpass('Choose a temporary import key (32 or more ASCII characters): ')
    if len(key)<32 or not key.isascii() or key.strip()!=key:
        raise SystemExit('Invalid import key.')
    env=dict(local.env, ARKO_IMPORT_TOKEN=key, ARKO_DSN='sqlite:'+str(local.state/'manual-board.sqlite'))
    print('Open http://127.0.0.1:8178/import.html and enter the same key. Keep this terminal open.')
    subprocess.run(local.command+['-S','127.0.0.1:8178','-t',str(local.base/'php/public')],env=env,check=True)
