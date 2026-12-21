import json
from copy import deepcopy

import pytest


class Script:
    def __init__(self, *items):
        self.items = iter(items)
        self.requests = []

    def decide(self, messages, schemas):
        self.requests.append(deepcopy((messages, schemas)))
        item = next(self.items)
        if isinstance(item, Exception):
            raise item
        return item if isinstance(item, str) else json.dumps(item)


@pytest.fixture
def script():
    return Script
