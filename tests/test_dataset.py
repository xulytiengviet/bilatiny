import json

from bilatiny.dataset import ACTION_SEED_ROWS, ACTION_TOOL_SCHEMAS, make_examples


def test_dataset_examples_have_needles_contract():
    rows = list(make_examples("Tôi yêu tiếng Việt."))
    assert rows
    for row in rows:
        assert "query" in row and "tools" in row and "answers" in row
        json.dumps(row, ensure_ascii=False)


def test_action_seed_has_structured_tool_calls_and_negative_example():
    assert len(ACTION_TOOL_SCHEMAS) >= 8
    assert ACTION_SEED_ROWS
    assert any(row["answers"] == [] for row in ACTION_SEED_ROWS)
    assert any(len(row["answers"]) > 1 for row in ACTION_SEED_ROWS)
    for row in ACTION_SEED_ROWS:
        assert "query" in row and "answers" in row and "reasoning" in row
        json.dumps(row, ensure_ascii=False)
