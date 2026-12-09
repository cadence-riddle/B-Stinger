import os
import sys
import psycopg2
import psycopg2.extras
import argparse

QUERY = """
    SELECT * FROM target_accounts where cashout_method_id = 4 and wallet != '';
"""

EMAIL_QUERY = """
    SELECT * FROM target_accounts t join incidents i on t.incident_id = i.id where i.scammer_email = %s;
"""
def main():

    #setup argument parser
    parser = argparse.ArgumentParser()
    parser.add_argument('-f', '--file', help='path to input txt file', type=str)
    parser.add_argument('-e', '--email', help='individual email to lookup', type=str)

    #parse arguments
    args = parser.parse_args()

    #connect to database
    conn = psycopg2.connect(dsn=os.getenv('COROBOMAIL_DSN'))
    cur = conn.cursor()

    #handle different input cases
    if args.file:
        print('Input file detected')
        try:
            with open(args.file, 'r', encoding='utf-8') as f:
                for line in f:

        except FileNotFoundError as e:
            print(f'Error: {e}')
    elif args.wallet:
        print('Input email detected')
        cur.execute(EMAIL_QUERY, args.wallet)
    else:
        print('No input detected')
        cur.execute(QUERY)


    

    


    rows = cur.fetchall()
    print(len(rows))
    return


if __name__ == '__main__':
    main()