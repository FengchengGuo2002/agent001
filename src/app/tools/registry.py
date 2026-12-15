from app.tools.order import get_order, track_logistics
from app.tools.after_sales import check_after_sales
from app.tools.knowledge import search_knowledge
from app.tools.tickets import prepare_ticket
from app.tools.human import request_human

TOOLS = [
    get_order,
    track_logistics,
    check_after_sales,
    search_knowledge,
    prepare_ticket,
    request_human,
]
TOOLS_BY_NAME = {i.name: i for i in TOOLS}