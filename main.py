import argparse
import json
import os
from contextlib import closing
from pathlib import Path

import psycopg2
from psycopg2.extras import RealDictCursor

from esplora_client import enrich_wallets
from node import build_nodes

QUERY = """
    SELECT id, incident_id, wallet
    FROM target_accounts
    WHERE cashout_method_id = 4 AND BTRIM(wallet) <> ''
"""

EMAIL_QUERY = QUERY + """
    AND incident_id IN (
        SELECT id FROM incidents WHERE scammer_email = ANY(%s)
    )
"""


def fetch_wallets(dsn, emails=None):
    if emails == []:
        return []

    with closing(psycopg2.connect(dsn)) as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            if emails is None:
                cursor.execute(QUERY)
            else:
                cursor.execute(EMAIL_QUERY, (emails,))
            return cursor.fetchall()


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Look up Corobomail wallets in Esplora and print results as JSON Lines."
    )
    filters = parser.add_mutually_exclusive_group()
    filters.add_argument('-f', '--file', type=Path, help='UTF-8 file with one email per line')
    filters.add_argument('-e', '--email', help='look up a single email address')
    parser.add_argument('--graph-nodes', action='store_true', help='emit one evidence node per wallet address')
    args = parser.parse_args(argv)

    emails = None
    if args.file is not None:
        try:
            lines = args.file.read_text(encoding='utf-8').splitlines()
        except (OSError, UnicodeError) as error:
            parser.error(f'cannot read email file {args.file}: {error}')
        emails = [line.strip() for line in lines if line.strip()]
    elif args.email is not None:
        email = args.email.strip()
        if not email:
            parser.error('--email requires a nonempty address')
        emails = [email]

    dsn = os.getenv('COROBOMAIL_DSN')
    if not dsn and emails != []:
        parser.error('set the COROBOMAIL_DSN environment variable')

    rows = fetch_wallets(dsn, emails)
    results = enrich_wallets(rows)
    if args.graph_nodes:
        results = (node.to_dict() for node in build_nodes(results))
    for result in results:
        print(json.dumps(result))


if __name__ == '__main__':
    main()
