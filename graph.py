import json
from collections import Counter


class UnionFind:
    """Expected O(1) lookup and insertion, with O(smaller group size) union."""

    def __init__(self):
        self._representatives = {}
        self._members = {}

    def add(self, item):
        if item not in self._representatives:
            self._representatives[item] = item
            self._members[item] = {item}

    def find(self, item):
        return self._representatives[item]

    def union(self, first, second):
        first = self.find(first)
        second = self.find(second)
        if first == second:
            return
        if len(self._members[first]) < len(self._members[second]):
            first, second = second, first
        for member in self._members[second]:
            self._representatives[member] = first
        self._members[first].update(self._members.pop(second))

    def groups(self):
        return [sorted(members) for members in self._members.values()]


class Graph:
    """Directed Bitcoin transfers and the evidence for the selected addresses."""

    def __init__(self):
        self.data = {}
        self.nodes = {}
        self.connections = []
        self.components = UnionFind()

    def add_node(self, node):
        self.data[node.wallet] = node

    def make_connections(self):
        self.nodes = {}
        self.connections = []
        self.components = UnionFind()
        for node in self.data.values():
            self._add_vertex({**node.to_dict(), 'type': 'wallet'})

        seen_transactions = set()
        for node in self.data.values():
            for tx in (node.esplora or {}).get('transactions', []):
                txid = tx['txid']
                if txid not in seen_transactions:
                    seen_transactions.add(txid)
                    self._connect_transaction(tx)

    def _connect_transaction(self, tx):
        if any(vin.get('is_coinbase') for vin in tx['vin']):
            return

        prevouts = [vin.get('prevout') for vin in tx['vin']]
        inputs = self._address_amounts(prevouts)
        outputs = self._address_amounts(tx['vout'])
        txid = tx['txid']

        if len(inputs) == 1 and all(prev and prev.get('scriptpubkey_address') in inputs for prev in prevouts):
            source = next(iter(inputs))
            for destination, amount in outputs.items():
                if destination != source and (source in self.data or destination in self.data):
                    self._add_transfer(source, destination, txid, amount)
            return

        if not prevouts or not outputs or self.data.keys().isdisjoint(inputs.keys() | outputs.keys()):
            return

        # A transaction records input and output totals without assigning inputs to outputs.
        transaction_id = f'tx:{txid}'
        self._add_vertex({'id': transaction_id, 'type': 'transaction', 'txid': txid})
        for address, amount in inputs.items():
            self._add_transfer(address, transaction_id, txid, amount)
        for address, amount in outputs.items():
            self._add_transfer(transaction_id, address, txid, amount)

    @staticmethod
    def _address_amounts(outputs):
        amounts = Counter()
        for output in outputs:
            if output and output.get('scriptpubkey_address') and output['value'] > 0:
                amounts[output['scriptpubkey_address']] += output['value']
        return amounts

    def _add_vertex(self, vertex):
        vertex_id = vertex['id']
        self.nodes[vertex_id] = vertex
        self.components.add(vertex_id)

    def _add_transfer(self, source, destination, txid, amount):
        for address in (source, destination):
            if address not in self.nodes:
                self._add_vertex({'id': address, 'type': 'wallet', 'wallet': address})
        self.connections.append({
            'source': source,
            'destination': destination,
            'txid': txid,
            'weight_sats': amount,
        })
        self.components.union(source, destination)

    def print_graph(self):
        print(json.dumps({
            'nodes': list(self.nodes.values()),
            'connections': self.connections,
            'groups': self.components.groups(),
        }, indent=2))
