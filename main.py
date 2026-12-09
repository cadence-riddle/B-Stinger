import os
import sys
import psycopg2
import psycopg2.extras
import argparse

QUERY = """
    SELECT * FROM target_accounts where cashout_method_id = 4 and wallet != '';
"""

def main():

    #connect to database
    conn = psycopg2.connect(dsn=os.getenv('COROBOMAIL_DSN'))
    cur = conn.cursor()
    cur.execute(QUERY)

    rows = cur.fetchall()
    print(len(rows))
    return


if __name__ == '__main__':
    main()