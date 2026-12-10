class Node:
    def __init__(self, data):

        self.target_account_id = data['id']
        self.wallet = data['wallet']
    