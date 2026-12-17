class Node:
    """A wallet address and the database and blockchain evidence attached to it."""

    def __init__(self, data):
        self.wallet = self.wallet_address(data)
        self.target_account_id = data['id']
        self._database_records = {}
        self.esplora = None
        self.esplora_error = None
        self.add_evidence(data)

    @staticmethod
    def wallet_address(data):
        esplora = data.get('esplora') or {}
        return esplora.get('address') or data['wallet'].strip()

    def add_evidence(self, data):
        if self.wallet_address(data) != self.wallet:
            raise ValueError('Evidence must refer to the node’s wallet address')

        target_account_id = data['id']
        incident_id = data.get('incident_id')
        self._database_records[(target_account_id, incident_id)] = {
            'target_account_id': target_account_id,
            'incident_id': incident_id,
        }

        if data.get('esplora') is not None:
            self.esplora = data['esplora']
            self.esplora_error = None
        elif self.esplora is None and data.get('esplora_error') is not None:
            self.esplora_error = data['esplora_error']

    def to_dict(self):
        evidence = {'database': list(self._database_records.values())}
        if self.esplora is not None:
            evidence['esplora'] = self.esplora
        if self.esplora_error is not None:
            evidence['esplora_error'] = self.esplora_error
        return {'id': self.wallet, 'wallet': self.wallet, 'evidence': evidence}


def build_nodes(rows):
    nodes = {}
    for row in rows:
        address = Node.wallet_address(row)
        if address in nodes:
            nodes[address].add_evidence(row)
        else:
            nodes[address] = Node(row)
    return list(nodes.values())
