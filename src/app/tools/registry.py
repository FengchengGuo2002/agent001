from app.tools.order import get_order, track_logistics

TOOLS = [get_order, track_logistics]
TOOLS_BY_NAME = {i.name: i for i in TOOLS}