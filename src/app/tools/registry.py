from app.tools.order import get_order, track_logistics
from app.tools.after_sales import check_after_sales

TOOLS = [get_order, track_logistics, check_after_sales]
TOOLS_BY_NAME = {i.name: i for i in TOOLS}