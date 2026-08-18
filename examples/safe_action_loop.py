"""Minimal example of BILATiny's policy-gated motor loop.

Requires: pip install -e '.[neural]'
No hardware is touched: the handlers below are safe local stubs.
"""
from bilatiny import PolicyEngine, action_tool
from bilatiny.neural import BilaTinyActionAgent


@action_tool(
    description="Set a room light brightness from 0 to 100 percent.",
    parameters={
        "type": "object",
        "properties": {
            "room": {"type": "string"},
            "brightness": {"type": "integer", "minimum": 0, "maximum": 100},
        },
        "required": ["room", "brightness"],
        "additionalProperties": False,
    },
    risk="low",
    permission="home:lights",
)
def set_light(room: str, brightness: int):
    return {"device": "light", "room": room, "brightness": brightness}


@action_tool(
    description="Unlock a named door.",
    risk="high",
    permission="home:locks",
)
def unlock_door(door: str):
    return {"door": door, "state": "unlocked"}


def confirm(call, tool, reason):
    answer = input("Confirm %s %r (%s)? [y/N] " % (tool.name, call["arguments"], reason))
    return answer.strip().lower() == "y"


agent = BilaTinyActionAgent(
    [set_light, unlock_door],
    policy=PolicyEngine(),
)

result = agent.run(
    "Giảm đèn phòng ngủ còn 20%.",
    granted_permissions={"home:lights"},
    confirmation=confirm,
)
print(result)
