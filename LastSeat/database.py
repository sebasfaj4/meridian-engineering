"""Own the whole cluster. Never read a URL or attach to an existing service."""
from contextlib import contextmanager
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import os
import pgserver
from psycopg.conninfo import make_conninfo
from psycopg_pool import ConnectionPool

ROOT = Path(__file__).resolve().parent
BIN = Path(pgserver.__file__).parent / 'pginstall/bin'


@contextmanager
def isolated(path):
    if any(os.environ.get(k) for k in ('PGHOSTADDR', 'PGSERVICE')):
        raise RuntimeError('Unset PGHOSTADDR and PGSERVICE to keep this test local')
    path = Path(path).resolve()
    env = {k: v for k, v in os.environ.items() if not k.startswith('PG')}

    def command(name, *args):
        run([BIN/name, '-D', path, *args], env=env, check=True, capture_output=True)

    if not path.exists():
        command('initdb', '-U', 'lastseat', '-A', 'trust', '--no-locale', '-E', 'UTF8')
        (path/'lastseat-only').touch()
    if not (path/'lastseat-only').is_file():
        raise RuntimeError('Refusing to use an unmarked directory')
    with TemporaryDirectory(prefix='ls-', dir='/tmp') as sock:
        command('pg_ctl', '-l', path/'local.log', '-o',
                f"-k {sock} -c listen_addresses='' -c jit=off", '-w', 'start')
        try:
            uri = make_conninfo(host=sock, dbname='postgres', user='lastseat', port=5432)
            with ConnectionPool(uri, min_size=2, max_size=16) as pool:
                with pool.connection() as db:
                    db.execute((ROOT/'schema.sql').read_text())
                yield pool
        finally:
            command('pg_ctl', '-m', 'fast', '-w', 'stop')
