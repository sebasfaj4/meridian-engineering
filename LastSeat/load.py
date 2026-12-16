from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
import json
from database import isolated
from engine import new, race, transition

if __name__ == '__main__':
    with TemporaryDirectory() as tmp, isolated(Path(tmp)/'db') as pool:
        run = new(pool)
        stats = race(pool, run)
        state = transition(pool, run)
        with ThreadPoolExecutor(16) as workers:
            receipts = list(workers.map(lambda _: transition(pool, run, 'pay', state['buyer'])['receipt'],
                                        range(32)))
        final = transition(pool, run)
        stats.update(waiting=state['waiting'], charges=final['charges'], tickets=final['tickets'],
                     payments=len(receipts), receipts=len(set(receipts)))
        print(json.dumps(stats, indent=2))
        assert stats['errors'] == 0 and stats['waiting'] == 999
        assert stats['holds'] == stats['charges'] == stats['tickets'] == stats['receipts'] == 1
