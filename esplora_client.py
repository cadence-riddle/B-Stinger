import json
import os
import ssl
from collections import defaultdict
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import urlopen

import truststore

ESPLORA_API_URL = os.getenv('ESPLORA_API_URL', 'https://blockstream.info/api').rstrip('/')
TLS_CONTEXT = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
CONFIRMED_PAGE_SIZE = 25


class EsploraError(Exception):
    pass


def enrich_wallets(rows):
    lookups = {}
    for row in rows:
        address = row['wallet'].strip()
        if address not in lookups:
            lookups[address] = lookup_address(address)
        yield {**row, **lookups[address]}


def lookup_address(address):
    path = f"/address/{quote(address, safe='')}"
    try:
        data = get_json(path, dict)
    except EsploraError as error:
        return {'esplora_error': str(error)}

    if not all(isinstance(data.get(key), dict) for key in ('chain_stats', 'mempool_stats')):
        return {'esplora_error': 'Esplora response is missing address statistics'}

    errors = {}
    transactions = []
    try:
        transactions.extend(iter_transactions(path))
    except EsploraError as error:
        errors['transactions'] = str(error)

    data['transactions'] = transactions
    data['related_addresses'] = related_addresses(data.get('address', address), transactions)
    mempool_count = data['mempool_stats'].get('tx_count', 0)
    returned_mempool_count = sum(not tx['status']['confirmed'] for tx in transactions)
    if 'transactions' not in errors and returned_mempool_count < mempool_count:
        data['mempool_history_incomplete'] = True

    try:
        data['utxos'] = get_json(f'{path}/utxo', list)
    except EsploraError as error:
        errors['utxos'] = str(error)

    if errors:
        data['errors'] = errors
    return {'esplora': data}


def get_json(path, expected_type):
    url = f'{ESPLORA_API_URL}{path}'
    try:
        with urlopen(url, timeout=10, context=TLS_CONTEXT) as response:
            if response.headers.get_content_type() == 'text/html':
                raise EsploraError('Esplora returned a webpage. Set ESPLORA_API_URL to the API base URL.')
            data = json.load(response)
    except HTTPError as error:
        error.close()
        raise EsploraError(f'HTTP {error.code}') from error
    except OSError as error:
        raise EsploraError(f'Esplora request failed: {error}') from error
    except ValueError as error:
        raise EsploraError('Esplora returned invalid JSON') from error

    if not isinstance(data, expected_type):
        raise EsploraError('Esplora returned an unexpected response format')
    return data


def iter_transactions(path):
    page_path = f'{path}/txs'
    visited_pages = set()
    seen = set()
    while page_path not in visited_pages:
        visited_pages.add(page_path)
        page = get_json(page_path, list)
        confirmed_ids = []
        for tx in page:
            if not (
                isinstance(tx, dict)
                and isinstance(tx.get('txid'), str)
                and isinstance(tx.get('status'), dict)
                and isinstance(tx['status'].get('confirmed'), bool)
                and isinstance(tx.get('vin'), list)
                and isinstance(tx.get('vout'), list)
            ):
                raise EsploraError('Esplora returned an invalid transaction record')
            txid = tx['txid']
            if tx['status']['confirmed']:
                confirmed_ids.append(txid)
            if txid not in seen:
                seen.add(txid)
                yield tx

        if len(confirmed_ids) < CONFIRMED_PAGE_SIZE:
            return
        page_path = f"{path}/txs/chain/{quote(confirmed_ids[-1], safe='')}"
    raise EsploraError('Esplora repeated a transaction page')


def related_addresses(address, transactions):
    funding_inputs = defaultdict(list)
    spending_outputs = defaultdict(list)
    for tx in transactions:
        inputs = {
            (vin.get('prevout') or {}).get('scriptpubkey_address') for vin in tx['vin']
        } - {None}
        outputs = {vout.get('scriptpubkey_address') for vout in tx['vout']} - {None}
        if address in outputs:
            for peer in sorted(inputs - {address}):
                funding_inputs[peer].append(tx['txid'])
        if address in inputs:
            for peer in sorted(outputs - {address}):
                spending_outputs[peer].append(tx['txid'])

    return {'funding_inputs': dict(funding_inputs), 'spending_outputs': dict(spending_outputs)}
