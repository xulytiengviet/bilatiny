from bilatiny.action import ActionLoop, PolicyEngine, ToolRegistry, action_tool


class FakePlanner:
    def __init__(self, responses):
        self.responses = list(responses)
        self.inputs = []

    def reset(self):
        pass

    def complete(self, text, max_new_tokens=256):
        self.inputs.append(text)
        return self.responses.pop(0)


def test_low_risk_action_executes_after_gates():
    seen = []

    @action_tool(permission="home:lights")
    def set_light(room: str, brightness: int):
        seen.append((room, brightness))
        return {"room": room, "brightness": brightness}

    planner = FakePlanner([
        {
            "type": "call",
            "confidence": 0.95,
            "function_calls": [{"name": "set_light", "arguments": {"room": "bedroom", "brightness": 20}}],
        },
        {"type": "final", "confidence": 0.95, "text": "done"},
    ])
    loop = ActionLoop(planner, ToolRegistry([set_light]))
    result = loop.run("Giảm đèn phòng ngủ còn 20%", granted_permissions={"home:lights"})
    assert result.status == "completed"
    assert seen == [("bedroom", 20)]
    assert any(event.stage == "schema" and event.status == "ok" for event in result.events)
    assert any(event.stage == "executor" and event.status == "ok" for event in result.events)


def test_high_risk_action_waits_for_confirmation():
    seen = []

    @action_tool(risk="high", permission="files:delete")
    def delete_file(path: str):
        seen.append(path)
        return {"deleted": path}

    planner = FakePlanner([{
        "type": "call",
        "confidence": 0.99,
        "function_calls": [{"name": "delete_file", "arguments": {"path": "/tmp/a.txt"}}],
    }])
    loop = ActionLoop(planner, ToolRegistry([delete_file]))
    result = loop.run("Xóa file", granted_permissions={"files:delete"})
    assert result.status == "awaiting_confirmation"
    assert seen == []
    assert result.pending[0]["call"]["name"] == "delete_file"


def test_missing_permission_is_denied_and_reported_to_planner():
    @action_tool(permission="robot:move")
    def move_robot(distance_m: float):
        raise AssertionError("must not execute")

    planner = FakePlanner([
        {
            "type": "call",
            "confidence": 0.9,
            "function_calls": [{"name": "move_robot", "arguments": {"distance_m": 2}}],
        },
        {"type": "final", "text": "permission denied"},
    ])
    result = ActionLoop(planner, ToolRegistry([move_robot])).run("Đi 2 mét")
    assert result.status == "completed"
    assert any(event.stage == "policy" and event.status == "deny" for event in result.events)
    assert "missing permission" in planner.inputs[-1]


def test_schema_rejects_unexpected_arguments():
    @action_tool()
    def capture_image():
        raise AssertionError("must not execute")

    planner = FakePlanner([
        {
            "type": "call",
            "confidence": 0.9,
            "function_calls": [{"name": "capture_image", "arguments": {"shell": "rm -rf /"}}],
        },
        {"type": "final", "text": "invalid args"},
    ])
    result = ActionLoop(planner, ToolRegistry([capture_image])).run("Chụp ảnh")
    assert result.status == "completed"
    assert any("unexpected arguments" in event.detail for event in result.events if event.stage == "schema")


def test_missing_tuned_confidence_does_not_bypass_policy_or_block_low_risk():
    seen = []

    @action_tool()
    def ping(device: str):
        seen.append(device)
        return {"device": device, "online": True}

    planner = FakePlanner([
        {
            "type": "call",
            "confidence": None,
            "function_calls": [{"name": "ping", "arguments": {"device": "hub"}}],
        },
        {"type": "final", "confidence": None, "text": "done"},
    ])
    result = ActionLoop(planner, ToolRegistry([ping]), policy=PolicyEngine()).run("Ping hub")
    assert result.status == "completed"
    assert seen == ["hub"]
    assert any(event.stage == "confidence" and event.status == "unavailable" for event in result.events)
