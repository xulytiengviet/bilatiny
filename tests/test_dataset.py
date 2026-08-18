import json
from bilatiny.dataset import make_examples

def test_dataset_examples_have_needles_contract():
    rows = list(make_examples("Tôi yêu tiếng Việt."))
    assert rows
    for row in rows:
        assert "query" in row and "tools" in row and "answers" in row
        json.dumps(row, ensure_ascii=False)
